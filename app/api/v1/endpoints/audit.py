"""Consulta paginada de tentativas de autenticação para auditores."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, get_current_user, get_db
from app.core.permissions import require_permission
from app.repositories.audit_repo import AuditRepository
from app.schemas.audit import PaginatedAuditResponse


router = APIRouter(prefix="/audit-logs", tags=["auditoria"])
_audit_permission = require_permission("audit:read", get_current_user)


@router.get(
    "",
    response_model=PaginatedAuditResponse,
    dependencies=[Depends(_audit_permission)],
)
def get_audit_logs(
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    status_filter: Annotated[
        str | None, Query(alias="status", pattern="^(ok|failed|locked)$")
    ] = None,
    start: Annotated[datetime | None, Query(alias="from")] = None,
    end: Annotated[datetime | None, Query(alias="to")] = None,
) -> PaginatedAuditResponse:
    _ = current_user
    if any(value is not None and value.tzinfo is None for value in (start, end)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Os limites do período devem incluir fuso horário.",
        )
    if start is not None and end is not None and start > end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="O início do período deve anteceder o fim.",
        )
    items, total = AuditRepository(session).page_auth(
        limit, offset, status_filter, start, end
    )
    return PaginatedAuditResponse(items=items, total=total, limit=limit, offset=offset)
