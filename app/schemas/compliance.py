"""Contratos para órgãos, parâmetros, documentos e fotos do RPPS."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Category = Literal["ativo", "aposentado", "pensionista"]
PhotoAngle = Literal["front", "left_profile", "right_profile"]
DocumentStatus = Literal["pendente", "validado", "rejeitado"]


class OrganizationCreate(BaseModel):
    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=200)

    @field_validator("code", "name")
    @classmethod
    def strip_organization_values(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("O campo não pode ficar vazio.")
        return normalized


class OrganizationUpdate(BaseModel):
    code: str | None = Field(default=None, min_length=1, max_length=40)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    active: bool | None = None

    @field_validator("code", "name")
    @classmethod
    def strip_optional_values(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("O campo não pode ficar vazio.")
        return normalized


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    active: bool


class PaginatedOrganizationsResponse(BaseModel):
    items: list[OrganizationResponse]
    total: int
    limit: int
    offset: int


class DocumentParameterCreate(BaseModel):
    organization_id: int | None = Field(default=None, ge=1)
    category: Category | None = None
    document_type: str = Field(
        min_length=2,
        max_length=80,
        pattern=r"^[a-z0-9][a-z0-9_-]*$",
    )
    label: str = Field(min_length=1, max_length=160)
    required: bool = True
    minimum_count: int = Field(default=1, ge=0, le=50)
    validity_days: int | None = Field(default=None, gt=0, le=36500)
    allowed_mime_types: list[str] = Field(min_length=1, max_length=10)
    requires_triple_photo: bool = False

    @field_validator("label")
    @classmethod
    def strip_label(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("O nome do documento não pode ficar vazio.")
        return normalized

    @field_validator("allowed_mime_types")
    @classmethod
    def normalize_mime_types(cls, values: list[str]) -> list[str]:
        normalized = [value.strip().casefold() for value in values]
        if any("/" not in value or value == "*/*" for value in normalized):
            raise ValueError("Informe tipos MIME explícitos, sem curingas.")
        if len(set(normalized)) != len(normalized):
            raise ValueError("A lista MIME não pode conter duplicatas.")
        return normalized

    @model_validator(mode="after")
    def require_minimum_for_mandatory_document(self) -> "DocumentParameterCreate":
        if self.required and self.minimum_count < 1:
            raise ValueError("Documento obrigatório exige quantidade mínima positiva.")
        return self


class DocumentParameterUpdate(BaseModel):
    organization_id: int | None = Field(default=None, ge=1)
    category: Category | None = None
    document_type: str | None = Field(
        default=None,
        min_length=2,
        max_length=80,
        pattern=r"^[a-z0-9][a-z0-9_-]*$",
    )
    label: str | None = Field(default=None, min_length=1, max_length=160)
    required: bool | None = None
    minimum_count: int | None = Field(default=None, ge=0, le=50)
    validity_days: int | None = Field(default=None, gt=0, le=36500)
    allowed_mime_types: list[str] | None = Field(default=None, min_length=1, max_length=10)
    requires_triple_photo: bool | None = None


class DocumentParameterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int | None
    category: Category | None
    document_type: str
    label: str
    required: bool
    minimum_count: int
    validity_days: int | None
    allowed_mime_types: list[str]
    requires_triple_photo: bool


class PaginatedDocumentParametersResponse(BaseModel):
    items: list[DocumentParameterResponse]
    total: int
    limit: int
    offset: int


class FacePhotoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    record_id: int
    angle: PhotoAngle
    mime_type: str
    sha256: str
    size_bytes: int
    created_at: datetime


class PaginatedFacePhotosResponse(BaseModel):
    items: list[FacePhotoResponse]
    total: int
    limit: int
    offset: int


class CensoDocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    record_id: int
    parameter_id: int
    mime_type: str
    sha256: str
    size_bytes: int
    status: DocumentStatus
    valid_until: datetime | None
    uploaded_by: int
    validated_by: int | None
    created_at: datetime


class PaginatedCensoDocumentsResponse(BaseModel):
    items: list[CensoDocumentResponse]
    total: int
    limit: int
    offset: int


class DocumentSummaryResponse(BaseModel):
    total: int
    pending: int
    validated: int
    rejected: int
    expired: int


class DocumentStatusUpdate(BaseModel):
    status: Literal["validado", "rejeitado"]


class ChecklistDocumentItem(BaseModel):
    parameter_id: int
    document_type: str
    label: str
    required: bool
    minimum_count: int
    valid_count: int
    pending_count: int
    expired_count: int
    missing_count: int
    has_critical_pending: bool


class CensoChecklistResponse(BaseModel):
    record_id: int
    requires_triple_photo: bool
    missing_photo_angles: list[PhotoAngle]
    documents: list[ChecklistDocumentItem]
    has_critical_pending: bool
