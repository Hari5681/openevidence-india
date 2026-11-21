"""Pure descriptive statistics. Explicitly not forecasts, causal inference or policy advice."""
from statistics import mean, median


def describe(records: list[dict]) -> dict:
    ordered = sorted(records, key=lambda r: r['year'])
    known = [row for row in ordered if row['value'] is not None]
    if not known:
        return {'available': False, 'observed_years': len(ordered), 'non_null_years': 0}
    start, end = known[0], known[-1]
    a, b = float(start['value']), float(end['value'])
    values = [float(r['value']) for r in known]
    return {
        'available': True,
        'start_year': start['year'], 'end_year': end['year'],
        'first_value': a, 'latest_value': b,
        'absolute_change': b - a,
        'percentage_change': (b - a) / abs(a) * 100 if a != 0 else None,
        'min': min(values), 'max': max(values),
        'mean': mean(values), 'median': median(values),
        'observed_years': len(ordered), 'non_null_years': len(known),
        'missing_values': len(ordered) - len(known),
        'coverage_pct': 100 * len(known) / len(ordered),
        'missing_calendar_years': sorted(set(range(ordered[0]['year'], ordered[-1]['year'] + 1)) - {r['year'] for r in ordered}),
    }
