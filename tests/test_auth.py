"""Testes focados em autenticação, auditoria e rotação de refresh."""

import pytest
from fastapi import HTTPException
from types import SimpleNamespace
from pydantic import ValidationError

from app.core.permissions import require_permission
from app.api.v1.endpoints.auth import login as login_endpoint
from app.models.audit_log import AuthAuditLog
from app.schemas.auth import LoginRequest
from app.services.auth_service import (
    login_user,
    register_user,
    revoke_refresh_tokens,
    rotate_refresh_token,
)


def test_login_is_audited_and_refresh_token_rotates(db_session, request_stub):
    registration = register_user(
        db_session,
        request_stub,
        "Recenseador",
        "recenseador@example.com",
        "senha-forte-de-teste-2026",
    )

    logged_in = login_user(
        db_session,
        request_stub,
        registration.user_id,
        "senha-forte-de-teste-2026",
    )
    rotated = rotate_refresh_token(
        db_session, logged_in.user_id, logged_in.refresh_token
    )
    assert len(rotated.refresh_token) == 8
    assert rotated.refresh_token.isascii() and rotated.refresh_token.isdigit()
    with pytest.raises(HTTPException) as error:
        rotate_refresh_token(db_session, logged_in.user_id, logged_in.refresh_token)
    assert error.value.status_code == 401

    logs = db_session.query(AuthAuditLog).order_by(AuthAuditLog.id).all()
    assert [entry.status for entry in logs] == ["ok"]


def test_failed_password_attempt_is_persisted(db_session, request_stub):
    registration = register_user(
        db_session,
        request_stub,
        "Recenseador",
        "outro@example.com",
        "senha-forte-de-teste-2026",
    )
    with pytest.raises(HTTPException) as error:
        login_user(db_session, request_stub, registration.user_id, "senha-incorreta")

    assert error.value.status_code == 401
    log = db_session.query(AuthAuditLog).one()
    assert log.status == "failed"
    assert log.reason == "invalid_password"


def test_login_accepts_email_and_preserves_audited_normalized_identity(
    db_session, request_stub
):
    registration = register_user(
        db_session,
        request_stub,
        "Recenseador",
        "recenseador@example.com",
        "senha-forte-de-teste-2026",
    )

    logged_in = login_user(
        db_session,
        request_stub,
        "  RECENSEADOR@EXAMPLE.COM ",
        "senha-forte-de-teste-2026",
    )

    assert logged_in.user_id == registration.user_id
    log = db_session.query(AuthAuditLog).one()
    assert log.status == "ok"
    assert log.identity == "recenseador@example.com"


def test_login_request_accepts_email_or_legacy_user_id():
    assert LoginRequest(
        email="pessoa@example.com",
        password="senha",
    ).email == "pessoa@example.com"
    assert LoginRequest(user_id=12, password="senha").user_id == 12

    with pytest.raises(ValidationError):
        LoginRequest(password="senha")
    with pytest.raises(ValidationError):
        LoginRequest(
            user_id=12,
            email="pessoa@example.com",
            password="senha",
        )


def test_login_endpoint_accepts_email_and_legacy_user_id(db_session, request_stub):
    registration = register_user(
        db_session,
        request_stub,
        "Recenseador",
        "recenseador@example.com",
        "senha-forte-de-teste-2026",
    )

    class RedisStub:
        def eval(self, *_args):
            return 1

    email_response = login_endpoint(
        LoginRequest(
            email="RECENSEADOR@example.com",
            password="senha-forte-de-teste-2026",
        ),
        request_stub,
        db_session,
        RedisStub(),
    )
    id_response = login_endpoint(
        LoginRequest(
            user_id=registration.user_id,
            password="senha-forte-de-teste-2026",
        ),
        request_stub,
        db_session,
        RedisStub(),
    )

    assert email_response.user_id == registration.user_id
    assert id_response.user_id == registration.user_id


def test_rbac_denies_roles_without_censo_read_permission():
    permission = require_permission("censo:read", lambda: None)
    assert permission(SimpleNamespace(role="auditor")).role == "auditor"
    with pytest.raises(HTTPException) as error:
        permission(SimpleNamespace(role="servidor"))
    assert error.value.status_code == 403


def test_logout_revokes_active_refresh_token(db_session, request_stub):
    registration = register_user(
        db_session,
        request_stub,
        "Recenseador",
        "logout@example.com",
        "senha-forte-de-teste-2026",
    )
    revoke_refresh_tokens(db_session, registration.user_id)

    with pytest.raises(HTTPException) as error:
        rotate_refresh_token(
            db_session, registration.user_id, registration.refresh_token
        )
    assert error.value.status_code == 401
