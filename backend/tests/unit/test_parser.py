from datetime import date

import pytest

from app.ctgov.parser import InvalidStudyError, parse_partial_date, parse_study
from tests.factories import make_study


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2024-05-17", date(2024, 5, 17)),
        ("2024-05", date(2024, 5, 1)),
        ("2024-13", None),
        ("May 2024", None),
        ("", None),
        (None, None),
    ],
)
def test_partial_dates(value: str | None, expected: date | None) -> None:
    assert parse_partial_date(value) == expected


def test_parses_a_full_record() -> None:
    row = parse_study(make_study())
    assert row["nct_id"] == "NCT00000001"
    assert row["phases"] == ["PHASE3"]
    assert row["masking"] == "DOUBLE"
    assert row["countries"] == ["Canada", "United States"]
    assert row["completion_date"] == date(2022, 6, 1)
    assert row["primary_outcomes"] == [{"measure": "Change in HbA1c", "time_frame": "52 weeks"}]


def test_a_nearly_empty_record_is_accepted() -> None:
    row = parse_study(
        {
            "protocolSection": {
                "identificationModule": {"nctId": "NCT00000009", "briefTitle": "Bare"},
                "designModule": {"enrollmentInfo": None},
            }
        }
    )
    assert row["overall_status"] == "UNKNOWN"
    assert row["conditions"] == row["countries"] == row["interventions"] == []
    assert row["enrollment_count"] is None


@pytest.mark.parametrize("nct_id", ["", "NCT123", "nct00000001", "NCT00000001'"])
def test_a_record_without_a_valid_id_is_rejected(nct_id: str) -> None:
    with pytest.raises(InvalidStudyError):
        parse_study(make_study(nct_id))


def test_duplicate_conditions_and_countries_collapse() -> None:
    row = parse_study(
        make_study(conditions=["Asthma", "asthma", " Asthma  "], countries=["Peru", "Peru", None])
    )
    assert row["conditions"] == ["Asthma"]
    assert row["countries"] == ["Peru"]
    assert row["location_count"] == 3


@pytest.mark.parametrize("count", [-1, 99_999_999_999, "many", None])
def test_impossible_enrollment_becomes_unknown(count: object) -> None:
    row = parse_study(make_study(enrollment=count))
    assert row["enrollment_count"] is None
    assert row["enrollment_type"] is None


def test_markdown_escapes_are_removed() -> None:
    row = parse_study(make_study(summary=r"BMI \>= 27 kg/m\^2"))
    assert row["brief_summary"] == "BMI >= 27 kg/m^2"


def test_nul_characters_are_removed() -> None:
    assert parse_study(make_study(title="A\x00B"))["brief_title"] == "AB"
