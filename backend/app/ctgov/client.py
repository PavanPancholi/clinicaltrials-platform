"""HTTP client for the ClinicalTrials.gov v2 API."""

import logging
import random
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import httpx

from app.config import get_settings
from app.errors import UpstreamError

logger = logging.getLogger(__name__)

# Ask only for the modules we store. Full records include results tables that can run to megabytes.
FIELDS = ",".join(
    [
        "protocolSection.identificationModule",
        "protocolSection.statusModule",
        "protocolSection.sponsorCollaboratorsModule",
        "protocolSection.descriptionModule",
        "protocolSection.conditionsModule",
        "protocolSection.designModule",
        "protocolSection.armsInterventionsModule",
        "protocolSection.outcomesModule.primaryOutcomes",
        "protocolSection.eligibilityModule",
        "protocolSection.contactsLocationsModule.locations.country",
        "hasResults",
    ]
)
_RETRYABLE = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class StudyPage:
    studies: list[dict[str, Any]]
    total: int | None


class CtGovClient:
    """Retries temporary failures with exponential backoff and spaces requests out.

    The spacing is per client instance. Imports run on a single-concurrency Celery queue, so in
    practice one instance is active at a time and the documented upstream limit is respected.
    """

    def __init__(
        self,
        transport: httpx.BaseTransport | None = None,
        max_attempts: int = 4,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        settings = get_settings()
        self._http = httpx.Client(
            base_url=settings.ctgov_base_url,
            timeout=httpx.Timeout(30, connect=10),
            headers={"Accept": "application/json", "User-Agent": "ctip/1.0"},
            transport=transport,
        )
        self._max_attempts = max_attempts
        self._sleep = sleep
        self._min_interval = 60 / settings.ctgov_requests_per_minute
        self._last_request = float("-inf")

    def __enter__(self) -> "CtGovClient":
        return self

    def __exit__(self, *_: object) -> None:
        self._http.close()

    def get_study(self, nct_id: str) -> dict[str, Any] | None:
        response = self._get(f"/studies/{nct_id}", {"fields": FIELDS})
        if response.status_code == 404:
            return None
        return self._json(response)

    def iter_pages(
        self,
        *,
        condition: str | None = None,
        term: str | None = None,
        nct_ids: list[str] | None = None,
        max_studies: int,
    ) -> Iterator[StudyPage]:
        """Yield pages of studies until there are no more, or ``max_studies`` have been yielded."""
        params: dict[str, str] = {"fields": FIELDS, "countTotal": "true"}
        if condition:
            params["query.cond"] = condition
        if term:
            params["query.term"] = term
        if nct_ids:
            params["filter.ids"] = ",".join(nct_ids)

        # The page size must stay the same across one paginated query, so trim the last page here.
        params["pageSize"] = str(min(get_settings().ctgov_page_size, max_studies))
        remaining = max_studies
        while remaining > 0:
            body = self._json(self._get("/studies", params))
            studies = body.get("studies", [])[:remaining]
            remaining -= len(studies)
            yield StudyPage(studies=studies, total=body.get("totalCount"))
            token = body.get("nextPageToken")
            if not token or not studies:
                return
            params["pageToken"] = token

    def _get(self, path: str, params: dict[str, str]) -> httpx.Response:
        for attempt in range(1, self._max_attempts + 1):
            self._throttle()
            retry_after: float | None = None
            try:
                response = self._http.get(path, params=params)
            except httpx.TransportError as exc:
                reason = type(exc).__name__
            else:
                if response.status_code == 404 or response.is_success:
                    return response
                if response.status_code not in _RETRYABLE:
                    raise UpstreamError(
                        f"ClinicalTrials.gov rejected the request (HTTP {response.status_code})."
                    )
                reason = f"HTTP {response.status_code}"
                header = response.headers.get("Retry-After", "")
                retry_after = min(float(header), 60) if header.isdigit() else None

            logger.warning("ctgov request failed", extra={"attempt": attempt, "reason": reason})
            if attempt < self._max_attempts:
                # Jitter stops several clients from retrying in lockstep.
                backoff = 2 ** (attempt - 1) + random.uniform(0, 0.5)
                self._sleep(retry_after if retry_after is not None else backoff)
        raise UpstreamError("ClinicalTrials.gov is not responding. Try again in a few minutes.")

    def _throttle(self) -> None:
        wait = self._last_request + self._min_interval - time.monotonic()
        if wait > 0:
            self._sleep(wait)
        self._last_request = time.monotonic()

    @staticmethod
    def _json(response: httpx.Response) -> dict[str, Any]:
        try:
            body = response.json()
        except ValueError as exc:
            raise UpstreamError("ClinicalTrials.gov sent a response we could not read.") from exc
        if not isinstance(body, dict):
            raise UpstreamError("ClinicalTrials.gov sent a response we could not read.")
        return body
