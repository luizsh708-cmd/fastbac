"""Regras de órgãos, parâmetros, documentos e checklist de conformidade."""

import hashlib
import hmac
import re
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.private_storage import (
    delete_private_file,
    read_private_file,
    store_private_file,
)
from app.models.censo_document import CensoDocument
from app.models.censo_record import CensoRecord
from app.models.document_parameter import DocumentParameter
from app.models.organization import Organization
from app.models.user import User
from app.repositories.compliance_repo import ComplianceRepository
from app.schemas.compliance import (
    CensoChecklistResponse,
    ChecklistDocumentItem,
    DocumentSummaryResponse,
    DocumentParameterCreate,
    DocumentParameterUpdate,
    DocumentStatus,
    OrganizationCreate,
    OrganizationUpdate,
)
from app.services.audit_service import record_data_access


MAX_DOCUMENT_BYTES = 25 * 1024 * 1024
_SHA256_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")


def create_organization(
    session: Session, payload: OrganizationCreate
) -> Organization:
    organization = Organization(
        code=payload.code.strip(),
        name=payload.name.strip(),
        active=True,
    )
    session.add(organization)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O código ou nome do órgão já está cadastrado.",
        ) from exc
    return organization


def update_organization(
    session: Session, organization_id: int, payload: OrganizationUpdate
) -> Organization:
    organization = ComplianceRepository(session).organization(organization_id)
    if organization is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Órgão não encontrado.",
        )
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Informe ao menos um campo para atualização.",
        )
    for field, value in updates.items():
        setattr(organization, field, value)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O código ou nome do órgão já está cadastrado.",
        ) from exc
    return organization


def _validate_parameter_scope(
    session: Session, organization_id: int | None
) -> None:
    if organization_id is None:
        return
    organization = ComplianceRepository(session).organization(organization_id)
    if organization is None or not organization.active:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Órgão inexistente ou inativo.",
        )


def create_document_parameter(
    session: Session, payload: DocumentParameterCreate
) -> DocumentParameter:
    repository = ComplianceRepository(session)
    _validate_parameter_scope(session, payload.organization_id)
    if repository.parameter_by_scope(
        payload.organization_id, payload.category, payload.document_type
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe esse tipo documental no mesmo escopo.",
        )
    parameter = DocumentParameter(**payload.model_dump())
    repository.add_parameter(parameter)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Não foi possível salvar o parâmetro duplicado.",
        ) from exc
    return parameter


def update_document_parameter(
    session: Session,
    parameter_id: int,
    payload: DocumentParameterUpdate,
) -> DocumentParameter:
    repository = ComplianceRepository(session)
    parameter = repository.document_parameter(parameter_id)
    if parameter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Parâmetro documental não encontrado.",
        )
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Informe ao menos um campo para atualização.",
        )
    scope_fields = {"organization_id", "category", "document_type"}
    documents_exist = session.query(CensoDocument.id).filter(
        CensoDocument.parameter_id == parameter.id
    ).first()
    if documents_exist and scope_fields.intersection(updates):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O escopo não pode mudar enquanto houver documentos vinculados.",
        )
    values = {
        "organization_id": parameter.organization_id,
        "category": parameter.category,
        "document_type": parameter.document_type,
        "label": parameter.label,
        "required": parameter.required,
        "minimum_count": parameter.minimum_count,
        "validity_days": parameter.validity_days,
        "allowed_mime_types": parameter.allowed_mime_types,
        "requires_triple_photo": parameter.requires_triple_photo,
    }
    values.update(updates)
    validated = DocumentParameterCreate.model_validate(values)
    _validate_parameter_scope(session, validated.organization_id)
    if repository.parameter_by_scope(
        validated.organization_id,
        validated.category,
        validated.document_type,
        excluding_id=parameter.id,
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe esse tipo documental no mesmo escopo.",
        )
    for field, value in validated.model_dump().items():
        setattr(parameter, field, value)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Não foi possível salvar o parâmetro documental.",
        ) from exc
    return parameter


def delete_document_parameter(session: Session, parameter_id: int) -> None:
    parameter = ComplianceRepository(session).document_parameter(parameter_id)
    if parameter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Parâmetro documental não encontrado.",
        )
    session.delete(parameter)
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="O parâmetro possui documentos vinculados e não pode ser removido.",
        ) from exc


def upload_document(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
    parameter_id: int,
    mime_type: str,
    content: bytes,
    expected_sha256: str,
) -> CensoDocument:
    if not content:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O arquivo do documento está vazio.",
        )
    if len(content) > MAX_DOCUMENT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Cada documento pode ter no máximo 25 MiB.",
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
            detail="A integridade SHA-256 do documento não confere.",
        )
    normalized_mime = mime_type.strip().casefold()
    repository = ComplianceRepository(session)
    record = repository.record(record_id, for_update=True)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro do censo não encontrado.",
        )
    parameter = repository.document_parameter(parameter_id)
    if parameter is None or repository.scoped_parameter(
        record.organization_id, record.category, parameter.document_type
    ) != parameter:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Parâmetro documental fora do escopo deste segurado.",
        )
    if normalized_mime not in parameter.allowed_mime_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="O MIME do arquivo não é permitido pelo parâmetro RPPS.",
        )
    storage_key = store_private_file(content, "documents")
    now = datetime.now(timezone.utc)
    valid_until = (
        now + timedelta(days=parameter.validity_days)
        if parameter.validity_days is not None
        else None
    )
    document = CensoDocument(
        record_id=record.id,
        parameter_id=parameter.id,
        storage_key=storage_key,
        mime_type=normalized_mime,
        sha256=digest,
        size_bytes=len(content),
        status="pendente",
        valid_until=valid_until,
        uploaded_by=actor.id,
    )
    repository.add_document(document)
    record_data_access(session, request, actor, record.id, "document_upload")
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        delete_private_file(storage_key, "documents")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Não foi possível registrar o documento.",
        ) from exc
    return document


def list_record_documents(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
    limit: int,
    offset: int,
) -> tuple[list[CensoDocument], int]:
    repository = ComplianceRepository(session)
    if repository.record(record_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro do censo não encontrado.",
        )
    documents, total = repository.page_documents_for_record(
        record_id, limit, offset
    )
    record_data_access(session, request, actor, record_id, "document_list")
    session.commit()
    return documents, total


def list_documents(
    session: Session,
    request: Request,
    actor: User,
    limit: int,
    offset: int,
    status_filter: DocumentStatus | None,
    query: str | None,
) -> tuple[list[CensoDocument], int]:
    documents, total = ComplianceRepository(session).page_documents(
        limit, offset, status_filter, query
    )
    if documents:
        for document in documents:
            record_data_access(
                session, request, actor, document.record_id, "document_list"
            )
    else:
        record_data_access(session, request, actor, None, "document_list")
    session.commit()
    return documents, total


def get_document_summary(
    session: Session, request: Request, actor: User
) -> DocumentSummaryResponse:
    total, pending, validated, rejected, expired = (
        ComplianceRepository(session).document_summary()
    )
    record_data_access(session, request, actor, None, "document_summary")
    session.commit()
    return DocumentSummaryResponse(
        total=total,
        pending=pending,
        validated=validated,
        rejected=rejected,
        expired=expired,
    )


def get_document(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
    document_id: int,
) -> tuple[CensoDocument, bytes]:
    document = ComplianceRepository(session).document(document_id)
    if document is None or document.record_id != record_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Documento não encontrado.",
        )
    content = read_private_file(document.storage_key, "documents")
    digest = hashlib.sha256(content).hexdigest()
    if not hmac.compare_digest(digest, document.sha256):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Falha na verificação de integridade do documento armazenado.",
        )
    record_data_access(session, request, actor, record_id, "document_read")
    session.commit()
    return document, content


def update_document_status(
    session: Session,
    request: Request,
    actor: User,
    document_id: int,
    new_status: DocumentStatus,
) -> CensoDocument:
    document = ComplianceRepository(session).document(document_id, for_update=True)
    if document is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Documento não encontrado.",
        )
    document.status = new_status
    document.validated_by = actor.id
    record_data_access(
        session, request, actor, document.record_id, "document_validate"
    )
    session.commit()
    return document


def build_checklist(
    session: Session, record: CensoRecord
) -> CensoChecklistResponse:
    repository = ComplianceRepository(session)
    parameters = repository.matching_parameters(
        record.organization_id, record.category
    )
    documents = repository.documents_for_record(record.id)
    now = datetime.now(timezone.utc)
    items: list[ChecklistDocumentItem] = []
    for parameter in parameters:
        related = [
            item for item in documents if item.parameter_id == parameter.id
        ]
        expired = [
            item for item in related if _is_expired(item.valid_until, now)
        ]
        valid_count = sum(
            item.status == "validado" and item not in expired for item in related
        )
        pending_count = sum(item.status == "pendente" for item in related)
        missing_count = max(0, parameter.minimum_count - valid_count)
        critical = parameter.required and missing_count > 0
        items.append(
            ChecklistDocumentItem(
                parameter_id=parameter.id,
                document_type=parameter.document_type,
                label=parameter.label,
                required=parameter.required,
                minimum_count=parameter.minimum_count,
                valid_count=valid_count,
                pending_count=pending_count,
                expired_count=len(expired),
                missing_count=missing_count,
                has_critical_pending=critical,
            )
        )
    requires_triple_photo = any(
        parameter.requires_triple_photo for parameter in parameters
    )
    photos, _ = repository.photos(record.id)
    photo_angles = {photo.angle for photo in photos}
    all_angles = ("front", "left_profile", "right_profile")
    missing_angles = (
        [angle for angle in all_angles if angle not in photo_angles]
        if requires_triple_photo
        else []
    )
    has_critical_pending = bool(missing_angles) or any(
        item.has_critical_pending for item in items
    )
    return CensoChecklistResponse(
        record_id=record.id,
        requires_triple_photo=requires_triple_photo,
        missing_photo_angles=missing_angles,
        documents=items,
        has_critical_pending=has_critical_pending,
    )


def _is_expired(valid_until: datetime | None, now: datetime) -> bool:
    if valid_until is None:
        return False
    comparable = (
        valid_until.replace(tzinfo=timezone.utc)
        if valid_until.tzinfo is None
        else valid_until
    )
    return comparable < now
