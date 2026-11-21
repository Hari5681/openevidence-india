"""Dependency-injectable SQL database.

SQLite is used for local development. Production connections use the
psycopg v3 SQLAlchemy driver explicitly (Render Postgres supplies
postgresql:// URLs, which otherwise default to the unavailable psycopg2
driver).
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def normalize_database_url(url: str) -> str:
    """Choose SQLAlchemy's psycopg v3 dialect for plain Postgres URLs."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


if os.getenv("APP_ENV", "development") == "production" and not os.getenv("DATABASE_URL"):
    raise RuntimeError(
        "DATABASE_URL is required in production. "
        "Do not use an ephemeral SQLite database for a hosted application."
    )

DATABASE_URL = normalize_database_url(
    os.getenv("DATABASE_URL", "sqlite:///./openevidence.db")
)
kwargs = {"connect_args": {"check_same_thread": False}} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, pool_pre_ping=True, **kwargs)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
