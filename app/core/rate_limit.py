"""Rate limit Redis com contador atômico por janela fixa."""

import hashlib
import time

from fastapi import HTTPException, Request, status
from redis import Redis
from redis.exceptions import RedisError

from app.core.config import get_settings
from app.core.crypto import keyed_digest


_settings = get_settings()
_INCREMENT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


def enforce_rate_limit(
    request: Request,
    redis_client: Redis,
    route: str,
    *identities: str,
) -> None:
    """Aplica limite por IP e identidade; indisponibilidade fecha a operação."""

    now = int(time.time())
    window_start = now - now % _settings.rate_limit_window_seconds
    client_ip = request.client.host if request.client else "unknown"
    subjects = [f"ip:{keyed_digest(client_ip)}"]
    subjects.extend(f"identity:{keyed_digest(item)}" for item in identities)
    subjects.extend(
        f"pair:{keyed_digest(client_ip)}:{keyed_digest(item)}" for item in identities
    )

    try:
        counts = [
            int(
                redis_client.eval(
                    _INCREMENT_SCRIPT,
                    1,
                    "rate:"
                    + hashlib.sha256(
                        f"{route}:{subject}:{window_start}".encode("utf-8")
                    ).hexdigest(),
                    _settings.rate_limit_window_seconds + 1,
                )
            )
            for subject in subjects
        ]
    except RedisError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Serviço de proteção contra tentativas indisponível.",
        ) from exc

    if any(count > _settings.rate_limit_attempts for count in counts):
        retry_after = max(
            window_start + _settings.rate_limit_window_seconds - now, 1
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Limite de tentativas excedido.",
            headers={"Retry-After": str(retry_after)},
        )
