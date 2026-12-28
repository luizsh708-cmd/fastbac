"""Requisitos documentais, fotos privadas e defesa de autenticação."""

from alembic import op
import sqlalchemy as sa


revision = "0002_rpps_compliance_security"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "failed_login_attempts",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )
    op.add_column(
        "users", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column(
            "failed_refresh_attempts",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )

    op.drop_constraint("ck_auth_audit_status", "auth_audit_logs", type_="check")
    op.create_check_constraint(
        "ck_auth_audit_status",
        "auth_audit_logs",
        "status IN ('ok', 'failed', 'locked')",
    )

    op.drop_constraint("ck_censo_status", "censo_records", type_="check")
    op.create_check_constraint(
        "ck_censo_status",
        "censo_records",
        "status IN ('pendente', 'em_revisao', 'validado', 'inconsistente', 'recenseado')",
    )
    op.create_table(
        "organizations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code", name="uq_organizations_code"),
        sa.UniqueConstraint("name", name="uq_organizations_name"),
    )
    op.add_column(
        "censo_records", sa.Column("organization_id", sa.Integer(), nullable=True)
    )
    op.create_foreign_key(
        "fk_censo_records_organization_id_organizations",
        "censo_records",
        "organizations",
        ["organization_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        "ix_censo_records_organization_id",
        "censo_records",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_censo_organization_category",
        "censo_records",
        ["organization_id", "category"],
        unique=False,
    )

    op.create_table(
        "document_parameters",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column("category", sa.String(length=20), nullable=True),
        sa.Column("document_type", sa.String(length=80), nullable=False),
        sa.Column("label", sa.String(length=160), nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False),
        sa.Column("minimum_count", sa.Integer(), nullable=False),
        sa.Column("validity_days", sa.Integer(), nullable=True),
        sa.Column("allowed_mime_types", sa.JSON(), nullable=False),
        sa.Column("requires_triple_photo", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IS NULL OR category IN ('ativo', 'aposentado', 'pensionista')",
            name="ck_document_parameters_category",
        ),
        sa.CheckConstraint(
            "minimum_count >= 0", name="ck_document_parameters_minimum"
        ),
        sa.CheckConstraint(
            "validity_days IS NULL OR validity_days > 0",
            name="ck_document_parameters_validity",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "uq_document_parameters_scope_type",
        "document_parameters",
        [
            sa.text("coalesce(organization_id, 0)"),
            sa.text("coalesce(category, '')"),
            "document_type",
        ],
        unique=True,
    )
    op.create_index(
        "ix_document_parameters_organization_id",
        "document_parameters",
        ["organization_id"],
        unique=False,
    )

    op.create_table(
        "face_photos",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("record_id", sa.Integer(), nullable=False),
        sa.Column("angle", sa.String(length=20), nullable=False),
        sa.Column("storage_key", sa.String(length=32), nullable=False),
        sa.Column("mime_type", sa.String(length=80), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("uploaded_by", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "angle IN ('front', 'left_profile', 'right_profile')",
            name="ck_face_photos_angle",
        ),
        sa.CheckConstraint("size_bytes > 0", name="ck_face_photos_size"),
        sa.ForeignKeyConstraint(
            ["record_id"], ["censo_records.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("record_id", "angle", name="uq_face_photos_record_angle"),
        sa.UniqueConstraint("storage_key", name="uq_face_photos_storage_key"),
    )
    op.create_index("ix_face_photos_record_id", "face_photos", ["record_id"])

    op.create_table(
        "censo_documents",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("record_id", sa.Integer(), nullable=False),
        sa.Column("parameter_id", sa.Integer(), nullable=False),
        sa.Column("storage_key", sa.String(length=32), nullable=False),
        sa.Column("mime_type", sa.String(length=120), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("uploaded_by", sa.Integer(), nullable=False),
        sa.Column("validated_by", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('pendente', 'validado', 'rejeitado')",
            name="ck_censo_documents_status",
        ),
        sa.CheckConstraint("size_bytes > 0", name="ck_censo_documents_size"),
        sa.ForeignKeyConstraint(
            ["record_id"], ["censo_records.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["parameter_id"], ["document_parameters.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["validated_by"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("storage_key", name="uq_censo_documents_storage_key"),
    )
    op.create_index("ix_censo_documents_record_id", "censo_documents", ["record_id"])
    op.create_index(
        "ix_censo_documents_parameter_id", "censo_documents", ["parameter_id"]
    )


def downgrade() -> None:
    op.drop_table("censo_documents")
    op.drop_table("face_photos")
    op.drop_index(
        "uq_document_parameters_scope_type",
        table_name="document_parameters",
    )
    op.drop_index(
        "ix_document_parameters_organization_id",
        table_name="document_parameters",
    )
    op.drop_table("document_parameters")
    op.drop_index("ix_censo_organization_category", table_name="censo_records")
    op.drop_index("ix_censo_records_organization_id", table_name="censo_records")
    op.drop_constraint(
        "fk_censo_records_organization_id_organizations",
        "censo_records",
        type_="foreignkey",
    )
    op.drop_column("censo_records", "organization_id")
    op.drop_table("organizations")
    op.drop_constraint("ck_censo_status", "censo_records", type_="check")
    op.create_check_constraint(
        "ck_censo_status",
        "censo_records",
        "status IN ('pendente', 'em_revisao', 'validado', 'inconsistente')",
    )
    op.drop_constraint("ck_auth_audit_status", "auth_audit_logs", type_="check")
    op.create_check_constraint(
        "ck_auth_audit_status",
        "auth_audit_logs",
        "status IN ('ok', 'failed')",
    )
    op.drop_column("users", "failed_refresh_attempts")
    op.drop_column("users", "locked_until")
    op.drop_column("users", "failed_login_attempts")
