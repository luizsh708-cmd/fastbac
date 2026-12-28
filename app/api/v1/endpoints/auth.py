"""Rotas públicas de cadastro, login e rotação de refresh token."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from redis import Redis
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, get_redis
from app.core.crypto import blind_index
from app.core.rate_limit import enforce_rate_limit
from app.db.session import get_db
from app.repositories.user_repo import UserRepository
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenResponse
from app.services.auth_service import (
    login_user,
    register_user,
    revoke_refresh_tokens,
    rotate_refresh_token,
)


router = APIRouter(prefix="/auth", tags=["autenticação"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    request: Request,
    session: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis)],
) -> TokenResponse:
    email = str(payload.email).strip().casefold()
    enforce_rate_limit(request, redis_client, "register", blind_index(email))
    return register_user(session, request, payload.name, email, payload.password)


@router.post("/login", response_model=TokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    session: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis)],
) -> TokenResponse:
    user_repository = UserRepository(session)
    if payload.email is not None:
        normalized_email = str(payload.email).strip().casefold()
        identifier: int | str = normalized_email
        user = user_repository.by_email_index(blind_index(normalized_email))
        rate_limit_identities = [blind_index(normalized_email)]
        if user is not None:
            rate_limit_identities.append(f"user_id:{user.id}")
    elif payload.user_id is not None:
        identifier = payload.user_id
        user = user_repository.by_id(payload.user_id)
        rate_limit_identities = [f"user_id:{payload.user_id}"]
        if user is not None:
            rate_limit_identities.append(blind_index(user.email))
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Informe somente o e-mail ou o identificador.",
        )
    enforce_rate_limit(request, redis_client, "login", *rate_limit_identities)
    return login_user(session, request, identifier, payload.password)


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    payload: RefreshRequest,
    request: Request,
    session: Annotated[Session, Depends(get_db)],
    redis_client: Annotated[Redis, Depends(get_redis)],
) -> TokenResponse:
    enforce_rate_limit(request, redis_client, "refresh", str(payload.user_id))
    return rotate_refresh_token(
        session, payload.user_id, payload.refresh_token, request
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    current_user: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> None:
    revoke_refresh_tokens(session, current_user.id)
