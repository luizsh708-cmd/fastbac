"""Confirma que PII e credenciais não são persistidas em texto puro."""

from sqlalchemy import text

from app.models.audit_log import AuthAuditLog
from app.models.user import User
from app.services.auth_service import login_user, register_user


def test_user_pii_and_password_are_not_stored_as_plaintext(
    db_session, request_stub
):
    response = register_user(
        db_session,
        request_stub,
        "Pessoa Segurada",
        "pessoa@example.com",
        "senha-forte-de-teste-2026",
    )

    stored = db_session.execute(
        text(
            "SELECT name_encrypted, email_encrypted, password_hash "
            "FROM users"
        )
    ).one()
    raw_values = " ".join(stored)
    assert "Pessoa Segurada" not in raw_values
    assert "pessoa@example.com" not in raw_values
    assert "senha-forte-de-teste-2026" not in raw_values
    persisted_token = db_session.execute(
        text("SELECT token_hash FROM refresh_tokens")
    ).scalar_one()
    assert response.refresh_token not in persisted_token
    assert db_session.query(User).one().email == "pessoa@example.com"

    login_user(
        db_session,
        request_stub,
        response.user_id,
        "senha-forte-de-teste-2026",
    )
    encrypted_audit = db_session.execute(
        text("SELECT identity_encrypted, client_ip_encrypted FROM auth_audit_logs")
    ).one()
    assert "127.0.0.1" not in " ".join(encrypted_audit)
    audit = db_session.query(AuthAuditLog).one()
    assert audit.client_ip == "127.0.0.1"
