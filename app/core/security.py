"""Primitivas de senha, JWT e refresh token."""

import secrets
import string
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import get_settings
from app.core.crypto import refresh_token_digest


_settings = get_settings()
_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    """Armazena apenas hash Argon2id da senha."""

    if len(password.encode("utf-8")) > 1024:
        raise ValueError("A senha excede o limite de 1024 bytes.")
    return _password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    """Valida hash sem propagar erro para credenciais malformadas."""

    try:
        return _password_hasher.verify(stored_hash, password)
    except (InvalidHashError, VerificationError, VerifyMismatchError):
        return False


def create_access_token(user_id: int, role: str) -> str:
    """Emite JWT de acesso curto, com tipo e expiração explícitos."""

    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=_settings.access_token_expire_minutes),
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(
        claims,
        _settings.jwt_secret_key.get_secret_value(),
        algorithm=_settings.algorithm,
    )


def decode_access_token(token: str) -> dict[str, object]:
    """Valida assinatura, claims obrigatórias e tipo do JWT."""

    claims = jwt.decode(
        token,
        _settings.jwt_secret_key.get_secret_value(),
        algorithms=[_settings.algorithm],
        options={"require": ["sub", "role", "type", "iat", "exp", "jti"]},
    )
    if claims.get("type") != "access":
        raise jwt.InvalidTokenError("Tipo de token inválido.")
    return claims


def generate_refresh_token() -> str:
    """Gera token de oito dígitos preservando zeros à esquerda."""

    return "".join(secrets.choice(string.digits) for _ in range(8))


def hash_refresh_token(user_id: int, token: str) -> str:
    """Armazena somente HMAC do refresh token e do ID da conta."""

    return refresh_token_digest(user_id, token)
