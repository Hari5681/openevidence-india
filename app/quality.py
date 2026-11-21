"""Transparent data coverage and provenance checks.

Completeness is not accuracy. This report deliberately avoids numeric
trust/certification scores that could mislead users.
"""
from __future__ import annotations


def quality_report(*, records: list[dict], validation: dict, license_status: str) -> dict:
    """Summarize the latest observed data without imputing missing values."""
    ordered = sorted(records, key=lambda r: r["year"])
    years = [row["year"] for row in ordered]
    numeric_years = [row["year"] for row in ordered if row["value"] is not None]
    if not years:
        expected = []
    else:
        expected = range(years[0], years[-1] + 1)

    missing_calendar_years = sorted(set(expected) - set(years))
    missing_value_years = [row["year"] for row in ordered if row["value"] is None]
    expected_count = len(expected)
    coverage = round(100 * len(numeric_years) / expected_count, 2) if expected_count else None

    return {
        "validation": {
            "status": validation.get("status", "unknown"),
            "rows_received": validation.get("rows_received"),
            "invalid_rows": validation.get("invalid_rows"),
            "validation_issues": validation.get("issues", []),
        },
        "completeness": {
            "first_reported_year": years[0] if years else None,
            "last_reported_year": years[-1] if years else None,
            "reported_rows": len(ordered),
            "numeric_rows": len(numeric_years),
            "empty_value_years": missing_value_years,
            "missing_calendar_years": missing_calendar_years,
            "expected_years_in_span": expected_count,
            "full_span_coverage_percent": coverage,
        },
        "license": {
            "status": license_status,
            "independently_certified": False,
            "review_required": license_status != "independently_reviewed",
        },
        "interpretation": (
            "Completeness is the proportion of annual calendar years in the "
            "reported first-to-last year span with a numeric observation. "
            "Missing dates or values are not filled in. A passed schema "
            "check or source hash does not certify publisher accuracy, "
            "upstream licensing, or the recency of statistical methodology."
        ),
    }
