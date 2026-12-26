from collections.abc import Callable

import httpx
import pytest

from app.ctgov.client import CtGovClient
from app.errors import UpstreamError
from tests.factories import make_study


def client_for(
    handler: Callable[[httpx.Request], httpx.Response], sleeps: list[float] | None = None
) -> CtGovClient:
    record = sleeps if sleeps is not None else []
    return CtGovClient(transport=httpx.MockTransport(handler), sleep=record.append)


def test_follows_page_tokens_and_stops_at_the_limit() -> None:
    requests: list[httpx.QueryParams] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.params)
        start = int(request.url.params.get("pageToken", "0"))
        size = int(request.url.params["pageSize"])
        studies = [make_study(f"NCT{i:08d}") for i in range(start, start + size)]
        return httpx.Response(
            200, json={"studies": studies, "totalCount": 9999, "nextPageToken": str(start + size)}
        )

    pages = list(client_for(handler).iter_pages(condition="asthma", max_studies=450))

    assert [len(p.studies) for p in pages] == [200, 200, 50]
    assert pages[0].total == 9999
    assert requests[0]["query.cond"] == "asthma"
    assert "pageToken" not in requests[0]
    assert [r["pageToken"] for r in requests[1:]] == ["200", "400"]


def test_stops_when_there_is_no_next_page() -> None:
    client = client_for(lambda _: httpx.Response(200, json={"studies": [make_study()]}))
    assert len(list(client.iter_pages(term="x", max_studies=1000))) == 1


def test_retries_temporary_errors_and_honors_retry_after() -> None:
    answers = [
        httpx.Response(503),
        httpx.Response(429, headers={"Retry-After": "7"}),
        httpx.Response(200, json=make_study()),
    ]
    sleeps: list[float] = []
    study = client_for(lambda _: answers.pop(0), sleeps).get_study("NCT00000001")
    assert study is not None
    assert 7 in sleeps


def test_gives_up_after_repeated_connection_failures() -> None:
    attempts = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        raise httpx.ConnectError("no route", request=request)

    with pytest.raises(UpstreamError, match="not responding"):
        client_for(handler).get_study("NCT00000001")
    assert attempts == 4


def test_does_not_retry_a_rejected_request() -> None:
    attempts = 0

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        return httpx.Response(400, text="bad query")

    with pytest.raises(UpstreamError, match="HTTP 400"):
        client_for(handler).get_study("NCT00000001")
    assert attempts == 1


def test_unknown_study_is_none() -> None:
    assert client_for(lambda _: httpx.Response(404)).get_study("NCT99999999") is None


def test_html_instead_of_json_is_an_upstream_error() -> None:
    with pytest.raises(UpstreamError):
        client_for(lambda _: httpx.Response(200, text="<html>")).get_study("NCT00000001")


def test_requests_are_spaced_out() -> None:
    sleeps: list[float] = []
    client = client_for(lambda _: httpx.Response(404), sleeps)
    client.get_study("NCT00000001")
    client.get_study("NCT00000002")
    assert sleeps == [pytest.approx(1.5, abs=0.1)]  # 40 requests a minute
