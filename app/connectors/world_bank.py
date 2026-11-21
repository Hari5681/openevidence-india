"""A tightly allowlisted source connector; clients cannot choose arbitrary network URLs."""
import json
import httpx

INDICATORS = {
    'SP.POP.TOTL': {'title': 'Population, total · India', 'unit': 'people', 'nonnegative': True,
                    'note': 'Annual estimates. Population estimates may be revised by the publisher.'},
    'SL.UEM.TOTL.ZS': {'title': 'Unemployment, total · India', 'unit': '% of total labor force', 'nonnegative': True,
                      'note': 'Modeled ILO estimate; not interchangeable with India PLFS unemployment.'},
    'NY.GDP.MKTP.CD': {'title': 'GDP, current US$ · India', 'unit': 'current US$', 'nonnegative': True,
                      'note': 'Nominal current US dollars, not inflation-adjusted or real GDP.'},
}
TERMS = 'https://www.worldbank.org/ext/en/legal/terms-conditions/datasets'
LICENSE = 'CC BY 4.0 default + World Bank Dataset Terms; check third-party exceptions'


async def fetch_indicator(indicator: str) -> tuple[bytes, list[dict], str]:
    if indicator not in INDICATORS:
        raise ValueError('Indicator is not allowlisted')
    url = f'https://api.worldbank.org/v2/country/IND/indicator/{indicator}?format=json&per_page=250'
    async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
        response = await client.get(url, headers={'Accept': 'application/json'})
        response.raise_for_status()
    payload = response.content
    if len(payload) > 2_000_000:
        raise ValueError('Source response exceeds 2 MB')
    document = json.loads(payload)
    if not isinstance(document, list) or len(document) != 2 or not isinstance(document[1], list):
        raise ValueError('World Bank API response has unexpected structure')
    if int(document[0].get('pages', 1)) != 1:
        raise ValueError('World Bank pagination must be handled before import')
    rows = []
    for record in document[1]:
        if record.get('countryiso3code') != 'IND' or record.get('indicator', {}).get('id') != indicator:
            raise ValueError('Unexpected country or indicator returned')
        rows.append({'year': record.get('date'), 'value': record.get('value')})
    return payload, rows, url
