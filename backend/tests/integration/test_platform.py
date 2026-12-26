"""Rate limiting, Redis outages, error format and health checks."""

import time

import pytest
from fastapi.testclient import TestClient

from app import cache, main, rate_limit
from app.config import get_settings
from app.errors import RateLimitedError
from app.rate_limit import check_rate_limit
from app.redis import connect

ANY_LOGIN = {"email": "x@example.com", "password": "wrong"}


def test_login_attempts_are_limited(api: TestClient) -> None:
    limit = get_settings().auth_rate_limit_per_minute
    codes = [api.post("/api/v1/auth/login", json=ANY_LOGIN).status_code for _ in range(limit + 1)]
    assert codes[:limit] == [401] * limit
    assert codes[limit] == 429
    assert int(api.post("/api/v1/auth/login", json=ANY_LOGIN).headers["retry-after"]) > 0


def test_the_window_slides_instead_of_resetting() -> None:
    minute = 60_000 * 60
    for _ in range(10):
        check_rate_limit("t", "a", 10, now=minute + 59)
    # One second into the next minute, almost all of those requests still count.
    with pytest.raises(RateLimitedError):
        for _ in range(2):
            check_rate_limit("t", "a", 10, now=minute + 61)
    check_rate_limit("t", "b", 10, now=minute + 61)  # other clients are unaffected
    for _ in range(5):  # half a minute later, half the limit is free again
        check_rate_limit("t", "a", 10, now=minute + 92)


def test_the_api_works_without_redis(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    broken = connect("redis://localhost:1/0")
    for module in (cache, rate_limit, main):
        monkeypatch.setattr(module, "get_redis", lambda: broken)
    started = time.perf_counter()
    assert api.get("/api/v1/trials").status_code == 200
    assert time.perf_counter() - started < 1  # fails fast instead of retrying for seconds
    assert api.get("/api/v1/analytics/overview").headers["x-cache"] == "MISS"
    ready = api.get("/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {"database": "ok", "redis": "unavailable"}


def test_request_ids(api: TestClient) -> None:
    echoed = api.get("/api/v1/nope", headers={"X-Request-ID": "trace-12345"})
    assert echoed.status_code == 404
    assert echoed.headers["x-request-id"] == "trace-12345"
    assert echoed.json()["error"]["request_id"] == "trace-12345"
    replaced = api.get("/health/live", headers={"X-Request-ID": "bad id\t"})
    assert replaced.headers["x-request-id"] != "bad id\t"


def test_a_crash_becomes_a_clean_500(monkeypatch: pytest.MonkeyPatch) -> None:
    def crash(*_: object) -> None:
        raise RuntimeError("secret detail")

    monkeypatch.setattr("app.api.trials.trials.search_trials", crash)
    response = TestClient(main.app).get("/api/v1/trials")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "internal_error"
    assert "secret detail" not in response.text


def test_openapi_is_served(api: TestClient) -> None:
    paths = api.get("/api/openapi.json").json()["paths"]
    assert "/api/v1/trials/compare" in paths
    assert api.get("/api/docs").status_code == 200
