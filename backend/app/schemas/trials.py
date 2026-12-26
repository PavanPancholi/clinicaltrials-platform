from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.common import ApiModel

Phase = Literal["EARLY_PHASE1", "PHASE1", "PHASE2", "PHASE3", "PHASE4", "NA"]
Status = Literal[
    "NOT_YET_RECRUITING",
    "RECRUITING",
    "ENROLLING_BY_INVITATION",
    "ACTIVE_NOT_RECRUITING",
    "COMPLETED",
    "SUSPENDED",
    "TERMINATED",
    "WITHDRAWN",
    "UNKNOWN",
]
StudyType = Literal["INTERVENTIONAL", "OBSERVATIONAL", "EXPANDED_ACCESS"]
SponsorClass = Literal[
    "INDUSTRY", "NIH", "FED", "OTHER_GOV", "NETWORK", "INDIV", "OTHER", "UNKNOWN"
]
Sort = Literal["relevance", "updated", "start_date", "enrollment"]
NctId = Annotated[str, StringConstraints(to_upper=True, pattern=r"^[Nn][Cc][Tt]\d{8}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class TrialFilters(BaseModel):
    """Filters shared by search and the dashboard, so both describe the same set of trials."""

    q: Text | None = Field(None, description='Words, "exact phrases", OR, and -exclusions')
    status: list[Status] = []
    phase: list[Phase] = []
    study_type: StudyType | None = None
    sponsor_class: list[SponsorClass] = []
    country: Text | None = None
    start_from: date | None = None
    start_to: date | None = None
    min_enrollment: int | None = Field(None, ge=0)
    has_results: bool | None = None

    @model_validator(mode="after")
    def _check_dates(self) -> "TrialFilters":
        if self.start_from and self.start_to and self.start_from > self.start_to:
            raise ValueError("start_from must not be after start_to")
        return self


class TrialSearch(TrialFilters):
    sort: Sort = "relevance"
    page: int = Field(1, ge=1, le=500)
    page_size: int = Field(20, ge=1, le=100)


class Intervention(BaseModel):
    type: str | None = None
    name: str
    description: str | None = None


class Outcome(BaseModel):
    measure: str
    time_frame: str | None = None


class TrialSummary(ApiModel):
    nct_id: str
    brief_title: str
    overall_status: str
    study_type: str | None
    phases: list[str]
    sponsor_name: str | None
    conditions: list[str]
    countries: list[str]
    enrollment_count: int | None
    enrollment_type: str | None
    start_date: date | None
    primary_completion_date: date | None
    completion_date: date | None
    last_update_posted: date | None
    has_results: bool


class TrialDetail(TrialSummary):
    official_title: str | None
    acronym: str | None
    brief_summary: str | None
    allocation: str | None
    intervention_model: str | None
    masking: str | None
    primary_purpose: str | None
    sponsor_class: str | None
    keywords: list[str]
    location_count: int
    interventions: list[Intervention]
    primary_outcomes: list[Outcome]
    eligibility_criteria: str | None
    sex: str | None
    minimum_age: str | None
    maximum_age: str | None
    healthy_volunteers: bool | None
    synced_at: datetime


class Comparison(BaseModel):
    trials: list[TrialDetail]
    differing_fields: list[str] = Field(description="Fields whose values are not all the same")
    shared_conditions: list[str]
    shared_countries: list[str]


class Facets(BaseModel):
    countries: list[str]
    total_trials: int
    last_synced_at: datetime | None
