"""Isolated SQLite file and a FastAPI client for the test process.

The database URL is set at import time, before any test module imports the app.
App imports stay inside fixtures so this file can set the environment first.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

# Set before any test module imports the app, so the engine does not bind to ./snip.db.
_fd, _db_path = tempfile.mkstemp(prefix="snip-test-", suffix=".db")
os.close(_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_db_path).resolve().as_posix()}"


def _reset_schema() -> None:
    from app.database import Base, engine, init_db

    init_db()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


@pytest.fixture
def db() -> Iterator[Session]:
    """A clean schema and an open session. Closed when the test ends."""
    from app.database import SessionLocal

    _reset_schema()
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client() -> Iterator[TestClient]:
    """HTTP client against a freshly created database."""
    from app.main import app

    _reset_schema()
    with TestClient(app) as test_client:
        yield test_client
