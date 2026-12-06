"""Transactional snapshot storage and traceable dataset read models."""
import hashlib
import json
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Dataset, Snapshot, Observation, RefreshAttempt
from .validation import validate_series


def ingest(session: Session, *, dataset_id: str, title: str, publisher: str, source_url: str,
           license_name: str, license_url: str, license_status: str, unit: str, notes: str,
           payload: bytes, rows: list[dict], nonnegative: bool = False, commit: bool = True) -> dict:
    clean, report = validate_series(rows, nonnegative=nonnegative)
    digest = hashlib.sha256(payload).hexdigest()
    dataset = session.get(Dataset, dataset_id)
    existing = session.scalar(select(Snapshot).where(Snapshot.dataset_id == dataset_id, Snapshot.sha256 == digest))
    if existing:
        return {'dataset_id': dataset_id, 'snapshot_id': existing.id, 'sha256': digest, 'changed': False, 'validation': report}
    if dataset is None:
        dataset = Dataset(id=dataset_id, title=title, publisher=publisher, source_url=source_url,
                          license_name=license_name, license_url=license_url,
                          license_status=license_status, unit=unit, notes=notes, geography='India')
        session.add(dataset)
    # A new source version is a new immutable snapshot; old observations are preserved.
    snap = Snapshot(dataset=dataset, sha256=digest, raw_payload=payload.decode('utf-8'),
                    validation_report=json.dumps(report))
    session.add(snap)
    for row in clean:
        session.add(Observation(snapshot=snap, **row))
    session.flush()
    if commit:
        session.commit()
    return {'dataset_id': dataset_id, 'snapshot_id': snap.id, 'sha256': digest, 'changed': True, 'validation': report}


def latest_snapshot(session: Session, dataset_id: str):
    checked = session.scalar(
        select(Snapshot).join(RefreshAttempt, RefreshAttempt.snapshot_id == Snapshot.id)
        .where(Snapshot.dataset_id == dataset_id).order_by(RefreshAttempt.id.desc()).limit(1)
    )
    if checked is not None:
        return checked
    return session.scalar(select(Snapshot).where(Snapshot.dataset_id == dataset_id).order_by(Snapshot.id.desc()).limit(1))


def get_series(session: Session, snapshot_id: int) -> list[dict]:
    rows = session.scalars(select(Observation).where(Observation.snapshot_id == snapshot_id).order_by(Observation.year)).all()
    return [{'year': row.year, 'value': row.value} for row in rows]


def dataset_summary(session: Session, dataset: Dataset) -> dict:
    snapshot = latest_snapshot(session, dataset.id)
    return {'id': dataset.id, 'title': dataset.title, 'publisher': dataset.publisher, 'unit': dataset.unit,
            'geography': dataset.geography, 'license_status': dataset.license_status,
            'snapshot_id': snapshot.id if snapshot else None,
            'retrieved_at': snapshot.retrieved_at.isoformat() if snapshot else None}
