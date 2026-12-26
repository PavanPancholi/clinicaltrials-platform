from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.api.deps import CtGov, DbSession
from app.cache import cached
from app.schemas.common import Page
from app.schemas.trials import Comparison, Facets, NctId, TrialDetail, TrialSearch, TrialSummary
from app.services import reports, trials

router = APIRouter(prefix="/trials", tags=["trials"])
CompareIds = Annotated[
    list[NctId], Query(alias="id", min_length=2, max_length=4, description="2 to 4 NCT IDs")
]


@router.get("")
def search(params: Annotated[TrialSearch, Query()], db: DbSession) -> Page[TrialSummary]:
    """Search stored trials. All filters combine with AND; values within one filter with OR."""
    items, total = trials.search_trials(db, params)
    return Page(items=items, total=total, page=params.page, page_size=params.page_size)


@router.get("/facets")
def facets(db: DbSession) -> Facets:
    """The values available for filters, and how fresh the data is."""
    return cached("facets", {}, Facets, lambda: trials.get_facets(db))[0]


@router.get("/compare")
def compare(ids: CompareIds, db: DbSession) -> Comparison:
    """Put trials side by side and report which fields differ."""
    return trials.compare_trials(trials.get_trials(db, list(dict.fromkeys(ids))))


@router.get("/compare/report", response_class=Response)
def compare_report(ids: CompareIds, db: DbSession) -> Response:
    """The comparison as a PDF."""
    comparison = trials.compare_trials(trials.get_trials(db, list(dict.fromkeys(ids))))
    return pdf_response(reports.comparison_report(comparison), "trial-comparison.pdf")


@router.get("/{nct_id}")
def detail(nct_id: Annotated[NctId, Path()], db: DbSession, client: CtGov) -> TrialDetail:
    """One trial. If it is not stored yet, it is fetched from ClinicalTrials.gov and saved."""
    return TrialDetail.model_validate(trials.get_or_fetch_trial(db, nct_id, client))


def pdf_response(content: bytes, filename: str) -> Response:
    return Response(
        content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
