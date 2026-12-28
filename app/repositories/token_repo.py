"""Consultas de refresh token com bloqueio contra rotação concorrente."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.refresh_token import RefreshToken


class TokenRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def revoke_active_for_user(self, user_id: int) -> None:
        tokens = self.session.scalars(
            select(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False))
            .with_for_update()
        )
        for token in tokens:
            token.revoked = True

    def active_by_hash(
        self, user_id: int, token_hash: str, now: datetime
    ) -> RefreshToken | None:
        return self.session.scalar(
            select(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked.is_(False),
                RefreshToken.expires_at > now,
            )
            .with_for_update()
        )

    def add(self, token: RefreshToken) -> None:
        self.session.add(token)
