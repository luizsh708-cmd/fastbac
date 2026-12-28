"""Contratos de leitura dos registros de auditoria."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AuditLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    identity: str
    status: Literal["ok", "failed", "locked"]
    reason: str
    client_ip: str
    created_at: datetime


class PaginatedAuditResponse(BaseModel):
    items: list[AuditLogItem]
    total: int
    limit: int
    offset: int
