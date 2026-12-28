"""Regras de captura, integridade e acesso às fotos multiângulo."""

import hashlib
import hmac
import re

from fastapi import HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.private_storage import (
    delete_private_file,
    read_private_file,
    store_private_file,
)
from app.models.face_photo import FacePhoto
from app.models.user import User
from app.repositories.compliance_repo import ComplianceRepository
from app.schemas.compliance import PhotoAngle
from app.services.audit_service import record_data_access


MAX_PHOTO_BYTES = 10 * 1024 * 1024
ALLOWED_PHOTO_MIME_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
_SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
_PHOTO_SIGNATURES = {
    "image/jpeg": lambda value: value.startswith(b"\xff\xd8\xff"),
    "image/png": lambda value: value.startswith(b"\x89PNG\r\n\x1a\n"),
    "image/webp": lambda value: (
        len(value) >= 12 and value[:4] == b"RIFF" and value[8:12] == b"WEBP"
    ),
}


def _validate_upload(
    content: bytes, mime_type: str, expected_sha256: str
) -> str:
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O arquivo da foto está vazio.",
        )
    if len(content) > MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Cada foto pode ter no máximo 10 MiB.",
        )
    normalized_mime = mime_type.strip().casefold()
    if normalized_mime not in ALLOWED_PHOTO_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Formato de foto não permitido. Use JPEG, PNG ou WebP.",
        )
    if not _PHOTO_SIGNATURES[normalized_mime](content):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="O conteúdo do arquivo não corresponde ao MIME declarado.",
        )
    if not _SHA256_PATTERN.fullmatch(expected_sha256):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Informe o SHA-256 esperado no cabeçalho X-Content-SHA256.",
        )
    digest = hashlib.sha256(content).hexdigest()
    if not hmac.compare_digest(digest, expected_sha256.casefold()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A integridade SHA-256 da foto não confere.",
        )
    return digest


def list_photos(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
    limit: int,
    offset: int,
) -> tuple[list[FacePhoto], int]:
    repository = ComplianceRepository(session)
    if repository.record(record_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro do censo não encontrado.",
        )
    photos, total = repository.photos(record_id, limit, offset)
    record_data_access(session, request, actor, record_id, "photo_list")
    session.commit()
    return photos, total


def upload_photo(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
    angle: PhotoAngle,
    mime_type: str,
    content: bytes,
    expected_sha256: str,
) -> FacePhoto:
    digest = _validate_upload(content, mime_type, expected_sha256)
    repository = ComplianceRepository(session)
    if repository.record(record_id, for_update=True) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro do censo não encontrado.",
        )
    existing = repository.photo(record_id, angle, for_update=True)
    storage_key = store_private_file(content, "photos")
    old_storage_key = existing.storage_key if existing is not None else None
    if existing is None:
        photo = FacePhoto(
            record_id=record_id,
            angle=angle,
            storage_key=storage_key,
            mime_type=mime_type.casefold(),
            sha256=digest,
            size_bytes=len(content),
            uploaded_by=actor.id,
        )
        repository.add_photo(photo)
    else:
        photo = existing
        photo.storage_key = storage_key
        photo.mime_type = mime_type.casefold()
        photo.sha256 = digest
        photo.size_bytes = len(content)
        photo.uploaded_by = actor.id
    record_data_access(session, request, actor, record_id, "photo_upload")
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        delete_private_file(storage_key, "photos")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma foto para este ângulo; recarregue e tente novamente.",
        ) from exc
    if old_storage_key is not None:
        delete_private_file(old_storage_key, "photos")
    return photo


def get_photo(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
    angle: PhotoAngle,
) -> tuple[FacePhoto, bytes]:
    repository = ComplianceRepository(session)
    photo = repository.photo(record_id, angle)
    if photo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Foto não encontrada.",
        )
    content = read_private_file(photo.storage_key, "photos")
    actual_digest = hashlib.sha256(content).hexdigest()
    if not hmac.compare_digest(actual_digest, photo.sha256):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Falha na verificação de integridade da foto armazenada.",
        )
    record_data_access(session, request, actor, record_id, "photo_read")
    session.commit()
    return photo, content


def delete_photo(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
    angle: PhotoAngle,
) -> None:
    repository = ComplianceRepository(session)
    photo = repository.photo(record_id, angle, for_update=True)
    if photo is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Foto não encontrada.",
        )
    storage_key = photo.storage_key
    session.delete(photo)
    record_data_access(session, request, actor, record_id, "photo_delete")
    session.commit()
    delete_private_file(storage_key, "photos")
