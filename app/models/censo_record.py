"""Registro de segurado e atributos do recenseamento."""

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedString
from app.db.base import Base, TimestampMixin


class CensoRecord(TimestampMixin, Base):
    __tablename__ = "censo_records"
    __table_args__ = (
        CheckConstraint(
            "category IN ('ativo', 'aposentado', 'pensionista')",
            name="ck_censo_category",
        ),
        CheckConstraint(
            "status IN ('pendente', 'em_revisao', 'validado', 'inconsistente', 'recenseado')",
            name="ck_censo_status",
        ),
        Index("uq_censo_matricula_blind_index", "matricula_blind_index", unique=True),
        Index("uq_censo_cpf_blind_index", "cpf_blind_index", unique=True),
        Index("ix_censo_status_category", "status", "category"),
        Index("ix_censo_organization_category", "organization_id", "category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    organization_id: Mapped[int | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    matricula: Mapped[str] = mapped_column(
        "matricula_encrypted", EncryptedString(), nullable=False
    )
    matricula_blind_index: Mapped[str] = mapped_column(String(64), nullable=False)
    cpf: Mapped[str] = mapped_column("cpf_encrypted", EncryptedString(), nullable=False)
    cpf_blind_index: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(20), nullable=False)
    vinculo: Mapped[str] = mapped_column(
        "vinculo_encrypted", EncryptedString(), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pendente")
    truthfulness_term_signed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    created_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    updated_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
