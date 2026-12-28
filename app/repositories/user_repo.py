"""Consultas e persistência de usuários."""

import secrets

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def by_id(self, user_id: int, *, for_update: bool = False) -> User | None:
        if for_update:
            return self.session.scalar(
                select(User).where(User.id == user_id).with_for_update()
            )
        return self.session.get(User, user_id)

    def by_email_index(
        self, index: str, *, for_update: bool = False
    ) -> User | None:
        statement = select(User).where(User.email_blind_index == index)
        if for_update:
            statement = statement.with_for_update()
        return self.session.scalar(statement)

    def allocate_short_id(self) -> int | None:
        """Seleciona um espaço disponível; a PK resolve corridas concorrentes."""

        used = set(self.session.scalars(select(User.id)).all())
        first = secrets.randbelow(999) + 1
        for offset in range(999):
            candidate = (first + offset - 1) % 999 + 1
            if candidate not in used:
                return candidate
        return None

    def add(self, user: User) -> None:
        self.session.add(user)

    def page(self, limit: int, offset: int) -> tuple[list[User], int]:
        total = self.session.scalar(select(func.count()).select_from(User)) or 0
        users = list(
            self.session.scalars(
                select(User).order_by(User.id.asc()).limit(limit).offset(offset)
            ).all()
        )
        return users, total
