from pydantic import BaseModel


class Count(BaseModel):
    label: str
    count: int


class PhaseEnrollment(BaseModel):
    phase: str
    trials: int
    median_enrollment: float | None


class YearTrend(BaseModel):
    year: int
    trials: int
    actual_enrollment: int
    estimated_enrollment: int
    median_enrollment: float | None


class Overview(BaseModel):
    total_trials: int
    recruiting_trials: int
    trials_with_results: int
    total_enrollment: int
    median_enrollment: float | None
    by_status: list[Count]
    by_phase: list[PhaseEnrollment]
    by_sponsor_class: list[Count]
    enrollment_by_year: list[YearTrend]
    top_conditions: list[Count]
    top_sponsors: list[Count]
    top_countries: list[Count]
