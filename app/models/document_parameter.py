"""Regras de documentos e fotos por órgão e categoria."""

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class DocumentParameter(TimestampMixin, Base):
    __tablename__ = "document_parameters"
    __table_args__ = (
        CheckConstraint(
            "category IS NULL OR category IN ('ativo', 'aposentado', 'pensionista')",
            name="ck_document_parameters_category",
        ),
        CheckConstraint("minimum_count >= 0", name="ck_document_parameters_minimum"),
        CheckConstraint(
            "validity_days IS NULL OR validity_days > 0",
            name="ck_document_parameters_validity",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    document_type: Mapped[str] = mapped_column(String(80), nullable=False)
    label: Mapped[str] = mapped_column(String(160), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    minimum_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    validity_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    allowed_mime_types: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    requires_triple_photo: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )


Index(
    "uq_document_parameters_scope_type",
    func.coalesce(DocumentParameter.organization_id, 0),
    func.coalesce(DocumentParameter.category, ""),
    DocumentParameter.document_type,
    unique=True,
)
