from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from tests.factories import make_study

OVERVIEW = "/api/v1/analytics/overview"


@pytest.mark.usefixtures("three_trials")
def test_overview(api: TestClient) -> None:
    body = api.get(OVERVIEW).json()
    assert body["total_trials"] == 3
    assert body["recruiting_trials"] == 1
    assert body["trials_with_results"] == 1
    assert body["total_enrollment"] == 1240
    assert body["median_enrollment"] == 200
    # A phase 1/2 trial counts in both phases, and phases keep their clinical order.
    assert [(p["phase"], p["trials"]) for p in body["by_phase"]] == [
        ("PHASE1", 1),
        ("PHASE2", 1),
        ("PHASE3", 1),
        ("NA", 1),
    ]
    assert body["enrollment_by_year"] == [
        {
            "year": 2020,
            "trials": 2,
            "actual_enrollment": 240,
            "estimated_enrollment": 0,
            "median_enrollment": 120,
        },
        {
            "year": 2024,
            "trials": 1,
            "actual_enrollment": 0,
            "estimated_enrollment": 1000,
            "median_enrollment": 1000,
        },
    ]
    top = body["top_conditions"][0]
    assert (top["label"].lower(), top["count"]) == ("breast cancer", 2)


@pytest.mark.usefixtures("three_trials")
def test_filters_match_search(api: TestClient) -> None:
    params = {"q": "breast", "country": "Canada"}
    assert api.get(OVERVIEW, params=params).json()["total_trials"] == 1


def test_no_matches_is_not_an_error(api: TestClient) -> None:
    body = api.get(OVERVIEW).json()
    assert body["total_trials"] == body["total_enrollment"] == 0
    assert body["median_enrollment"] is None


def test_cached_until_the_data_changes(api: TestClient, add_trials: Callable[..., None]) -> None:
    add_trials(make_study("NCT00000001"))
    assert api.get(OVERVIEW).headers["x-cache"] == "MISS"
    assert api.get(OVERVIEW).headers["x-cache"] == "HIT"
    assert api.get(OVERVIEW, params={"q": "metformin"}).headers["x-cache"] == "MISS"

    add_trials(make_study("NCT00000002"))
    response = api.get(OVERVIEW)
    assert response.headers["x-cache"] == "MISS"
    assert response.json()["total_trials"] == 2
