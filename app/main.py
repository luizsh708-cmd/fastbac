"""Inicialização FastAPI, headers de segurança e ciclo de vida de serviços."""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI, Request, Response, status
from fastapi.responses import FileResponse
from redis import Redis
from redis.exceptions import RedisError
from starlette.middleware.base import RequestResponseEndpoint
from starlette.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.db.session import engine


settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    redis_client = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5,
    )
    try:
        redis_client.ping()
    except RedisError as exc:
        redis_client.close()
        raise RuntimeError("Não foi possível conectar ao Redis configurado.") from exc
    application.state.redis = redis_client
    try:
        yield
    finally:
        redis_client.close()
        engine.dispose()


app = FastAPI(
    title="Censo Previdenciário RPPS",
    version="1.0.0",
    description="""
## Configuração do servidor

Parâmetros do ambiente usados pela aplicação. Os valores de segredos e URLs
de conexão não são exibidos nesta documentação nem disponibilizados por endpoint.

| Variável | Obrigatória | Finalidade / padrão |
|---|---:|---|
| `DATABASE_URL` | Sim | URL PostgreSQL com `postgresql+psycopg`. |
| `REDIS_URL` | Sim | URL `redis://` ou `rediss://` para rate limit. |
| `JWT_SECRET_KEY` | Sim | Segredo de assinatura JWT, mínimo de 32 bytes. |
| `FIELD_ENCRYPTION_KEY` | Sim | Chave AES-256-GCM em Base64 URL-safe, 32 bytes decodificados. |
| `HMAC_PEPPER` | Sim | Segredo dos blind indexes e hashes HMAC, mínimo de 32 bytes. |
| `APP_ENV` | Não | Ambiente de execução; padrão `development`. |
| `ALGORITHM` | Não | Algoritmo JWT; somente `HS256` é aceito. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Não | Duração do access token; padrão `30`, intervalo `1..1440`. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Não | Duração do refresh token; padrão `7`, intervalo `1..90`. |
| `FORCE_HTTPS` | Não | Rejeita requisições HTTP; padrão `false`. |
| `RATE_LIMIT_ATTEMPTS` | Não | Tentativas por janela; padrão `5`, intervalo `1..100`. |
| `RATE_LIMIT_WINDOW_SECONDS` | Não | Duração da janela de rate limit; padrão `60`, intervalo `1..3600`. |
| `LOGIN_LOCKOUT_ATTEMPTS` | Não | Falhas para iniciar bloqueio; padrão `5`. |
| `LOGIN_LOCKOUT_BASE_SECONDS` | Não | Bloqueio inicial após atingir o limite; padrão `30`. |
| `LOGIN_LOCKOUT_MAX_SECONDS` | Não | Teto do backoff exponencial; padrão `900`. |
| `REFRESH_FAILURE_REVOKE_ATTEMPTS` | Não | Falhas de refresh para revogar tokens; padrão `5`. |
| `PRIVATE_STORAGE_ROOT` | Não | Diretório privado persistente para arquivos cifrados. |

`POSTGRES_DB`, `POSTGRES_USER` e `POSTGRES_PASSWORD` são usados pelo Docker
Compose para inicializar o PostgreSQL. `DATABASE_URL` deve conter credenciais
compatíveis. Nunca publique valores reais de `.env`.
""",
    lifespan=lifespan,
)
app.include_router(api_router)
_web_directory = Path(__file__).parent / "web"


@app.get("/", include_in_schema=False)
def frontend() -> FileResponse:
    return FileResponse(_web_directory / "index.html")


@app.get("/dashboard", include_in_schema=False)
@app.get("/segurados", include_in_schema=False)
@app.get("/segurados/{record_id}", include_in_schema=False)
@app.get("/documentos", include_in_schema=False)
def frontend_route(record_id: int | None = None) -> FileResponse:
    _ = record_id
    return FileResponse(_web_directory / "index.html")


@app.get("/health", include_in_schema=False)
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.middleware("http")
async def security_headers(
    request: Request,
    call_next: RequestResponseEndpoint,
) -> Response:
    if settings.force_https and request.url.scheme != "https" and request.url.path != "/health":
        response = Response(
            content="HTTPS obrigatório.",
            status_code=status.HTTP_400_BAD_REQUEST,
            media_type="text/plain",
        )
    else:
        response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Cache-Control"] = "no-store"
    if request.url.scheme == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


app.mount("/", StaticFiles(directory=_web_directory, html=True), name="frontend-assets")
