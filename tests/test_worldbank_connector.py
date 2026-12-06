"""Synthetic provider responses exercise parsing without network requests."""
import asyncio
import json

import pytest

from app.connectors import world_bank

CODE = 'EG.ELC.ACCS.ZS'


def page(number, *, code=CODE, country='IND', value=100):
    return json.dumps([
        {'page': number, 'pages': 2, 'total': 2, 'sourceid': '2'},
        [{'indicator': {'id': code}, 'countryiso3code': country,
          'date': str(2020 + number), 'value': value}],
    ]).encode()


def test_fetch_follows_pages_and_preserves_null(monkeypatch):
    calls = []

    async def fake_fetch(client, url, number):
        calls.append((url, number))
        return page(number, value=None if number == 2 else 100)

    monkeypatch.setattr(world_bank, 'fetch_page', fake_fetch)
    payload, rows, url = asyncio.run(world_bank.fetch_indicator(CODE))
    assert calls == [(f'{world_bank.API}/IND/indicator/{CODE}', number) for number in (1, 2)]
    assert rows == [{'year': 2021, 'value': 100}, {'year': 2022, 'value': None}]
    assert json.loads(payload)[1][1][0]['value'] is None
    assert url.endswith(f'{CODE}?locations=IN')


@pytest.mark.parametrize('overrides', [
    {'country': 'USA'}, {'code': 'SP.POP.TOTL'}, {'value': True}, {'value': '99'}, {'value': 101},
])
def test_parse_rejects_mismatched_or_invalid_observations(overrides):
    with pytest.raises(ValueError):
        world_bank.parse_page(page(1, **overrides), CODE, 1)


def test_fetch_rejects_incomplete_series(monkeypatch):
    async def fake_fetch(client, url, number):
        meta, records = json.loads(page(number))
        meta['total'] = 3
        return json.dumps([meta, records]).encode()

    monkeypatch.setattr(world_bank, 'fetch_page', fake_fetch)
    with pytest.raises(ValueError, match='Incomplete'):
        asyncio.run(world_bank.fetch_indicator(CODE))
