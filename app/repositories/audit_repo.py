"""Persistência e consultas paginadas das trilhas de auditoria."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuthAuditLog, DataAccessLog


class AuditRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add_auth(self, item: AuthAuditLog) -> None:
        self.session.add(item)

    def add_access(self, item: DataAccessLog) -> None:
        self.session.add(item)

    def page_auth(
        self,
        limit: int,
        offset: int,
        status_filter: str | None,
        start: datetime | None,
        end: datetime | None,
    ) -> tuple[list[AuthAuditLog], int]:
        statement = select(AuthAuditLog)
        count_statement = select(func.count()).select_from(AuthAuditLog)
        if status_filter is not None:
            statement = statement.where(AuthAuditLog.status == status_filter)
            count_statement = count_statement.where(AuthAuditLog.status == status_filter)
        if start is not None:
            statement = statement.where(AuthAuditLog.created_at >= start)
            count_statement = count_statement.where(AuthAuditLog.created_at >= start)
        if end is not None:
            statement = statement.where(AuthAuditLog.created_at <= end)
            count_statement = count_statement.where(AuthAuditLog.created_at <= end)
        total = self.session.scalar(count_statement) or 0
        items = list(
            self.session.scalars(
                statement.order_by(AuthAuditLog.created_at.desc())
                .limit(limit)
                .offset(offset)
            ).all()
        )
        return items, total
