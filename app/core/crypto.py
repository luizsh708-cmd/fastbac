"""Criptografia autenticada e índices cegos para dados pessoais."""

import base64
import binascii
import hashlib
import hmac
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy.engine.interfaces import Dialect
from sqlalchemy.types import Text, TypeDecorator

from app.core.config import get_settings


_settings = get_settings()
_aesgcm = AESGCM(
    base64.urlsafe_b64decode(
        _settings.field_encryption_key.get_secret_value().encode("ascii")
    )
)
_pepper = _settings.hmac_pepper.get_secret_value().encode("utf-8")
_ENVELOPE_VERSION = b"\x01"
_NONCE_LENGTH = 12


def encrypt_bytes(value: bytes, purpose: str) -> bytes:
    """Criptografa um arquivo e vincula o ciphertext ao seu tipo de uso."""

    nonce = os.urandom(_NONCE_LENGTH)
    aad = f"fastbac-private:{purpose}".encode("utf-8")
    return _ENVELOPE_VERSION + nonce + _aesgcm.encrypt(nonce, value, aad)


def decrypt_bytes(value: bytes, purpose: str) -> bytes:
    """Descriptografa um arquivo privado e valida sua tag AES-GCM."""

    if len(value) < 1 + _NONCE_LENGTH + 16 or value[:1] != _ENVELOPE_VERSION:
        raise ValueError("Formato de arquivo criptografado inválido.")
    nonce = value[1 : 1 + _NONCE_LENGTH]
    aad = f"fastbac-private:{purpose}".encode("utf-8")
    return _aesgcm.decrypt(nonce, value[1 + _NONCE_LENGTH :], aad)


def encrypt_value(value: str) -> str:
    """Criptografa texto com AES-256-GCM e nonce aleatório."""

    nonce = os.urandom(_NONCE_LENGTH)
    ciphertext = _aesgcm.encrypt(nonce, value.encode("utf-8"), _ENVELOPE_VERSION)
    return base64.urlsafe_b64encode(
        _ENVELOPE_VERSION + nonce + ciphertext
    ).decode("ascii")


def decrypt_value(value: str) -> str:
    """Autentica e descriptografa um valor; falhas não são ignoradas."""

    try:
        raw = base64.b64decode(value.encode("ascii"), altchars=b"-_", validate=True)
    except (ValueError, binascii.Error, UnicodeEncodeError) as exc:
        raise ValueError("Formato de dado criptografado inválido.") from exc
    if len(raw) < 1 + _NONCE_LENGTH + 16 or raw[:1] != _ENVELOPE_VERSION:
        raise ValueError("Formato de dado criptografado inválido.")
    nonce = raw[1 : 1 + _NONCE_LENGTH]
    return _aesgcm.decrypt(nonce, raw[1 + _NONCE_LENGTH :], _ENVELOPE_VERSION).decode(
        "utf-8"
    )


def blind_index(value: str) -> str:
    """Cria HMAC-SHA256 determinístico para igualdade sem revelar a PII."""

    normalized = value.strip().casefold().encode("utf-8")
    return hmac.new(_pepper, normalized, hashlib.sha256).hexdigest()


def keyed_digest(value: str) -> str:
    """Gera digest HMAC para identificadores internos e rate limit."""

    return hmac.new(_pepper, value.encode("utf-8"), hashlib.sha256).hexdigest()


def refresh_token_digest(user_id: int, token: str) -> str:
    """Associa o digest do refresh token à conta correspondente."""

    return keyed_digest(f"refresh:{user_id}:{token}")


class EncryptedString(TypeDecorator[str]):
    """Transparência SQLAlchemy para texto cifrado, sem persistir PII em claro."""

    impl = Text
    cache_ok = True

    def process_bind_param(
        self, value: str | None, _dialect: Dialect
    ) -> str | None:
        if value is None:
            return None
        return encrypt_value(value)

    def process_result_value(
        self, value: str | None, _dialect: Dialect
    ) -> str | None:
        if value is None:
            return None
        return decrypt_value(value)
