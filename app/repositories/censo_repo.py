"""Consultas isoladas de registros do censo."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.censo_record import CensoRecord


class CensoRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def by_id(self, record_id: int, *, for_update: bool = False) -> CensoRecord | None:
        statement = select(CensoRecord).where(CensoRecord.id == record_id)
        if for_update:
            statement = statement.with_for_update()
        return self.session.scalar(statement)

    def by_matricula_index(self, index: str) -> CensoRecord | None:
        return self.session.scalar(
            select(CensoRecord).where(CensoRecord.matricula_blind_index == index)
        )

    def page(
        self,
        limit: int,
        offset: int,
        status_filter: str | None,
        category: str | None,
        exact_index: str | None,
        organization_id: int | None = None,
    ) -> tuple[list[CensoRecord], int]:
        statement = select(CensoRecord)
        count_statement = select(func.count()).select_from(CensoRecord)
        conditions = []
        if status_filter is not None:
            conditions.append(CensoRecord.status == status_filter)
        if category is not None:
            conditions.append(CensoRecord.category == category)
        if organization_id is not None:
            conditions.append(CensoRecord.organization_id == organization_id)
        if exact_index is not None:
            conditions.append(
                or_(
                    CensoRecord.cpf_blind_index == exact_index,
                    CensoRecord.matricula_blind_index == exact_index,
                )
            )
        if conditions:
            statement = statement.where(*conditions)
            count_statement = count_statement.where(*conditions)
        total = self.session.scalar(count_statement) or 0
        items = list(
            self.session.scalars(
                statement.order_by(CensoRecord.id.asc()).limit(limit).offset(offset)
            ).all()
        )
        return items, total

    def add(self, record: CensoRecord) -> None:
        self.session.add(record)
