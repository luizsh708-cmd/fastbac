"""Contratos validados para recenseamento e consultas paginadas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


Category = Literal["ativo", "aposentado", "pensionista"]
RecordStatus = Literal[
    "pendente", "em_revisao", "validado", "inconsistente", "recenseado"
]


def _normalize_digits(value: str) -> str:
    return "".join(character for character in value if character.isdigit())


class CensoCreate(BaseModel):
    organization_id: int | None = Field(default=None, ge=1)
    matricula: str = Field(min_length=1, max_length=80)
    cpf: str = Field(min_length=11, max_length=14)
    category: Category
    vinculo: str = Field(min_length=1, max_length=200)
    truthfulness_term_signed: bool

    @field_validator("matricula", "vinculo")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("O campo não pode ficar vazio.")
        return normalized

    @field_validator("cpf")
    @classmethod
    def normalize_cpf(cls, value: str) -> str:
        digits = _normalize_digits(value)
        if len(digits) != 11 or not digits.isascii():
            raise ValueError("CPF deve conter exatamente 11 dígitos.")
        return digits


class CensoUpdate(BaseModel):
    organization_id: int | None = Field(default=None, ge=1)
    matricula: str | None = Field(default=None, min_length=1, max_length=80)
    cpf: str | None = Field(default=None, min_length=11, max_length=14)
    category: Category | None = None
    vinculo: str | None = Field(default=None, min_length=1, max_length=200)
    status: RecordStatus | None = None
    truthfulness_term_signed: bool | None = None

    @field_validator("matricula", "vinculo")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("O campo não pode ficar vazio.")
        return normalized

    @field_validator("cpf")
    @classmethod
    def normalize_optional_cpf(cls, value: str | None) -> str | None:
        if value is None:
            return None
        digits = _normalize_digits(value)
        if len(digits) != 11 or not digits.isascii():
            raise ValueError("CPF deve conter exatamente 11 dígitos.")
        return digits


class CensoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    organization_id: int | None
    matricula: str
    cpf: str
    category: Category
    vinculo: str
    status: RecordStatus
    truthfulness_term_signed: bool
    created_by: int
    updated_by: int


class PaginatedCensoResponse(BaseModel):
    items: list[CensoResponse]
    total: int
    limit: int
    offset: int
