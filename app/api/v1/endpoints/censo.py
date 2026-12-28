"""Rotas paginadas do censo com auditoria e filtros controlados."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, get_current_user, get_db
from app.core.permissions import require_permission
from app.schemas.censo import (
    CensoCreate,
    CensoResponse,
    CensoUpdate,
    PaginatedCensoResponse,
)
from app.services.censo_service import (
    create_record,
    get_record,
    list_records,
    update_record,
)


router = APIRouter(prefix="/censo", tags=["censo previdenciário"])
_read_permission = require_permission("censo:read", get_current_user)
_write_permission = require_permission("censo:write", get_current_user)


@router.post(
    "",
    response_model=CensoResponse,
    status_code=201,
    dependencies=[Depends(_write_permission)],
)
def create_censo_record(
    payload: CensoCreate,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> CensoResponse:
    return create_record(session, request, current_user, payload)


@router.get(
    "",
    response_model=PaginatedCensoResponse,
    dependencies=[Depends(_read_permission)],
)
def get_censo_records(
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
    record_status: Annotated[
        str | None,
        Query(
            alias="status",
            pattern="^(pendente|em_revisao|validado|inconsistente|recenseado)$",
        ),
    ] = None,
    category: Annotated[
        str | None, Query(pattern="^(ativo|aposentado|pensionista)$")
    ] = None,
    exact_search: Annotated[
        str | None, Query(alias="q", min_length=1, max_length=80)
    ] = None,
    organization_id: Annotated[int | None, Query(ge=1)] = None,
) -> PaginatedCensoResponse:
    records, total = list_records(
        session,
        request,
        current_user,
        limit,
        offset,
        record_status,
        category,
        exact_search,
        organization_id,
    )
    return PaginatedCensoResponse(
        items=records, total=total, limit=limit, offset=offset
    )


@router.get(
    "/{record_id}",
    response_model=CensoResponse,
    dependencies=[Depends(_read_permission)],
)
def get_censo_record(
    record_id: int,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> CensoResponse:
    return get_record(session, request, current_user, record_id)


@router.patch(
    "/{record_id}",
    response_model=CensoResponse,
    dependencies=[Depends(_write_permission)],
)
def patch_censo_record(
    record_id: int,
    payload: CensoUpdate,
    request: Request,
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> CensoResponse:
    return update_record(session, request, current_user, record_id, payload)
