"""Regras de autenticação, rotação de tokens e trilha de login."""

import hmac
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.crypto import blind_index
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.models.audit_log import AuthAuditLog
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.repositories.audit_repo import AuditRepository
from app.repositories.token_repo import TokenRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import TokenResponse


settings = get_settings()


def _client_ip(request: Request | None) -> str:
    return request.client.host if request and request.client else "unknown"


def _record_login(
    audit_repo: AuditRepository,
    request: Request | None,
    identity: str,
    result: str,
    reason: str,
    user_id: int | None,
) -> None:
    audit_repo.add_auth(
        AuthAuditLog(
            user_id=user_id,
            identity=identity,
            status=result,
            reason=reason,
            client_ip=_client_ip(request),
            created_at=datetime.now(timezone.utc),
        )
    )


def _token_response(session: Session, user: User) -> TokenResponse:
    now = datetime.now(timezone.utc)
    raw_token = generate_refresh_token()
    TokenRepository(session).revoke_active_for_user(user.id)
    user.failed_refresh_attempts = 0
    TokenRepository(session).add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(user.id, raw_token),
            expires_at=now + timedelta(days=settings.refresh_token_expire_days),
        )
    )
    return TokenResponse(
        user_id=user.id,
        role=user.role,
        access_token=create_access_token(user.id, user.role),
        refresh_token=raw_token,
    )


def register_user(
    session: Session,
    request: Request,
    name: str,
    email: str,
    password: str,
) -> TokenResponse:
    normalized_email = email.strip().casefold()
    email_index = blind_index(normalized_email)
    user_repo = UserRepository(session)
    if user_repo.by_email_index(email_index) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="E-mail já cadastrado.",
        )

    encoded_password = hash_password(password)
    for _ in range(999):
        user_id = user_repo.allocate_short_id()
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_507_INSUFFICIENT_STORAGE,
                detail="Limite de 999 usuários atingido.",
            )
        user = User(
            id=user_id,
            name=name.strip(),
            email=normalized_email,
            email_blind_index=email_index,
            password_hash=encoded_password,
            role="recenseador",
        )
        user_repo.add(user)
        try:
            session.flush()
            response = _token_response(session, user)
            session.commit()
            return response
        except IntegrityError as exc:
            session.rollback()
            if user_repo.by_email_index(email_index) is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="E-mail já cadastrado.",
                ) from exc
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Não foi possível alocar um identificador. Tente novamente.",
    )


def login_user(
    session: Session,
    request: Request,
    identifier: int | str,
    password: str,
) -> TokenResponse:
    user_repo = UserRepository(session)
    audit_repo = AuditRepository(session)
    if isinstance(identifier, int):
        audit_identity = str(identifier)
        user = user_repo.by_id(identifier, for_update=True)
    else:
        audit_identity = identifier.strip().casefold()
        user = user_repo.by_email_index(
            blind_index(audit_identity), for_update=True
        )
    if user is None:
        _record_login(
            audit_repo, request, audit_identity, "failed", "user_not_found", None
        )
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail/identificador ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    now = datetime.now(timezone.utc)
    locked_until = user.locked_until
    if locked_until is not None and locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=timezone.utc)
    if locked_until is not None and locked_until > now:
        retry_after = max(int((locked_until - now).total_seconds() + 0.999), 1)
        _record_login(
            audit_repo, request, audit_identity, "locked", "login_lockout_active", user.id
        )
        session.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Conta temporariamente bloqueada após tentativas inválidas.",
            headers={"Retry-After": str(retry_after)},
        )
    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        lock_started = user.failed_login_attempts >= settings.login_lockout_attempts
        if lock_started:
            exponent = min(
                user.failed_login_attempts - settings.login_lockout_attempts, 20
            )
            delay = min(
                settings.login_lockout_base_seconds * (2**exponent),
                settings.login_lockout_max_seconds,
            )
            user.locked_until = now + timedelta(seconds=delay)
        _record_login(
            audit_repo,
            request,
            audit_identity,
            "locked" if lock_started else "failed",
            "login_lockout_started" if lock_started else "invalid_password",
            user.id,
        )
        session.commit()
        if lock_started:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Conta temporariamente bloqueada após tentativas inválidas.",
                headers={"Retry-After": str(delay)},
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail/identificador ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    _record_login(audit_repo, request, audit_identity, "ok", "authenticated", user.id)
    response = _token_response(session, user)
    session.commit()
    return response


def rotate_refresh_token(
    session: Session,
    user_id: int,
    raw_token: str,
    request: Request | None = None,
) -> TokenResponse:
    invalid = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Refresh token inválido ou expirado.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    user_repo = UserRepository(session)
    user = user_repo.by_id(user_id, for_update=True)
    now = datetime.now(timezone.utc)
    if user is None:
        _record_login(
            AuditRepository(session),
            request,
            str(user_id),
            "failed",
            "refresh_user_not_found",
            None,
        )
        session.commit()
        raise invalid

    token_repo = TokenRepository(session)
    digest = hash_refresh_token(user_id, raw_token)
    token = token_repo.active_by_hash(user_id, digest, now)
    if token is None or not hmac.compare_digest(token.token_hash, digest):
        user.failed_refresh_attempts += 1
        revoke_tokens = (
            user.failed_refresh_attempts >= settings.refresh_failure_revoke_attempts
        )
        if revoke_tokens:
            token_repo.revoke_active_for_user(user.id)
        _record_login(
            AuditRepository(session),
            request,
            str(user_id),
            "locked" if revoke_tokens else "failed",
            "refresh_tokens_revoked" if revoke_tokens else "invalid_refresh_token",
            user.id,
        )
        session.commit()
        if revoke_tokens:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh tokens revogados após falhas consecutivas. Entre novamente.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        raise invalid

    token.revoked = True
    response = _token_response(session, user)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise invalid from exc
    return response


def revoke_refresh_tokens(session: Session, user_id: int) -> None:
    """Revoga refresh tokens ativos da conta durante o encerramento da sessão."""

    TokenRepository(session).revoke_active_for_user(user_id)
    session.commit()


def authenticate_access_token(session: Session, encoded_token: str) -> User:
    from app.core.security import decode_access_token

    try:
        claims = decode_access_token(encoded_token)
        subject = claims.get("sub")
        if not isinstance(subject, str):
            raise jwt.InvalidTokenError("Identificador inválido.")
        user_id = int(subject)
    except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de acesso inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = UserRepository(session).by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de acesso inválido ou expirado.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user
