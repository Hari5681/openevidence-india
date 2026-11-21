import pytest
from app.analytics import describe
from app.validation import validate_series, DatasetValidationError


def test_series_sort_and_missing_report():
    rows, report = validate_series([{'year': '2024', 'value': '10'}, {'year': '2022', 'value': None}])
    assert rows == [{'year': 2022, 'value': None}, {'year': 2024, 'value': 10.0}]
    assert report['valid_rows'] == 2
    assert report['missing_values'] == 1


@pytest.mark.parametrize('rows', [
    [{'year': 2021, 'value': 1}, {'year': 2021, 'value': 2}],
    [{'year': 'oops', 'value': 2}],
    [{'year': 2021, 'value': float('nan')}],
    [{'year': 2021, 'value': float('inf')}],
    [],
])
def test_reject_bad_rows(rows):
    with pytest.raises(DatasetValidationError):
        validate_series(rows)


def test_descriptive_stats_reproducible():
    result = describe([{'year': 2020, 'value': 10}, {'year': 2021, 'value': None},
                       {'year': 2022, 'value': 15}])
    assert result['latest_value'] == 15
    assert result['percentage_change'] == 50
    assert result['coverage_pct'] == pytest.approx(200 / 3)
    assert result['missing_values'] == 1


def test_no_percentage_change_when_first_zero():
    result = describe([{'year': 2020, 'value': 0}, {'year': 2022, 'value': 10}])
    assert result['percentage_change'] is None
    assert result['missing_calendar_years'] == [2021]


def test_no_values_is_not_fabricated():
    assert not describe([{'year': 2023, 'value': None}])['available']
