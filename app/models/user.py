"""Usuários e credenciais do sistema RPPS."""

from datetime import datetime

from sqlalchemy import CheckConstraint, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.crypto import EncryptedString
from app.db.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("id BETWEEN 1 AND 999", name="ck_users_short_id"),
        CheckConstraint(
            "role IN ('recenseador', 'auditor', 'gestor', 'servidor')",
            name="ck_users_role",
        ),
        Index("uq_users_email_blind_index", "email_blind_index", unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column("name_encrypted", EncryptedString(), nullable=False)
    email: Mapped[str] = mapped_column(
        "email_encrypted", EncryptedString(), nullable=False
    )
    email_blind_index: Mapped[str] = mapped_column(String(64), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="recenseador")
    failed_login_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    locked_until: Mapped[datetime | None] = mapped_column(nullable=True)
    failed_refresh_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
