"""Builds study documents in the shape of the ClinicalTrials.gov v2 API. All are invented."""

from typing import Any


def make_study(nct_id: str = "NCT00000001", **overrides: Any) -> dict[str, Any]:
    o = {
        "title": "Metformin in Adults With Type 2 Diabetes",
        "summary": "Measures blood glucose over one year.",
        "status": "COMPLETED",
        "phases": ["PHASE3"],
        "sponsor": "Example University",
        "sponsor_class": "OTHER",
        "conditions": ["Type 2 Diabetes"],
        "keywords": ["glucose"],
        "interventions": [{"type": "DRUG", "name": "Metformin"}],
        "countries": ["United States", "Canada"],
        "enrollment": 200,
        "enrollment_type": "ACTUAL",
        "start": "2020-03-15",
        "completion": "2022-06",
        "updated": "2023-01-10",
        "has_results": False,
        **overrides,
    }
    return {
        "protocolSection": {
            "identificationModule": {"nctId": nct_id, "briefTitle": o["title"]},
            "statusModule": {
                "overallStatus": o["status"],
                "startDateStruct": {"date": o["start"], "type": "ACTUAL"},
                "primaryCompletionDateStruct": {"date": o["completion"]},
                "completionDateStruct": {"date": o["completion"]},
                "lastUpdatePostDateStruct": {"date": o["updated"]},
            },
            "sponsorCollaboratorsModule": {
                "leadSponsor": {"name": o["sponsor"], "class": o["sponsor_class"]}
            },
            "descriptionModule": {"briefSummary": o["summary"]},
            "conditionsModule": {"conditions": o["conditions"], "keywords": o["keywords"]},
            "designModule": {
                "studyType": "INTERVENTIONAL",
                "phases": o["phases"],
                "designInfo": {
                    "allocation": "RANDOMIZED",
                    "interventionModel": "PARALLEL",
                    "primaryPurpose": "TREATMENT",
                    "maskingInfo": {"masking": "DOUBLE"},
                },
                "enrollmentInfo": {"count": o["enrollment"], "type": o["enrollment_type"]},
            },
            "armsInterventionsModule": {"interventions": o["interventions"]},
            "outcomesModule": {
                "primaryOutcomes": [{"measure": "Change in HbA1c", "timeFrame": "52 weeks"}]
            },
            "eligibilityModule": {
                "eligibilityCriteria": "Inclusion Criteria:\n\n* Adults with type 2 diabetes",
                "sex": "ALL",
                "minimumAge": "18 Years",
                "healthyVolunteers": False,
            },
            "contactsLocationsModule": {"locations": [{"country": c} for c in o["countries"]]},
        },
        "hasResults": o["has_results"],
    }
