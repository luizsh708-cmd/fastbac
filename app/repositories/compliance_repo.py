"""Consultas e persistência de órgãos, fotos e documentos RPPS."""

from datetime import datetime, timezone

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.models.censo_document import CensoDocument
from app.models.censo_record import CensoRecord
from app.models.document_parameter import DocumentParameter
from app.models.face_photo import FacePhoto
from app.models.organization import Organization


class ComplianceRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def organization(self, organization_id: int) -> Organization | None:
        return self.session.get(Organization, organization_id)

    def organizations(self, limit: int, offset: int) -> tuple[list[Organization], int]:
        total = self.session.scalar(
            select(func.count()).select_from(Organization).where(Organization.active)
        ) or 0
        items = list(
            self.session.scalars(
                select(Organization)
                .where(Organization.active)
                .order_by(Organization.name)
                .limit(limit)
                .offset(offset)
            ).all()
        )
        return items, total

    def add_organization(self, item: Organization) -> None:
        self.session.add(item)

    def document_parameter(self, parameter_id: int) -> DocumentParameter | None:
        return self.session.get(DocumentParameter, parameter_id)

    def scoped_parameter(
        self,
        organization_id: int | None,
        category: str,
        document_type: str,
    ) -> DocumentParameter | None:
        conditions = [
            DocumentParameter.organization_id.is_(None)
            if organization_id is None
            else or_(
                DocumentParameter.organization_id.is_(None),
                DocumentParameter.organization_id == organization_id,
            ),
            or_(
                DocumentParameter.category.is_(None),
                DocumentParameter.category == category,
            ),
            DocumentParameter.document_type == document_type,
        ]
        candidates = list(
            self.session.scalars(select(DocumentParameter).where(*conditions)).all()
        )
        if not candidates:
            return None

        def rank(parameter: DocumentParameter) -> tuple[int, int, int]:
            organization_match = int(
                organization_id is not None
                and parameter.organization_id == organization_id
            )
            category_match = int(parameter.category == category)
            return (
                organization_match + category_match,
                organization_match,
                parameter.id,
            )

        return max(candidates, key=rank)

    def matching_parameters(
        self, organization_id: int | None, category: str
    ) -> list[DocumentParameter]:
        conditions = [
            DocumentParameter.category.is_(None)
            if category is None
            else or_(
                DocumentParameter.category.is_(None),
                DocumentParameter.category == category,
            ),
            or_(
                DocumentParameter.organization_id.is_(None),
                DocumentParameter.organization_id == organization_id,
            ),
        ]
        candidates = list(
            self.session.scalars(select(DocumentParameter).where(*conditions)).all()
        )
        selected: dict[str, DocumentParameter] = {}
        for candidate in candidates:
            current = selected.get(candidate.document_type)
            if current is None or self._scope_rank(
                candidate, organization_id, category
            ) > self._scope_rank(current, organization_id, category):
                selected[candidate.document_type] = candidate
        return sorted(selected.values(), key=lambda item: item.label.casefold())

    @staticmethod
    def _scope_rank(
        parameter: DocumentParameter, organization_id: int | None, category: str
    ) -> tuple[int, int, int]:
        organization_match = int(
            organization_id is not None
            and parameter.organization_id == organization_id
        )
        category_match = int(parameter.category == category)
        return (
            organization_match + category_match,
            organization_match,
            parameter.id,
        )

    def parameters(
        self,
        limit: int,
        offset: int,
        organization_id: int | None,
        category: str | None,
    ) -> tuple[list[DocumentParameter], int]:
        statement = select(DocumentParameter)
        count_statement = select(func.count()).select_from(DocumentParameter)
        if organization_id is not None:
            statement = statement.where(
                or_(
                    DocumentParameter.organization_id.is_(None),
                    DocumentParameter.organization_id == organization_id,
                )
            )
            count_statement = count_statement.where(
                or_(
                    DocumentParameter.organization_id.is_(None),
                    DocumentParameter.organization_id == organization_id,
                )
            )
        if category is not None:
            statement = statement.where(
                or_(
                    DocumentParameter.category.is_(None),
                    DocumentParameter.category == category,
                )
            )
            count_statement = count_statement.where(
                or_(
                    DocumentParameter.category.is_(None),
                    DocumentParameter.category == category,
                )
            )
        total = self.session.scalar(count_statement) or 0
        items = list(
            self.session.scalars(
                statement.order_by(
                    DocumentParameter.document_type,
                    DocumentParameter.organization_id,
                    DocumentParameter.category,
                )
                .limit(limit)
                .offset(offset)
            ).all()
        )
        return items, total

    def parameter_by_scope(
        self,
        organization_id: int | None,
        category: str | None,
        document_type: str,
        excluding_id: int | None = None,
    ) -> DocumentParameter | None:
        statement = select(DocumentParameter).where(
            DocumentParameter.organization_id == organization_id,
            DocumentParameter.category == category,
            DocumentParameter.document_type == document_type,
        )
        if excluding_id is not None:
            statement = statement.where(DocumentParameter.id != excluding_id)
        return self.session.scalar(statement)

    def add_parameter(self, item: DocumentParameter) -> None:
        self.session.add(item)

    def record(self, record_id: int, *, for_update: bool = False) -> CensoRecord | None:
        statement = select(CensoRecord).where(CensoRecord.id == record_id)
        if for_update:
            statement = statement.with_for_update()
        return self.session.scalar(statement)

    def photo(
        self, record_id: int, angle: str, *, for_update: bool = False
    ) -> FacePhoto | None:
        statement = select(FacePhoto).where(
            FacePhoto.record_id == record_id, FacePhoto.angle == angle
        )
        if for_update:
            statement = statement.with_for_update()
        return self.session.scalar(statement)

    def photos(
        self, record_id: int, limit: int = 100, offset: int = 0
    ) -> tuple[list[FacePhoto], int]:
        statement = select(FacePhoto).where(FacePhoto.record_id == record_id)
        total = self.session.scalar(
            select(func.count()).select_from(FacePhoto).where(
                FacePhoto.record_id == record_id
            )
        ) or 0
        items = list(
            self.session.scalars(
                statement.order_by(FacePhoto.angle).limit(limit).offset(offset)
            ).all()
        )
        return items, total

    def documents_for_record(self, record_id: int) -> list[CensoDocument]:
        return list(
            self.session.scalars(
                select(CensoDocument)
                .where(CensoDocument.record_id == record_id)
                .order_by(CensoDocument.created_at.desc(), CensoDocument.id.desc())
            ).all()
        )

    def page_documents_for_record(
        self, record_id: int, limit: int, offset: int
    ) -> tuple[list[CensoDocument], int]:
        statement = select(CensoDocument).where(CensoDocument.record_id == record_id)
        count_statement = (
            select(func.count())
            .select_from(CensoDocument)
            .where(CensoDocument.record_id == record_id)
        )
        total = self.session.scalar(count_statement) or 0
        items = list(
            self.session.scalars(
                statement.order_by(
                    CensoDocument.created_at.desc(), CensoDocument.id.desc()
                )
                .limit(limit)
                .offset(offset)
            ).all()
        )
        return items, total

    def document(
        self, document_id: int, *, for_update: bool = False
    ) -> CensoDocument | None:
        statement = select(CensoDocument).where(CensoDocument.id == document_id)
        if for_update:
            statement = statement.with_for_update()
        return self.session.scalar(statement)

    def page_documents(
        self,
        limit: int,
        offset: int,
        status_filter: str | None,
        query: str | None,
    ) -> tuple[list[CensoDocument], int]:
        statement = select(CensoDocument)
        count_statement = select(func.count()).select_from(CensoDocument)
        if status_filter is not None:
            statement = statement.where(CensoDocument.status == status_filter)
            count_statement = count_statement.where(CensoDocument.status == status_filter)
        if query is not None and query.isdigit():
            statement = statement.where(CensoDocument.record_id == int(query))
            count_statement = count_statement.where(
                CensoDocument.record_id == int(query)
            )
        total = self.session.scalar(count_statement) or 0
        items = list(
            self.session.scalars(
                statement.order_by(CensoDocument.created_at.desc())
                .limit(limit)
                .offset(offset)
            ).all()
        )
        return items, total

    def document_summary(self) -> tuple[int, int, int, int, int]:
        now = datetime.now(timezone.utc)
        values = self.session.execute(
            select(
                func.count(),
                func.sum(case((CensoDocument.status == "pendente", 1), else_=0)),
                func.sum(case((CensoDocument.status == "validado", 1), else_=0)),
                func.sum(case((CensoDocument.status == "rejeitado", 1), else_=0)),
                func.sum(
                    case(
                        (
                            CensoDocument.valid_until.is_not(None)
                            & (CensoDocument.valid_until < now),
                            1,
                        ),
                        else_=0,
                    )
                ),
            ).select_from(CensoDocument)
        ).one()
        return (
            int(values[0] or 0),
            int(values[1] or 0),
            int(values[2] or 0),
            int(values[3] or 0),
            int(values[4] or 0),
        )

    def add_photo(self, item: FacePhoto) -> None:
        self.session.add(item)

    def add_document(self, item: CensoDocument) -> None:
        self.session.add(item)
