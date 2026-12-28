"""Contratos públicos de autenticação sem hashes ou segredos persistidos."""

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=12, max_length=1024)

    @field_validator("password")
    @classmethod
    def limit_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 1024:
            raise ValueError("A senha excede o limite de 1024 bytes.")
        return value


class LoginRequest(BaseModel):
    user_id: int | None = Field(default=None, ge=1, le=999)
    email: EmailStr | None = None
    password: str = Field(min_length=1, max_length=1024)

    @model_validator(mode="after")
    def require_single_identifier(self) -> "LoginRequest":
        if (self.user_id is None) == (self.email is None):
            raise ValueError("Informe somente o e-mail ou o identificador.")
        return self

    @field_validator("password")
    @classmethod
    def limit_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 1024:
            raise ValueError("A senha excede o limite de 1024 bytes.")
        return value


class RefreshRequest(BaseModel):
    user_id: int = Field(ge=1, le=999)
    refresh_token: str = Field(pattern=r"^[0-9]{8}$")


class TokenResponse(BaseModel):
    user_id: int
    role: str
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
