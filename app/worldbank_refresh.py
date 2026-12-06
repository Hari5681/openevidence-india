"""Refresh the selected series together and retain the last successful data."""
import asyncio

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .connectors.world_bank import INDICATORS, LICENSE, PUBLISHER, TERMS, dataset_id
from .models import RefreshAttempt, utc_now
from .service import ingest


def latest_attempt(session, indicator, *, successful=False):
    query = select(RefreshAttempt).where(RefreshAttempt.indicator == indicator)
    if successful:
        query = query.where(RefreshAttempt.snapshot_id.is_not(None))
    return session.scalar(query.order_by(RefreshAttempt.id.desc()).limit(1))


async def refresh(session, indicators, fetch):
    try:
        # Finish network reads before beginning the write transaction.
        async with asyncio.timeout(90):
            fetched = await asyncio.gather(*(fetch(code) for code in indicators), return_exceptions=True)
        now = utc_now()
        for code, response in zip(indicators, fetched, strict=True):
            if isinstance(response, BaseException):
                raise ValueError(f'{code}: {type(response).__name__}') from response
        # A competing refresh can insert the same snapshot between lookup and flush.
        for attempt in range(2):
            try:
                results = []
                for code, (payload, rows, url) in zip(indicators, fetched, strict=True):
                    meta = INDICATORS[code]
                    if not any(row.get('value') is not None for row in rows):
                        raise ValueError(f'{code}: no usable observations')
                    result = ingest(
                        session, dataset_id=dataset_id(code), title=meta['title'], publisher=PUBLISHER,
                        source_url=url, license_name=LICENSE, license_url=TERMS,
                        license_status='terms_identified_not_certified', unit=meta['unit'], notes=meta['note'],
                        payload=payload, rows=rows, nonnegative=True, commit=False,
                    )
                    session.add(RefreshAttempt(indicator=code, attempted_at=now, snapshot_id=result['snapshot_id']))
                    results.append(result)
                session.commit()
                return results
            except IntegrityError:
                session.rollback()
                if attempt:
                    raise
    except Exception:
        session.rollback()
        session.add_all(RefreshAttempt(indicator=code, attempted_at=utc_now()) for code in indicators)
        session.commit()
        raise
