"""Uses the real Anthropic SDK with canned HTTP answers: no key is needed, nothing is billed."""

import json
from collections.abc import Callable, Iterator
from typing import Any

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from app.api.questions import get_claude_client
from app.config import get_settings
from app.main import app
from app.services.questions import SearchPlan
from tests.factories import make_study

QUESTIONS = "/api/v1/questions"
Login = Callable[..., dict[str, str]]
NO_PLAN: dict[str, Any] = {
    "is_about_trials": True,
    "keywords": None,
    "status": [],
    "phase": [],
    "sponsor_class": [],
    "country": None,
    "start_from": None,
    "start_to": None,
    "min_enrollment": None,
    "has_results": None,
    "largest_first": False,
}


def reply(*content: dict[str, Any], stop_reason: str = "end_turn") -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_test",
            "type": "message",
            "role": "assistant",
            "model": "claude-haiku-5-5",
            "content": list(content),
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 5},
        },
    )


def plan(**changes: Any) -> httpx2.Response:
    return reply({"type": "text", "text": json.dumps({**NO_PLAN, **changes})})


def cited(text: str, document: int, quote: str) -> dict[str, Any]:
    citation = {
        "type": "char_location",
        "cited_text": quote,
        "document_index": document,
        "document_title": None,
        "start_char_index": 0,
        "end_char_index": len(quote),
        "file_id": None,
    }
    return {"type": "text", "text": text, "citations": [citation]}


class FakeClaude:
    """Hands out queued responses and remembers the requests."""

    def __init__(self) -> None:
        self.responses: list[httpx2.Response] = []
        self.requests: list[dict[str, Any]] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        return self.responses.pop(0)


@pytest.fixture
def claude() -> Iterator[FakeClaude]:
    fake = FakeClaude()
    http = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(fake))
    client = anthropic.Anthropic(api_key="test", http_client=http, max_retries=0)
    app.dependency_overrides[get_claude_client] = lambda: client
    yield fake


def ask(api: TestClient, headers: dict[str, str], question: str = "Which trials test it?") -> Any:
    return api.post(QUESTIONS, json={"question": question}, headers=headers)


@pytest.mark.usefixtures("three_trials")
def test_answers_with_quotes_from_the_right_trials(
    api: TestClient, login: Login, claude: FakeClaude
) -> None:
    claude.responses = [
        plan(keywords="breast cancer", largest_first=True),
        reply(
            {"type": "thinking", "thinking": "", "signature": "x"},
            cited("Two trials match.", 0, "2 trials match."),
            {"type": "text", "text": " "},
            cited("NCT00000002 is recruiting.", 1, "Status: Recruiting\n"),
        ),
    ]
    body = ask(api, login()).json()

    assert body["total_matches"] == 2
    assert body["filters"]["q"] == "breast cancer"
    assert body["trials_read"] == ["NCT00000002", "NCT00000003"]
    assert [p["sources"] for p in body["passages"]] == [
        [{"nct_id": None, "quote": "2 trials match."}],
        [],
        [{"nct_id": "NCT00000002", "quote": "Status: Recruiting"}],
    ]
    *documents, question = claude.requests[1]["messages"][0]["content"]
    assert question["text"] == "Which trials test it?"
    assert documents[0]["source"]["data"].startswith("2 trials match.")
    assert "Pembrolizumab" in documents[1]["source"]["data"]
    assert all(d["citations"]["enabled"] for d in documents)


@pytest.mark.usefixtures("three_trials")
def test_no_matches_skips_the_second_call(
    api: TestClient, login: Login, claude: FakeClaude
) -> None:
    claude.responses = [plan(keywords="malaria")]
    body = ask(api, login()).json()
    assert body["total_matches"] == 0
    assert len(claude.requests) == 1


def test_off_topic_questions_are_declined(
    api: TestClient, login: Login, claude: FakeClaude
) -> None:
    claude.responses = [plan(is_about_trials=False)]
    response = ask(api, login(), "Should I stop taking my pills?")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "not_about_trials"


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        (httpx2.Response(401, json={"error": {"type": "authentication_error"}}), 503),
        (httpx2.Response(429, json={"error": {"type": "rate_limit_error"}}), 502),
        (httpx2.Response(529, json={"error": {"type": "overloaded_error"}}), 502),
        (reply(stop_reason="refusal"), 502),
        (reply({"type": "text", "text": '{"keyw'}, stop_reason="max_tokens"), 502),
        (plan(phase=["PHASE9"]), 502),
        (plan(start_from="2025-01-01", start_to="2020-01-01"), 502),
        (plan(min_enrollment=-5), 502),
    ],
)
def test_model_problems_become_readable_errors(
    api: TestClient, login: Login, claude: FakeClaude, answer: httpx2.Response, status: int
) -> None:
    claude.responses = [answer]
    response = ask(api, login())
    assert response.status_code == status
    assert response.json()["error"]["message"]


def test_long_records_are_shortened(
    api: TestClient, login: Login, claude: FakeClaude, add_trials: Callable[..., None]
) -> None:
    add_trials(make_study(summary="word " * 5000))
    claude.responses = [plan(), reply({"type": "text", "text": "An answer."})]
    assert ask(api, login()).status_code == 200
    document = claude.requests[1]["messages"][0]["content"][1]["source"]["data"]
    assert "[shortened]" in document and len(document) < 5000


def test_off_without_a_key_and_needs_a_login(api: TestClient, login: Login) -> None:
    assert api.get(f"{QUESTIONS}/status").json() == {"enabled": False}
    assert ask(api, {}).status_code == 401
    assert ask(api, login()).status_code == 503


def test_daily_limit(
    api: TestClient, login: Login, claude: FakeClaude, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "questions_per_user_per_day", 2)
    claude.responses = [plan(keywords="malaria") for _ in range(3)]
    headers = login()
    assert [ask(api, headers).status_code for _ in range(3)] == [200, 200, 429]
    assert len(claude.requests) == 2
    assert ask(api, login(email="other@example.com")).status_code == 200


def test_spending_stops_when_redis_is_down(
    api: TestClient, login: Login, claude: FakeClaude, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app import rate_limit
    from app.redis import connect

    monkeypatch.setattr(rate_limit, "get_redis", lambda: connect("redis://localhost:1/0"))
    assert ask(api, login()).status_code == 503
    assert claude.requests == []


def test_plan_can_express_every_search_filter() -> None:
    from app.schemas.trials import TrialFilters

    missing = set(TrialFilters.model_fields) - set(SearchPlan.model_fields)
    assert missing == {"q", "study_type"}  # q is "keywords"; study type is left to the filter panel
