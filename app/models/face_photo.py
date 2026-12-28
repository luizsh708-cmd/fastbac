"""Fotos faciais criptografadas vinculadas aos ângulos exigidos pelo RPPS."""

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class FacePhoto(TimestampMixin, Base):
    __tablename__ = "face_photos"
    __table_args__ = (
        UniqueConstraint("record_id", "angle", name="uq_face_photos_record_angle"),
        CheckConstraint(
            "angle IN ('front', 'left_profile', 'right_profile')",
            name="ck_face_photos_angle",
        ),
        CheckConstraint("size_bytes > 0", name="ck_face_photos_size"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    record_id: Mapped[int] = mapped_column(
        ForeignKey("censo_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    angle: Mapped[str] = mapped_column(String(20), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    uploaded_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
