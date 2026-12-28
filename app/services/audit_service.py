"""Registro compartilhado de acesso a dados pessoais do segurado."""

from datetime import datetime, timezone

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.audit_log import DataAccessLog
from app.models.user import User


def record_data_access(
    session: Session,
    request: Request,
    actor: User,
    record_id: int | None,
    action: str,
) -> None:
    session.add(
        DataAccessLog(
            actor_id=actor.id,
            record_id=record_id,
            action=action,
            client_ip=request.client.host if request.client else "unknown",
            created_at=datetime.now(timezone.utc),
        )
    )
