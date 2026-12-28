"""Documentos do censo com arquivos criptografados e validade auditável."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class CensoDocument(TimestampMixin, Base):
    __tablename__ = "censo_documents"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pendente', 'validado', 'rejeitado')",
            name="ck_censo_documents_status",
        ),
        CheckConstraint("size_bytes > 0", name="ck_censo_documents_size"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    record_id: Mapped[int] = mapped_column(
        ForeignKey("censo_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parameter_id: Mapped[int] = mapped_column(
        ForeignKey("document_parameters.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    storage_key: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="pendente"
    )
    valid_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    uploaded_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    validated_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
