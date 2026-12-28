"""Configuração validada da aplicação."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlparse

from pydantic import Field, SecretStr, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Segredos e parâmetros validados antes de iniciar a API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
    )

    app_env: Literal["development", "test", "production"] = Field(
        default="development", alias="APP_ENV"
    )
    database_url: str = Field(alias="DATABASE_URL")
    redis_url: str = Field(alias="REDIS_URL")
    jwt_secret_key: SecretStr = Field(alias="JWT_SECRET_KEY")
    field_encryption_key: SecretStr = Field(alias="FIELD_ENCRYPTION_KEY")
    hmac_pepper: SecretStr = Field(alias="HMAC_PEPPER")
    algorithm: str = Field(default="HS256", alias="ALGORITHM")
    access_token_expire_minutes: int = Field(
        default=30, gt=0, le=1440, alias="ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    refresh_token_expire_days: int = Field(
        default=7, gt=0, le=90, alias="REFRESH_TOKEN_EXPIRE_DAYS"
    )
    force_https: bool = Field(default=False, alias="FORCE_HTTPS")
    rate_limit_attempts: int = Field(default=5, gt=0, le=100)
    rate_limit_window_seconds: int = Field(default=60, gt=0, le=3600)
    login_lockout_attempts: int = Field(default=5, gt=0, le=20)
    login_lockout_base_seconds: int = Field(default=30, gt=0, le=3600)
    login_lockout_max_seconds: int = Field(default=900, gt=0, le=86400)
    refresh_failure_revoke_attempts: int = Field(default=5, gt=0, le=20)
    private_storage_root: Path = Field(
        default=Path("/var/lib/fastbac/private-uploads"),
        alias="PRIVATE_STORAGE_ROOT",
    )

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, value: str, info: ValidationInfo) -> str:
        parsed = urlparse(value)
        postgres_url = parsed.scheme == "postgresql+psycopg" and parsed.hostname
        test_sqlite_url = (
            info.data.get("app_env") == "test"
            and parsed.scheme == "sqlite+pysqlite"
        )
        if not postgres_url and not test_sqlite_url:
            raise ValueError("DATABASE_URL deve usar PostgreSQL com psycopg 3.")
        return value

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, value: str) -> str:
        parsed = urlparse(value)
        if parsed.scheme not in {"redis", "rediss"} or not parsed.hostname:
            raise ValueError("REDIS_URL deve usar redis:// ou rediss://.")
        return value

    @field_validator("jwt_secret_key", "hmac_pepper")
    @classmethod
    def validate_long_secrets(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode("utf-8")) < 32:
            raise ValueError("Segredos JWT e HMAC devem ter pelo menos 32 bytes.")
        return value

    @field_validator("algorithm")
    @classmethod
    def validate_algorithm(cls, value: str) -> str:
        if value != "HS256":
            raise ValueError("Somente o algoritmo JWT HS256 está habilitado.")
        return value

    @model_validator(mode="after")
    def validate_encryption_key(self) -> Self:
        import base64
        import binascii

        try:
            key = base64.urlsafe_b64decode(
                self.field_encryption_key.get_secret_value().encode("ascii")
            )
        except (UnicodeEncodeError, binascii.Error) as exc:
            raise ValueError(
                "FIELD_ENCRYPTION_KEY deve ser base64 URL-safe válido."
            ) from exc
        if len(key) != 32:
            raise ValueError("FIELD_ENCRYPTION_KEY deve decodificar para 32 bytes.")
        if self.login_lockout_max_seconds < self.login_lockout_base_seconds:
            raise ValueError(
                "LOGIN_LOCKOUT_MAX_SECONDS deve ser maior ou igual ao tempo base."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    """Carrega uma única instância de configuração validada."""

    return Settings()
