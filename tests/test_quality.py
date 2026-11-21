"""Quality reports must be computed from actual observations only."""
from app.quality import quality_report


def profile(records, validation=None, status="terms_identified_not_certified"):
    return quality_report(
        records=records,
        validation=validation or {"status": "pass", "rows_received": len(records), "invalid_rows": 0, "issues": []},
        license_status=status,
    )


def test_complete_annual_data_is_100_percent_covered():
    result = profile([{"year": 2021, "value": 10.0}, {"year": 2022, "value": 11.0}])
    assert result["completeness"]["full_span_coverage_percent"] == 100.0
    assert result["completeness"]["missing_calendar_years"] == []


def test_missing_year_and_null_value_are_different():
    rows = [
        {"year": 2018, "value": 2.0},
        {"year": 2020, "value": None},
        {"year": 2021, "value": 8.0},
    ]
    result = profile(rows)
    assert result["completeness"]["missing_calendar_years"] == [2019]
    assert result["completeness"]["empty_value_years"] == [2020]
    assert result["completeness"]["expected_years_in_span"] == 4
    assert result["completeness"]["numeric_rows"] == 2
    assert result["completeness"]["full_span_coverage_percent"] == 50.0


def test_empty_series_never_fabricates_coverage():
    result = profile([])
    assert result["completeness"]["full_span_coverage_percent"] is None
    assert result["completeness"]["first_reported_year"] is None


def test_license_is_not_confused_with_data_validation():
    result = profile([{"year": 2025, "value": 1}], status="terms_identified_not_certified")
    assert result["validation"]["status"] == "pass"
    assert result["license"]["review_required"] is True
    assert result["license"]["independently_certified"] is False
