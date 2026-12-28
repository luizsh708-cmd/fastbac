"""Armazenamento privado local para arquivos cifrados fora da pasta web."""

import os
import re
import secrets
from pathlib import Path
from typing import Literal

from app.core.config import get_settings
from app.core.crypto import decrypt_bytes, encrypt_bytes


StoragePurpose = Literal["photos", "documents"]
_STORAGE_KEY_PATTERN = re.compile(r"^[0-9a-f]{32}$")


def _storage_directory(purpose: StoragePurpose) -> Path:
    directory = get_settings().private_storage_root / purpose
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    directory.chmod(0o700)
    return directory


def store_private_file(value: bytes, purpose: StoragePurpose) -> str:
    """Grava ciphertext com nome aleatório e permissões somente do serviço."""

    storage_key = secrets.token_hex(16)
    path = _storage_directory(purpose) / storage_key
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "wb") as file:
        file.write(encrypt_bytes(value, purpose))
    return storage_key


def read_private_file(storage_key: str, purpose: StoragePurpose) -> bytes:
    """Lê e autentica o ciphertext sem aceitar caminhos fornecidos pelo cliente."""

    if not _STORAGE_KEY_PATTERN.fullmatch(storage_key):
        raise ValueError("Chave interna de armazenamento inválida.")
    encrypted = (_storage_directory(purpose) / storage_key).read_bytes()
    return decrypt_bytes(encrypted, purpose)


def delete_private_file(storage_key: str, purpose: StoragePurpose) -> None:
    """Remove um arquivo interno após a exclusão transacional do registro."""

    if not _STORAGE_KEY_PATTERN.fullmatch(storage_key):
        raise ValueError("Chave interna de armazenamento inválida.")
    (_storage_directory(purpose) / storage_key).unlink(missing_ok=True)
