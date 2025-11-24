import os
import sys
import pytest
from typing import Generator, AsyncGenerator
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

# Add services to path so we can import server
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../services")))

from server.main import create_app
from server.db import Base, get_engine
from server.settings import Settings

# Use in-memory SQLite for tests
TEST_DB_URL = "sqlite:///:memory:"

@pytest.fixture(scope="session")
def db_engine():
    engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)

@pytest.fixture(scope="function")
def db_session(db_engine) -> Generator[Session, None, None]:
    connection = db_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection)
    yield session
    session.close()
    transaction.rollback()
    connection.close()

@pytest.fixture(scope="function")
def client(db_session) -> Generator[TestClient, None, None]:
    # Override dependency if we had one, but here we just need to ensure env is set
    os.environ["DATABASE_URL"] = TEST_DB_URL
    os.environ["LLM_PROVIDER"] = "mock"
    app = create_app()
    with TestClient(app) as c:
        yield c
