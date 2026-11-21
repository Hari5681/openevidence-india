"""Regression tests for provider-supplied PostgreSQL connection URLs.

Render supplies a plain postgresql:// URL. Our production dependencies
install psycopg v3, so SQLAlchemy must select that dialect explicitly.
"""
from app.db import normalize_database_url


def test_render_postgres_url_uses_psycopg_v3():
    assert normalize_database_url("postgresql://alice:p@db.example/evidence") == (
        "postgresql+psycopg://alice:p@db.example/evidence"
    )


def test_legacy_postgres_url_uses_psycopg_v3():
    assert normalize_database_url("postgres://alice:p@db.example/evidence") == (
        "postgresql+psycopg://alice:p@db.example/evidence"
    )


def test_explicit_driver_is_preserved():
    url = "postgresql+psycopg://user:password@localhost:5432/evidence"
    assert normalize_database_url(url) == url


def test_sqlite_development_url_is_unchanged():
    url = "sqlite:///./openevidence.db"
    assert normalize_database_url(url) == url
