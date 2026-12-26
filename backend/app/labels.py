"""Readable names for the codes ClinicalTrials.gov uses."""

_SPECIAL = {
    "EARLY_PHASE1": "Early phase 1",
    "PHASE1": "Phase 1",
    "PHASE2": "Phase 2",
    "PHASE3": "Phase 3",
    "PHASE4": "Phase 4",
    "NA": "Not applicable",
    "ACTIVE_NOT_RECRUITING": "Active, not recruiting",
}


def humanize(code: str | None) -> str:
    if not code:
        return "–"
    return _SPECIAL.get(code, code.replace("_", " ").capitalize())
