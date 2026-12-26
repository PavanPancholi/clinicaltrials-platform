"""Turns a ClinicalTrials.gov v2 study document into a flat row for the ``trials`` table.

Sponsors fill these records in by hand, so nearly every field can be missing. Only the NCT ID and a
title are required; anything else that is absent or malformed becomes ``None`` or an empty list.
"""

import re
from datetime import date
from typing import Any

NCT_ID_PATTERN = re.compile(r"^NCT\d{8}$")
_POSTGRES_INT_MAX = 2_147_483_647


class InvalidStudyError(ValueError):
    pass


def parse_partial_date(value: str | None) -> date | None:
    """Parse ``YYYY-MM-DD`` or ``YYYY-MM``; a missing day becomes the first of the month."""
    if not value:
        return None
    try:
        return date.fromisoformat(value if len(value) > 7 else f"{value}-01")
    except ValueError:
        return None


def _unique(values: list[str | None]) -> list[str]:
    """Drop blanks and case-insensitive duplicates, keeping the first spelling and the order."""
    seen: dict[str, str] = {}
    for value in values:
        if value and (cleaned := " ".join(value.split())):
            seen.setdefault(cleaned.casefold(), cleaned)
    return list(seen.values())


def _plain(markdown: str | None) -> str | None:
    """Texts arrive as Markdown with escapes such as ``kg/m\\^2``; show plain text."""
    return re.sub(r"\\([^\w\s])", r"\1", markdown) if markdown else None


def _strip_nul(value: Any) -> Any:
    """PostgreSQL text and jsonb cannot hold NUL characters."""
    if isinstance(value, str):
        return value.replace("\x00", "")
    if isinstance(value, list):
        return [_strip_nul(v) for v in value]
    if isinstance(value, dict):
        return {k: _strip_nul(v) for k, v in value.items()}
    return value


def parse_study(study: dict[str, Any]) -> dict[str, Any]:
    study = _strip_nul(study)
    protocol = study.get("protocolSection") or {}

    def module(name: str) -> dict[str, Any]:
        return protocol.get(f"{name}Module") or {}

    ident, status, design = module("identification"), module("status"), module("design")
    eligibility, conditions = module("eligibility"), module("conditions")
    sponsor = module("sponsorCollaborators").get("leadSponsor") or {}
    design_info = design.get("designInfo") or {}
    enrollment = design.get("enrollmentInfo") or {}
    locations = module("contactsLocations").get("locations") or []

    nct_id = ident.get("nctId") or ""
    title = ident.get("briefTitle") or ident.get("officialTitle")
    if not NCT_ID_PATTERN.match(nct_id) or not title:
        raise InvalidStudyError(f"study {nct_id!r} has no valid NCT ID or title")

    def struct_date(name: str) -> date | None:
        return parse_partial_date((status.get(f"{name}DateStruct") or {}).get("date"))

    count = enrollment.get("count")
    valid_count = isinstance(count, int) and 0 <= count <= _POSTGRES_INT_MAX

    return {
        "nct_id": nct_id,
        "brief_title": title,
        "official_title": ident.get("officialTitle"),
        "acronym": ident.get("acronym"),
        "brief_summary": _plain(module("description").get("briefSummary")),
        "overall_status": status.get("overallStatus") or "UNKNOWN",
        "study_type": design.get("studyType"),
        "phases": design.get("phases") or [],
        "allocation": design_info.get("allocation"),
        "intervention_model": design_info.get("interventionModel"),
        "masking": (design_info.get("maskingInfo") or {}).get("masking"),
        "primary_purpose": design_info.get("primaryPurpose"),
        "sponsor_name": sponsor.get("name"),
        "sponsor_class": sponsor.get("class"),
        "conditions": _unique(conditions.get("conditions") or []),
        "keywords": _unique(conditions.get("keywords") or []),
        "countries": sorted(_unique([loc.get("country") for loc in locations])),
        "location_count": len(locations),
        "interventions": [
            {"type": i.get("type"), "name": i["name"], "description": _plain(i.get("description"))}
            for i in module("armsInterventions").get("interventions") or []
            if i.get("name")
        ],
        "primary_outcomes": [
            {"measure": o["measure"], "time_frame": o.get("timeFrame")}
            for o in module("outcomes").get("primaryOutcomes") or []
            if o.get("measure")
        ],
        "eligibility_criteria": _plain(eligibility.get("eligibilityCriteria")),
        "sex": eligibility.get("sex"),
        "minimum_age": eligibility.get("minimumAge"),
        "maximum_age": eligibility.get("maximumAge"),
        "healthy_volunteers": eligibility.get("healthyVolunteers"),
        "enrollment_count": count if valid_count else None,
        "enrollment_type": enrollment.get("type") if valid_count else None,
        "start_date": struct_date("start"),
        "primary_completion_date": struct_date("primaryCompletion"),
        "completion_date": struct_date("completion"),
        "last_update_posted": struct_date("lastUpdatePost"),
        "has_results": bool(study.get("hasResults")),
    }
