"""Dataset → immutable imported snapshot → observations, with reproducible source payload."""
from datetime import datetime, timezone
from sqlalchemy import ForeignKey, Integer, String, Float, Text, DateTime, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base


def utc_now():
    return datetime.now(timezone.utc)


class Dataset(Base):
    __tablename__ = 'datasets'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    title: Mapped[str] = mapped_column(String(240))
    publisher: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(Text)
    license_name: Mapped[str] = mapped_column(String(200))
    license_url: Mapped[str] = mapped_column(Text)
    license_status: Mapped[str] = mapped_column(String(32))
    unit: Mapped[str] = mapped_column(String(80))
    geography: Mapped[str] = mapped_column(String(90), default='India')
    notes: Mapped[str] = mapped_column(Text, default='')
    snapshots: Mapped[list['Snapshot']] = relationship(back_populates='dataset')


class Snapshot(Base):
    __tablename__ = 'snapshots'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(ForeignKey('datasets.id'), index=True)
    sha256: Mapped[str] = mapped_column(String(64))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    raw_payload: Mapped[str] = mapped_column(Text)
    validation_report: Mapped[str] = mapped_column(Text)
    dataset: Mapped['Dataset'] = relationship(back_populates='snapshots')
    observations: Mapped[list['Observation']] = relationship(back_populates='snapshot')
    __table_args__ = (UniqueConstraint('dataset_id', 'sha256', name='uq_dataset_snapshot_hash'),)


class Observation(Base):
    __tablename__ = 'observations'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    snapshot_id: Mapped[int] = mapped_column(ForeignKey('snapshots.id'), index=True)
    year: Mapped[int] = mapped_column(Integer)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    snapshot: Mapped['Snapshot'] = relationship(back_populates='observations')
    __table_args__ = (UniqueConstraint('snapshot_id', 'year', name='uq_snapshot_year'),)


class RefreshAttempt(Base):
    """A successful check can point to an existing immutable snapshot."""
    __tablename__ = 'worldbank_refresh_attempts'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    indicator: Mapped[str] = mapped_column(String(30), index=True)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    snapshot_id: Mapped[int | None] = mapped_column(ForeignKey('snapshots.id'), nullable=True)
