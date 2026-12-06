"""Fetch and validate the curated World Development Indicators for India."""
import asyncio
import json

import httpx

from ..validation import validate_series

INDICATORS = {
    'SP.POP.TOTL': {'title': 'Total population', 'unit': 'people', 'note': 'Annual population estimates.'},
    'SP.DYN.LE00.IN': {'title': 'Life expectancy at birth', 'unit': 'years',
                       'note': 'Expected years of life at birth.'},
    'EG.ELC.ACCS.ZS': {'title': 'Access to electricity', 'unit': '% of population',
                       'note': 'Share of the population with access to electricity.'},
}
TERMS = 'https://www.worldbank.org/ext/en/legal/terms-conditions/datasets'
LICENSE = 'CC BY 4.0 default + World Bank Dataset Terms; check third-party exceptions'
COUNTRY = 'IND'
PUBLISHER = 'World Bank · World Development Indicators'
API = 'https://api.worldbank.org/v2/country'


def dataset_id(indicator):
    return 'wb-ind-' + indicator.lower().replace('.', '-')


def source_url(indicator):
    return f'https://data.worldbank.org/indicator/{indicator}?locations=IN'


def parse_page(payload, indicator, page):
    if len(payload) > 2_000_000:
        raise ValueError('World Bank response exceeds 2 MB')
    document = json.loads(payload)
    if not (isinstance(document, list) and len(document) == 2
            and isinstance(document[0], dict) and isinstance(document[1], list)):
        raise ValueError('Unexpected World Bank response structure')
    meta, records = document
    if (meta.get('page') != page or str(meta.get('sourceid')) != '2'
            or type(meta.get('pages')) is not int or not page <= meta['pages'] <= 20
            or type(meta.get('total')) is not int or not 1 <= meta['total'] <= 5000
            or not records):
        raise ValueError('Invalid World Bank pagination metadata')
    rows = []
    for record in records:
        if (not isinstance(record, dict) or record.get('countryiso3code') != COUNTRY
                or not isinstance(record.get('indicator'), dict)
                or record['indicator'].get('id') != indicator or 'value' not in record):
            raise ValueError('Unexpected country, indicator or observation')
        value = record['value']
        if value is not None and (type(value) not in (int, float)
                                   or (indicator == 'EG.ELC.ACCS.ZS' and value > 100)
                                   or (indicator == 'SP.POP.TOTL' and value != int(value))):
            raise ValueError('Invalid World Bank observation value')
        rows.append({'year': record.get('date'), 'value': value})
    return meta, rows


async def fetch_page(client, url, page):
    for attempt in range(3):
        try:
            response = await client.get(url, params={'format': 'json', 'source': 2, 'per_page': 250, 'page': page})
            response.raise_for_status()
            return response.content
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
        except httpx.TransportError:
            if attempt == 2:
                raise
        await asyncio.sleep(0.5 * (2 ** attempt))


async def fetch_indicator(indicator: str) -> tuple[bytes, list[dict], str]:
    if indicator not in INDICATORS:
        raise ValueError('Indicator is not allowlisted')
    url = f'{API}/{COUNTRY}/indicator/{indicator}'
    async with httpx.AsyncClient(timeout=10, follow_redirects=False) as client:
        first = await fetch_page(client, url, 1)
        meta, rows = parse_page(first, indicator, 1)
        pages = [first]
        for page in range(2, meta['pages'] + 1):
            payload = await fetch_page(client, url, page)
            extra, observations = parse_page(payload, indicator, page)
            if any(extra.get(key) != meta.get(key) for key in ('pages', 'total', 'lastupdated')):
                raise ValueError('World Bank series changed during pagination')
            pages.append(payload)
            rows.extend(observations)
    if len(rows) != meta['total']:
        raise ValueError('Incomplete World Bank series')
    clean, _ = validate_series(rows, nonnegative=True)
    if not any(row['value'] is not None for row in clean):
        raise ValueError('World Bank response has no usable observations')
    # Preserve the exact page bytes inside a JSON array for multi-page responses.
    payload = first if len(pages) == 1 else b'[' + b','.join(pages) + b']'
    return payload, clean, source_url(indicator)
