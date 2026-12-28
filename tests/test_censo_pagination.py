"""Verifica paginação, filtros e auditoria de consultas do censo."""

from app.models.audit_log import DataAccessLog
from app.services.auth_service import register_user
from app.services.censo_service import create_record, get_record, list_records
from app.schemas.censo import CensoCreate
from sqlalchemy import text


def test_censo_pages_are_filtered_and_audited(db_session, request_stub):
    auth = register_user(
        db_session,
        request_stub,
        "Recenseador",
        "censo@example.com",
        "senha-forte-de-teste-2026",
    )
    from app.models.user import User

    actor = db_session.get(User, auth.user_id)
    assert actor is not None
    records = [
        ("52998224725", "MAT-001", "ativo"),
        ("11144477735", "MAT-002", "aposentado"),
        ("93541134780", "MAT-003", "pensionista"),
    ]
    for cpf, matricula, category in records:
        create_record(
            db_session,
            request_stub,
            actor,
            CensoCreate(
                cpf=cpf,
                matricula=matricula,
                category=category,
                vinculo="Vínculo estatutário",
                truthfulness_term_signed=True,
            ),
        )
    stored_pii = db_session.execute(
        text("SELECT cpf_encrypted, matricula_encrypted FROM censo_records")
    ).all()
    ciphertexts = " ".join(value for row in stored_pii for value in row)
    assert "52998224725" not in ciphertexts
    assert "MAT-001" not in ciphertexts

    page, total = list_records(
        db_session, request_stub, actor, 2, 0, None, None, None
    )
    assert total == 3
    assert len(page) == 2
    filtered, filtered_total = list_records(
        db_session, request_stub, actor, 10, 0, None, "aposentado", None
    )
    assert filtered_total == 1
    assert filtered[0].matricula == "MAT-002"
    detail = get_record(db_session, request_stub, actor, filtered[0].id)
    assert detail.matricula == "MAT-002"
    assert db_session.query(DataAccessLog).count() == 7


def test_api_routes_publish_expected_shapes():
    from app.main import app

    paths = app.openapi()["paths"]
    assert "/api/v1/auth/register" in paths
    assert "/api/v1/auth/refresh" in paths
    assert "/api/v1/censo" in paths
    assert "/api/v1/censo/{record_id}" in paths
    assert "/api/v1/users/me" in paths
    assert "/api/v1/audit-logs" in paths
    description = app.openapi()["info"]["description"]
    assert "`FIELD_ENCRYPTION_KEY`" in description
    assert "`DATABASE_URL`" in description
    assert "não são exibidos" in description
    assert "/api/v1/auth/logout" in paths


def test_frontend_and_static_assets_are_served_without_external_services():
    from contextlib import asynccontextmanager

    from fastapi.testclient import TestClient

    from app.main import app

    @asynccontextmanager
    async def local_lifespan(_application):
        yield

    previous_lifespan = app.router.lifespan_context
    app.router.lifespan_context = local_lifespan
    try:
        with TestClient(app) as client:
            page = client.get("/")
            routes = [
                client.get("/dashboard"),
                client.get("/segurados"),
                client.get("/segurados/1"),
                client.get("/documentos"),
            ]
            health = client.get("/health")
            script = client.get("/app.js")
            stylesheet = client.get("/styles.css")
    finally:
        app.router.lifespan_context = previous_lifespan

    assert page.status_code == 200
    assert "Censo Previdenciário RPPS" in page.text
    assert script.status_code == 200
    assert "api/v1" in script.text
    assert stylesheet.status_code == 200
    assert all(route.status_code == 200 for route in routes)
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
