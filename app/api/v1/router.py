"""Composição das rotas da versão atual da API."""

from fastapi import APIRouter

from app.api.v1.endpoints import audit, auth, censo, compliance, users


api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(censo.router)
api_router.include_router(compliance.router)
api_router.include_router(audit.router)
