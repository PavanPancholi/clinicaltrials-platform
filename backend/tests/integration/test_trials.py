from collections.abc import Callable
from io import BytesIO
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.models import Trial
from tests.factories import make_study

TRIALS = "/api/v1/trials"


def ids(response: httpx.Response) -> list[str]:
    assert response.status_code == 200, response.text
    return [t["nct_id"] for t in response.json()["items"]]


@pytest.mark.usefixtures("three_trials")
class TestSearch:
    @pytest.mark.parametrize(
        ("params", "expected"),
        [
            ({"q": "diabetic"}, {"1", "2"}),  # stemming: diabetic matches diabetes
            ({"q": '"breast cancer"'}, {"2", "3"}),
            ({"q": "breast -surgery"}, {"2"}),
            ({"q": "metformin OR walking"}, {"1", "3"}),
            ({"q": "NCT00000003"}, {"3"}),
            ({"status": ["RECRUITING"]}, {"2"}),
            ({"phase": ["PHASE2", "PHASE3"]}, {"1", "2"}),
            ({"country": "Canada"}, {"1", "3"}),
            ({"sponsor_class": ["INDUSTRY"]}, {"2"}),
            ({"start_from": "2020-06-01", "start_to": "2020-12-31"}, {"3"}),
            ({"min_enrollment": 200}, {"1", "2"}),
            ({"has_results": True}, {"3"}),
            ({"q": "breast", "country": "Canada"}, {"3"}),
            ({"q": "nothing-matches-this"}, set()),
            ({"q": "'; DROP TABLE trials; --"}, set()),
        ],
    )
    def test_filters(self, api: TestClient, params: dict[str, Any], expected: set[str]) -> None:
        found = ids(api.get(TRIALS, params=params))
        assert {i[-1] for i in found} == expected

    def test_a_title_match_ranks_above_a_mention_in_the_summary(self, api: TestClient) -> None:
        assert ids(api.get(TRIALS, params={"q": "diabetes"})) == ["NCT00000001", "NCT00000002"]

    def test_sorting(self, api: TestClient) -> None:
        by_size = ids(api.get(TRIALS, params={"sort": "enrollment"}))
        assert [i[-1] for i in by_size] == ["2", "1", "3"]
        by_update = ids(api.get(TRIALS, params={"sort": "updated"}))
        assert [i[-1] for i in by_update] == ["2", "1", "3"]

    def test_pages_do_not_overlap(self, api: TestClient) -> None:
        pages = [api.get(TRIALS, params={"page": p, "page_size": 2}) for p in (1, 2)]
        assert pages[0].json()["total"] == 3
        assert len({*ids(pages[0]), *ids(pages[1])}) == 3

    @pytest.mark.parametrize(
        "params",
        [{"status": "BOGUS"}, {"page": 0}, {"start_from": "2024-01-01", "start_to": "2023-01-01"}],
    )
    def test_bad_filters_are_rejected(self, api: TestClient, params: dict[str, Any]) -> None:
        response = api.get(TRIALS, params=params)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_a_missing_trial_is_fetched_once_and_stored(
    api: TestClient, db: Session, fake_ctgov: Callable[..., Any]
) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, json=make_study("NCT00000042"))

    fake_ctgov(handler)
    for _ in range(2):
        assert api.get(f"{TRIALS}/nct00000042").json()["nct_id"] == "NCT00000042"
    assert calls == 1
    assert db.get(Trial, "NCT00000042") is not None


def test_detail_errors(api: TestClient, fake_ctgov: Callable[..., Any]) -> None:
    fake_ctgov(lambda _: httpx.Response(404))
    assert api.get(f"{TRIALS}/NCT99999999").status_code == 404
    assert api.get(f"{TRIALS}/not-an-id").status_code == 422
    fake_ctgov(lambda _: httpx.Response(503))
    response = api.get(f"{TRIALS}/NCT99999999")
    assert response.status_code == 502
    assert response.json()["error"]["code"] == "upstream_error"


@pytest.mark.usefixtures("three_trials")
class TestCompare:
    def test_reports_differences_and_overlap(self, api: TestClient) -> None:
        params = {"id": ["NCT00000003", "NCT00000002"]}
        body = api.get(f"{TRIALS}/compare", params=params).json()
        assert [t["nct_id"] for t in body["trials"]] == params["id"]
        assert "overall_status" in body["differing_fields"]
        assert "masking" not in body["differing_fields"]
        assert body["shared_conditions"] == ["breast cancer"]  # matched regardless of case
        assert body["shared_countries"] == []

    def test_needs_two_to_four_known_trials(self, api: TestClient) -> None:
        one = api.get(f"{TRIALS}/compare", params={"id": ["NCT00000001"]})
        assert one.status_code == 422
        missing = api.get(f"{TRIALS}/compare", params={"id": ["NCT00000001", "NCT00000008"]})
        assert missing.status_code == 404
        assert "NCT00000008" in missing.json()["error"]["message"]

    def test_pdf(self, api: TestClient) -> None:
        params = {"id": ["NCT00000001", "NCT00000002"]}
        response = api.get(f"{TRIALS}/compare/report", params=params)
        assert response.headers["content-type"] == "application/pdf"
        text = PdfReader(BytesIO(response.content)).pages[0].extract_text()
        assert "NCT00000001" in text and "Pembrolizumab" in text


def test_pdf_survives_markup_and_very_long_text(
    api: TestClient, add_trials: Callable[..., None]
) -> None:
    nasty = "HbA1c ≥ 7% <b>& unclosed <font " + "long " * 2000
    add_trials(
        make_study("NCT00000001", title=nasty), make_study("NCT00000002", conditions=[nasty])
    )
    params = {"id": ["NCT00000001", "NCT00000002"]}
    response = api.get(f"{TRIALS}/compare/report", params=params)
    assert response.status_code == 200
    assert "≥" in PdfReader(BytesIO(response.content)).pages[0].extract_text()


def test_upsert_updates_instead_of_duplicating(
    api: TestClient, add_trials: Callable[..., None]
) -> None:
    add_trials(make_study(status="RECRUITING"))
    add_trials(make_study(status="COMPLETED"), make_study(status="TERMINATED"), make_study("bad"))
    body = api.get(TRIALS).json()
    assert body["total"] == 1
    assert body["items"][0]["overall_status"] == "TERMINATED"
