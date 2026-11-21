"""Strict, measurable checks. Validation is not certification by the original publisher."""
from __future__ import annotations
import math
from collections import Counter
from datetime import datetime, timezone


class DatasetValidationError(ValueError):
    pass


def validate_series(rows: list[dict], *, nonnegative: bool = False) -> tuple[list[dict], dict]:
    """Reject ambiguous/invalid values instead of silently dropping them."""
    if not rows:
        raise DatasetValidationError('Dataset has no rows')
    if len(rows) > 50000:
        raise DatasetValidationError('Too many rows (limit 50000)')
    valid = []
    errors = []
    years = []
    current = datetime.now(timezone.utc).year
    for i, item in enumerate(rows):
        try:
            raw_year = item['year']
            if isinstance(raw_year, bool) or str(raw_year).strip() != str(int(raw_year)):
                raise ValueError('invalid year')
            year = int(raw_year)
            if not 1800 <= year <= current + 1:
                raise ValueError('year outside expected range')
            raw_value = item.get('value')
            value = None if raw_value is None or str(raw_value).strip() == '' else float(raw_value)
            if value is not None and (not math.isfinite(value) or (nonnegative and value < 0)):
                raise ValueError('nonfinite or disallowed negative value')
            years.append(year)
            valid.append({'year': year, 'value': value})
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            errors.append(f'row {i + 1}: {error}')
    duplicated = sorted([year for year, count in Counter(years).items() if count > 1])
    if duplicated:
        raise DatasetValidationError(f'Duplicate years: {duplicated[:10]}')
    report = {
        'rows_received': len(rows), 'valid_rows': len(valid),
        'missing_values': sum(x['value'] is None for x in valid),
        'invalid_rows': len(errors), 'issues': errors[:25],
        'status': 'pass' if not errors else 'rejected',
    }
    if errors or not valid:
        raise DatasetValidationError('Dataset rejected: ' + '; '.join(errors[:3]))
    return sorted(valid, key=lambda x: x['year']), report
