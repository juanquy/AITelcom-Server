import os
import sys
import secrets
import base64
import json
import pytest
from typing import Generator, AsyncGenerator
from fastapi.testclient import TestClient
from itsdangerous import TimestampSigner
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Add services to path so we can import server
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../services")))

# server.main builds the app at import time and refuses to start without a real
# session signing key, so these must exist before that import.
os.environ.setdefault("UI_COOKIE_SECRET", secrets.token_hex(32))
# TestClient speaks plain http; a Secure cookie would never be sent back to it.
os.environ.setdefault("UI_COOKIE_SECURE", "0")
os.environ.setdefault("USE_TIMESCALE", "0")

from server.main import create_app
from server.db import Base, get_engine
from server.settings import Settings
from server import db as dbm


@pytest.fixture
def session_cookie():
    """Build a session cookie in SessionMiddleware's own format (signed b64 json).

    Lets a test present as a given user/role without depending on the users table,
    which is per-test and not the engine the app actually uses.
    """
    def _make(**payload):
        raw = base64.b64encode(json.dumps(dict(payload)).encode())
        return TimestampSigner(os.environ["UI_COOKIE_SECRET"]).sign(raw).decode()
    return _make


@pytest.fixture
def db_engine(tmp_path):
    """A throwaway database per test.

    This used to be a session-scoped sqlite:///:memory: engine that nothing else
    shared: importing server.main builds the module-level app, which caches
    db._engine against the developer's data/app.db, so every test that wrote an
    audit row, a user or a password wrote it into the real local database.
    A file keeps one engine usable from the TestClient's thread too.
    """
    url = f"sqlite:///{tmp_path / 'test.db'}"
    engine = create_engine(url, future=True, echo=False,
                           connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(db_engine) -> Generator[Session, None, None]:
    with Session(db_engine) as session:
        yield session


@pytest.fixture
def client(db_engine, monkeypatch) -> Generator[TestClient, None, None]:
    # Hand the app the same engine the test asserts against, instead of letting
    # get_engine() hand back the one cached at import time.
    monkeypatch.setattr(dbm, "_engine", db_engine)
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    # Startup seeds a first-run admin. Against a throwaway test database that
    # would rewrite data/admin-initial-password.txt in the repo with a throwaway
    # password, making that file lie about the real one. Bootstrap is covered
    # directly in test_admin_bootstrap.py instead.
    monkeypatch.setattr("server.auth.bootstrap_admin_password",
                        lambda: {"status": "skipped", "reason": "tests"})
    app = create_app()
    with TestClient(app) as c:
        yield c
