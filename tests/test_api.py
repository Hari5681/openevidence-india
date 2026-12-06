import json
import hashlib
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.db import Base, get_session
from app.main import app
from app import main
from app.service import ingest


@pytest.fixture
def client():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        def override():
            yield session
        app.dependency_overrides[get_session] = override
        with TestClient(app) as test_client:
            yield test_client, session
        app.dependency_overrides.clear()
    engine.dispose()


def seed(session, payload=b'[{"year": 2022, "value": 3}]', rows=None):
    return ingest(session, dataset_id='ogd-fixture', title='Fixture', publisher='Government test fixture',
                  source_url='https://data.gov.in/resource/test',
                  license_name='GODL', license_url='https://data.gov.in/Godl',
                  license_status='declared_not_independently_verified', unit='count', notes='Test only',
                  payload=payload, rows=rows or [{'year': 2021, 'value': 2}, {'year': 2022, 'value': 3}])


def test_empty_catalog_and_health(client):
    api, _ = client
    assert api.get('/healthz').json()['status'] == 'ok'
    assert api.get('/api/v1/datasets').json() == []
    assert api.get('/api/v1/datasets/nope/passport').status_code == 404
    assert api.get('/').status_code == 200


def test_import_is_immutable_and_idempotent(client):
    api, session = client
    first = seed(session)
    same = seed(session)
    assert first['changed'] is True and same['changed'] is False
    assert first['snapshot_id'] == same['snapshot_id']
    assert first['sha256'] == hashlib.sha256(b'[{"year": 2022, "value": 3}]').hexdigest()
    catalog = api.get('/api/v1/datasets').json()
    assert len(catalog) == 1
    assert api.get('/api/v1/datasets/ogd-fixture/passport').json()['sha256'] == first['sha256']
    series = api.get('/api/v1/datasets/ogd-fixture/series').json()
    assert series['analysis']['percentage_change'] == 50
    assert api.get('/api/v1/datasets/ogd-fixture/export.csv').status_code == 200
    assert 'SHA-256' in api.get('/api/v1/datasets/ogd-fixture/report.md').text


def test_revision_diff(client):
    api, session = client
    first = seed(session)
    second = seed(session, payload=b'revision-2', rows=[{'year': 2021, 'value': 2}, {'year': 2022, 'value': 4}])
    versions = api.get('/api/v1/datasets/ogd-fixture/snapshots').json()
    assert len(versions) == 2
    diff = api.get(f"/api/v1/datasets/ogd-fixture/diff?older={first['snapshot_id']}&newer={second['snapshot_id']}").json()
    assert diff['changed_count'] == 1
    assert diff['changes'] == [{'year': 2022, 'old': 3.0, 'new': 4.0}]


def test_date_filters_and_invalid_ranges(client):
    api, session = client
    seed(session)
    rows = api.get('/api/v1/datasets/ogd-fixture/series?start_year=2022').json()['observations']
    assert rows == [{'year': 2022, 'value': 3.0}]
    assert api.get('/api/v1/datasets/ogd-fixture/series?start_year=2023&end_year=2022').status_code == 422


def test_unknown_indicator_rejected_before_network(client):
    api, _ = client
    response = api.post('/api/v1/import/worldbank/arbitrary-url')
    assert response.status_code == 404


def test_supported_connector_without_internet(client, monkeypatch):
    api, _ = client
    rows = [{'year': '2022', 'value': 14.5, 'countryiso3code': 'IND'}]
    payload = json.dumps([{'pages': 1}, rows]).encode()
    async def fake_fetch(indicator):
        assert indicator == 'SP.POP.TOTL'
        return payload, [{'year': 2022, 'value': 14.5}], 'https://api.worldbank.org/v2/country/IND/indicator/SP.POP.TOTL'
    monkeypatch.setattr(main, 'fetch_indicator', fake_fetch)
    response = api.post('/api/v1/import/worldbank/SP.POP.TOTL')
    assert response.status_code == 200, response.text
    assert response.json()['validation']['status'] == 'pass'
    p = api.get('/api/v1/datasets/wb-ind-sp-pop-totl/passport').json()
    assert 'World Bank' in p['publisher']
    assert p['license_status'] == 'terms_identified_not_certified'


def test_quality_report_uses_actual_snapshot_and_discloses_license(client):
    api, session = client
    seed(session, rows=[
        {'year': 2020, 'value': 5},
        {'year': 2022, 'value': None},
        {'year': 2023, 'value': 9},
    ])
    response = api.get('/api/v1/datasets/ogd-fixture/quality')
    assert response.status_code == 200
    quality = response.json()
    assert quality['dataset_id'] == 'ogd-fixture'
    assert quality['completeness']['expected_years_in_span'] == 4
    assert quality['completeness']['missing_calendar_years'] == [2021]
    assert quality['completeness']['empty_value_years'] == [2022]
    assert quality['completeness']['full_span_coverage_percent'] == 50.0
    assert quality['license']['independently_certified'] is False
    assert quality['license']['review_required'] is True
    assert quality['validation']['status'] == 'pass'
    assert api.get('/api/v1/datasets/nonexistent/quality').status_code == 404


def test_world_bank_refresh_keeps_data_on_failure_and_pins_filtered_csv(client, monkeypatch):
    api, _ = client
    revision = 1
    failed = False

    async def fake_fetch(indicator):
        value = 5 if revision == 1 else 8
        if failed and indicator == 'EG.ELC.ACCS.ZS':
            # Fail during storage, after the first two series have been staged.
            value = -5
        return json.dumps([indicator, revision, value]).encode(), [
            {'year': 2020, 'value': 3}, {'year': 2021, 'value': None}, {'year': 2022, 'value': value},
        ], main.source_url(indicator)

    monkeypatch.setattr(main, 'fetch_indicator', fake_fetch)
    initial = api.get('/api/v1/india').json()
    assert len(initial) == 3 and all(item['latest'] is None for item in initial)
    first = api.post('/api/v1/import/worldbank').json()
    same = api.post('/api/v1/import/worldbank').json()
    assert len(first) == 3 and all(item['changed'] for item in first)
    assert all(not item['changed'] for item in same)
    before = api.get('/api/v1/india').json()
    assert before[0]['refreshed_at'] > before[0]['snapshot_date']
    revision = 2
    failed = True
    assert api.post('/api/v1/import/worldbank').status_code == 502
    after = api.get('/api/v1/india').json()
    for old, new in zip(before, after, strict=True):
        assert new['snapshot_id'] == old['snapshot_id']
        assert new['latest'] == old['latest']
        assert new['refreshed_at'] == old['refreshed_at']
        assert new['refresh_failed_at']
        assert len(api.get(f"/api/v1/datasets/{old['dataset_id']}/snapshots").json()) == 1

    failed = False
    assert api.post('/api/v1/import/worldbank').status_code == 200
    assert api.get('/api/v1/india').json()[0]['latest']['value'] == 8
    base = '/api/v1/datasets/' + before[0]['dataset_id']
    params = {'start_year': 2021, 'end_year': 2022, 'snapshot_id': before[0]['snapshot_id']}
    series = api.get(base + '/series', params=params).json()
    assert series['observations'] == [{'year': 2021, 'value': None}, {'year': 2022, 'value': 5}]
    csv = api.get(base + '/export.csv', params=params)
    assert csv.status_code == 200
    assert csv.headers['content-disposition'].startswith('attachment;')
    assert [line.split(',')[:2] for line in csv.text.splitlines()] == [
        ['year', 'value'], ['2021', ''], ['2022', '5.0'],
    ]
    assert api.get(base + '/export.csv?start_year=2022&end_year=2021').status_code == 422

    revision = 1
    reverted = api.post('/api/v1/import/worldbank').json()
    assert all(not item['changed'] for item in reverted)
    assert api.get(base + '/series').json()['observations'][-1]['value'] == 5
