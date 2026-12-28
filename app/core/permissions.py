"""Autorização RBAC para operações do censo previdenciário."""

from collections.abc import Callable
from enum import StrEnum

from fastapi import Depends, HTTPException, status

from app.models.user import User


class Role(StrEnum):
    RECENSEADOR = "recenseador"
    AUDITOR = "auditor"
    GESTOR = "gestor"
    SERVIDOR = "servidor"


_PERMISSIONS: dict[str, frozenset[str]] = {
    Role.RECENSEADOR: frozenset(
        {"censo:read", "censo:write", "documents:read", "documents:write"}
    ),
    Role.AUDITOR: frozenset({"censo:read", "audit:read", "users:read"}),
    Role.GESTOR: frozenset(
        {
            "censo:read",
            "censo:write",
            "audit:read",
            "users:read",
            "documents:read",
            "documents:write",
            "documents:manage",
        }
    ),
    Role.SERVIDOR: frozenset(),
}


def require_permission(
    permission: str,
    current_user_dependency: Callable[..., User],
) -> Callable[..., User]:
    """Cria dependência FastAPI que nega por padrão."""

    def dependency(user: User = Depends(current_user_dependency)) -> User:
        if permission not in _PERMISSIONS.get(user.role, frozenset()):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso negado.",
            )
        return user

    return dependency
