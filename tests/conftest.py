"""Ambiente isolado para testes locais sem serviços externos."""

import base64
import os

import pytest


os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["REDIS_URL"] = "redis://127.0.0.1:6379/15"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-that-is-at-least-32-bytes"
os.environ["FIELD_ENCRYPTION_KEY"] = base64.urlsafe_b64encode(
    b"0123456789abcdef0123456789abcdef"
).decode("ascii")
os.environ["HMAC_PEPPER"] = "test-hmac-pepper-that-is-at-least-32-bytes"

from app.db.base import Base
from app.db.session import engine
from app.models import AuthAuditLog, CensoRecord, DataAccessLog, RefreshToken, User


@pytest.fixture
def db_session():
    Base.metadata.create_all(bind=engine)
    from sqlalchemy.orm import Session

    with Session(engine, expire_on_commit=False) as session:
        yield session
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def request_stub():
    from starlette.requests import Request

    return Request(
        {
            "type": "http",
            "method": "POST",
            "scheme": "http",
            "path": "/test",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
            "query_string": b"",
        }
    )
