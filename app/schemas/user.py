"""Contratos públicos de usuário e paginação."""

from pydantic import BaseModel, ConfigDict, EmailStr


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: EmailStr
    role: str


class PaginatedUsersResponse(BaseModel):
    items: list[UserSummary]
    total: int
    limit: int
    offset: int


class UserMeResponse(UserSummary):
    pass
