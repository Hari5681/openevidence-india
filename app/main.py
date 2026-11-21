"""OpenEvidence India API + static web app. No data is synthesized or bundled."""
import csv
import io
import json
import os
from pathlib import Path
from typing import Annotated
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.orm import Session
from .db import Base, engine, get_session
from .models import Dataset, Snapshot
from .analytics import describe
from .quality import quality_report
from .service import ingest, dataset_summary, latest_snapshot, get_series
from .connectors.world_bank import INDICATORS, LICENSE, TERMS, fetch_indicator

if os.getenv('APP_ENV', 'development') == 'production' and not os.getenv('INGEST_ADMIN_TOKEN'):
    raise RuntimeError('INGEST_ADMIN_TOKEN required in production')

Base.metadata.create_all(bind=engine)  # MVP only; replace with Alembic migrations before multi-instance production.
app = FastAPI(title='OpenEvidence India', version='0.1.0', description='Traceable, licensed public-data analysis. Not a government certification service.')
DB = Annotated[Session, Depends(get_session)]


@app.get('/healthz')
def health():
    return {'status': 'ok'}


@app.get('/api/v1/sources')
def sources():
    return [
        {'id': 'world-bank', 'name': 'World Bank Indicators API', 'method': 'automatic',
         'terms_url': TERMS, 'description': 'Curated India indicator series; third-party exceptions may apply.',
         'indicators': [{'id': k, **v} for k, v in INDICATORS.items()]},
        {'id': 'india-ogd', 'name': 'Open Government Data Platform India', 'method': 'reviewed CSV import',
         'terms_url': 'https://data.gov.in/Godl',
         'description': 'Import source-specific downloaded CSVs with an explicit record of provenance and license; no unverified scraping.'},
    ]


@app.post('/api/v1/import/worldbank/{indicator}')
async def import_indicator(indicator: str, session: DB, x_admin_token: str | None = Header(default=None)):
    token = os.getenv('INGEST_ADMIN_TOKEN')
    if token and x_admin_token != token:
        raise HTTPException(403, 'Invalid admin token')
    if indicator not in INDICATORS:
        raise HTTPException(404, 'This indicator is not in the curated source list')
    try:
        payload, rows, source_url = await fetch_indicator(indicator)
        metadata = INDICATORS[indicator]
        return ingest(session, dataset_id=f'wb-ind-{indicator.lower().replace(".", "-")}',
                      title=metadata['title'], publisher='World Bank (indicator source may be third party)',
                      source_url=source_url, license_name=LICENSE, license_url=TERMS,
                      license_status='terms_identified_not_certified', unit=metadata['unit'],
                      notes=metadata['note'], payload=payload, rows=rows,
                      nonnegative=metadata['nonnegative'])
    except HTTPException:
        raise
    except Exception as exc:
        # Avoid leaking credentials, exceptions, or upstream response content.
        raise HTTPException(502, 'Import failed: upstream unavailable or dataset failed validation') from exc


@app.get('/api/v1/datasets')
def datasets(session: DB):
    return [dataset_summary(session, item) for item in session.scalars(select(Dataset).order_by(Dataset.title)).all()]


def require_dataset(session: Session, dataset_id: str) -> tuple[Dataset, Snapshot]:
    dataset = session.get(Dataset, dataset_id)
    snapshot = latest_snapshot(session, dataset_id) if dataset else None
    if dataset is None or snapshot is None:
        raise HTTPException(404, 'Dataset not imported')
    return dataset, snapshot


@app.get('/api/v1/datasets/{dataset_id}/passport')
def passport(dataset_id: str, session: DB):
    dataset, snapshot = require_dataset(session, dataset_id)
    return {
        'dataset_id': dataset.id, 'title': dataset.title, 'publisher': dataset.publisher,
        'source_url': dataset.source_url, 'geography': dataset.geography, 'unit': dataset.unit,
        'license_name': dataset.license_name, 'license_url': dataset.license_url,
        'license_status': dataset.license_status, 'notes': dataset.notes,
        'snapshot_id': snapshot.id, 'sha256': snapshot.sha256,
        'retrieved_at': snapshot.retrieved_at.isoformat(),
        'validation': json.loads(snapshot.validation_report),
        'certification': 'Not certified by the original data provider or OpenEvidence India',
        'method': 'SHA-256 of exact imported response bytes; raw source retained in immutable snapshot record',
    }


@app.get('/api/v1/datasets/{dataset_id}/quality')
def dataset_quality(dataset_id: str, session: DB):
    """Transparent, source-backed quality metadata; no certification scores."""
    dataset, snapshot = require_dataset(session, dataset_id)
    result = quality_report(
        records=get_series(session, snapshot.id),
        validation=json.loads(snapshot.validation_report),
        license_status=dataset.license_status,
    )
    return {'dataset_id': dataset.id, 'snapshot_id': snapshot.id,
            'sha256': snapshot.sha256, 'retrieved_at': snapshot.retrieved_at.isoformat(),
            **result}


@app.get('/api/v1/datasets/{dataset_id}/snapshots')
def snapshots(dataset_id: str, session: DB):
    dataset, _ = require_dataset(session, dataset_id)
    items = session.scalars(select(Snapshot).where(Snapshot.dataset_id == dataset.id).order_by(Snapshot.id.desc())).all()
    return [{'id': s.id, 'sha256': s.sha256, 'retrieved_at': s.retrieved_at.isoformat(),
             'validation': json.loads(s.validation_report)} for s in items]


@app.get('/api/v1/datasets/{dataset_id}/series')
def series(dataset_id: str, session: DB, start_year: int | None = Query(None, ge=1800, le=2200),
           end_year: int | None = Query(None, ge=1800, le=2200)):
    dataset, snapshot = require_dataset(session, dataset_id)
    if start_year is not None and end_year is not None and start_year > end_year:
        raise HTTPException(422, 'start_year must be <= end_year')
    records = [row for row in get_series(session, snapshot.id)
               if (start_year is None or row['year'] >= start_year) and (end_year is None or row['year'] <= end_year)]
    return {'dataset': dataset_summary(session, dataset), 'snapshot_id': snapshot.id,
            'observations': records, 'analysis': describe(records),
            'limitations': 'Descriptive statistics only; missing values are excluded from calculations. No causal inference.'}


@app.get('/api/v1/datasets/{dataset_id}/diff')
def diff(dataset_id: str, session: DB, older: int = Query(gt=0), newer: int = Query(gt=0)):
    require_dataset(session, dataset_id)
    snaps = [session.get(Snapshot, x) for x in (older, newer)]
    if any(s is None or s.dataset_id != dataset_id for s in snaps):
        raise HTTPException(404, 'Snapshot not found for this dataset')
    left = {r['year']: r['value'] for r in get_series(session, older)}
    right = {r['year']: r['value'] for r in get_series(session, newer)}
    changed = [{'year': y, 'old': left.get(y), 'new': right.get(y)} for y in sorted(left.keys() | right.keys())
               if left.get(y) != right.get(y)]
    return {'older': older, 'newer': newer, 'changed_count': len(changed), 'changes': changed,
            'note': 'Differences may reflect methodology, revisions or newly available observations.'}


@app.get('/api/v1/datasets/{dataset_id}/export.csv')
def export_csv(dataset_id: str, session: DB):
    _, snapshot = require_dataset(session, dataset_id)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['year', 'value', 'snapshot_sha256'])
    for row in get_series(session, snapshot.id):
        writer.writerow([row['year'], '' if row['value'] is None else row['value'], snapshot.sha256])
    return PlainTextResponse(output.getvalue(), media_type='text/csv',
                             headers={'Content-Disposition': f'attachment; filename="{dataset_id}.csv"'})


@app.get('/api/v1/datasets/{dataset_id}/report.md')
def report_md(dataset_id: str, session: DB):
    dataset, snapshot = require_dataset(session, dataset_id)
    result = describe(get_series(session, snapshot.id))
    lines = [f'# Evidence report: {dataset.title}', '',
             f'- Publisher: {dataset.publisher}', f'- Original source: {dataset.source_url}',
             f'- Source license / terms: {dataset.license_name} ({dataset.license_url})',
             f'- License review: {dataset.license_status}', f'- Source SHA-256: `{snapshot.sha256}`',
             f'- Snapshot ID: {snapshot.id}', f'- Retrieved at: {snapshot.retrieved_at.isoformat()}',
             f'- Geography: {dataset.geography}', f'- Unit: {dataset.unit}', '', '## Descriptive statistics', '',
             '```json', json.dumps(result, indent=2), '```', '', '## Limitations', '', dataset.notes,
             'Missing values are not imputed. Changes do not prove causality. This dataset and report are not certified.',
             '## Reproducibility', '',
             'This project retains the exact downloaded bytes as a snapshot and computes SHA-256 on those bytes.',
             'Use the project API to retrieve observations, snapshot metadata and transformation logic.', '']
    return PlainTextResponse('\n'.join(lines), media_type='text/markdown',
                             headers={'Content-Disposition': f'attachment; filename="{dataset_id}-evidence.md"'})


STATIC = Path(__file__).resolve().parent / 'static'
@app.get('/')
def index():
    return FileResponse(STATIC / 'index.html')
app.mount('/static', StaticFiles(directory=STATIC), name='static')
