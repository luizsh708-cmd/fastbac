"""Rotas de consulta de usuário, com paginação e RBAC."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, get_current_user, get_db
from app.core.permissions import require_permission
from app.repositories.user_repo import UserRepository
from app.schemas.user import PaginatedUsersResponse, UserMeResponse


router = APIRouter(prefix="/users", tags=["usuários"])
_users_permission = require_permission("users:read", get_current_user)


@router.get(
    "",
    response_model=PaginatedUsersResponse,
    dependencies=[Depends(_users_permission)],
)
def list_users(
    session: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PaginatedUsersResponse:
    users, total = UserRepository(session).page(limit, offset)
    return PaginatedUsersResponse(items=users, total=total, limit=limit, offset=offset)


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: CurrentUser) -> UserMeResponse:
    return UserMeResponse.model_validate(current_user)
