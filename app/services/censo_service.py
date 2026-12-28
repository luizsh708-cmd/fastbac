"""Regras do recenseamento e gravação atômica da trilha de acesso."""


from fastapi import HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.crypto import blind_index
from app.models.censo_record import CensoRecord
from app.models.user import User
from app.repositories.compliance_repo import ComplianceRepository
from app.repositories.censo_repo import CensoRepository
from app.services.audit_service import record_data_access
from app.schemas.censo import CensoCreate, CensoUpdate


def _valid_cpf(cpf: str) -> bool:
    if len(cpf) != 11 or len(set(cpf)) == 1 or not cpf.isascii() or not cpf.isdigit():
        return False
    digits = [int(value) for value in cpf]
    first = (sum(digits[index] * (10 - index) for index in range(9)) * 10) % 11
    first = 0 if first == 10 else first
    second = (sum(digits[index] * (11 - index) for index in range(10)) * 10) % 11
    second = 0 if second == 10 else second
    return digits[9:] == [first, second]


def create_record(
    session: Session,
    request: Request,
    actor: User,
    payload: CensoCreate,
) -> CensoRecord:
    if not _valid_cpf(payload.cpf):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="CPF inválido.",
        )
    if not payload.truthfulness_term_signed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O termo de veracidade deve estar assinado.",
        )
    if payload.organization_id is not None:
        organization = ComplianceRepository(session).organization(
            payload.organization_id
        )
        if organization is None or not organization.active:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Órgão inexistente ou inativo.",
            )
    record = CensoRecord(
        organization_id=payload.organization_id,
        matricula=payload.matricula,
        matricula_blind_index=blind_index(payload.matricula),
        cpf=payload.cpf,
        cpf_blind_index=blind_index(payload.cpf),
        category=payload.category,
        vinculo=payload.vinculo,
        status="pendente",
        truthfulness_term_signed=True,
        created_by=actor.id,
        updated_by=actor.id,
    )
    CensoRepository(session).add(record)
    try:
        session.flush()
        record_data_access(session, request, actor, record.id, "create")
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="CPF ou matrícula já cadastrados.",
        ) from exc
    return record


def list_records(
    session: Session,
    request: Request,
    actor: User,
    limit: int,
    offset: int,
    status_filter: str | None,
    category: str | None,
    exact_search: str | None,
    organization_id: int | None = None,
) -> tuple[list[CensoRecord], int]:
    exact_index = blind_index(exact_search) if exact_search else None
    records, total = CensoRepository(session).page(
        limit, offset, status_filter, category, exact_index, organization_id
    )
    if records:
        for record in records:
            record_data_access(session, request, actor, record.id, "read")
    else:
        record_data_access(session, request, actor, None, "list")
    session.commit()
    return records, total


def get_record(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
) -> CensoRecord:
    record = CensoRepository(session).by_id(record_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro do censo não encontrado.",
        )
    record_data_access(session, request, actor, record.id, "read")
    session.commit()
    return record


def update_record(
    session: Session,
    request: Request,
    actor: User,
    record_id: int,
    payload: CensoUpdate,
) -> CensoRecord:
    repository = CensoRepository(session)
    record = repository.by_id(record_id, for_update=True)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registro do censo não encontrado.",
        )
    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if not updates:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Informe ao menos um campo para atualização.",
        )
    if "cpf" in updates and updates["cpf"] is not None:
        if not _valid_cpf(updates["cpf"]):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="CPF inválido.",
            )
        record.cpf_blind_index = blind_index(updates["cpf"])
    if "matricula" in updates and updates["matricula"] is not None:
        record.matricula_blind_index = blind_index(updates["matricula"])
    resulting_status = updates.get("status", record.status)
    resulting_term = updates.get(
        "truthfulness_term_signed", record.truthfulness_term_signed
    )
    if resulting_status == "validado" and not resulting_term:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Não é possível validar sem termo de veracidade assinado.",
        )
    if "organization_id" in updates and updates["organization_id"] is not None:
        organization = ComplianceRepository(session).organization(
            updates["organization_id"]
        )
        if organization is None or not organization.active:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Órgão inexistente ou inativo.",
            )
    if resulting_status == "recenseado":
        from app.services.compliance_service import build_checklist

        checklist = build_checklist(session, record)
        if checklist.has_critical_pending:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Não é possível recensear: há pendências críticas no checklist RPPS.",
            )
    for field, value in updates.items():
        setattr(record, field, value)
    record.updated_by = actor.id
    record_data_access(session, request, actor, record.id, "update")
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="CPF ou matrícula já cadastrados.",
        ) from exc
    return record
