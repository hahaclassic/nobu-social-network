from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from domain.entity.viewer import Viewer

from .models import user_sessions, users


@dataclass
class AccountRepository:
    db: AsyncSession

    async def current(self, user_id: int, session_id: UUID) -> Viewer | None:
        query = (
            select(
                users.c.id,
                users.c.username,
                users.c.birth_date,
                users.c.following_version,
                user_sessions.c.id.label("session_id"),
            )
            .join(user_sessions)
            .where(
                users.c.id == user_id,
                user_sessions.c.id == session_id,
                user_sessions.c.revoked_at.is_(None),
                user_sessions.c.expires_at > func.now(),
            )
        )
        result = await self.db.execute(query)
        row = result.mappings().one_or_none()
        return Viewer(**row) if row else None

    async def register(self, values: dict) -> int | None:
        return await self.db.scalar(
            insert(users)
            .values(**values)
            .on_conflict_do_nothing()
            .returning(users.c.id)
        )

    async def credentials(self, username: str) -> tuple[int, str] | None:
        stmt = (
            select(users.c.id, users.c.password_hash)
            .where(users.c.username == username)
            .with_for_update()
        )
        result = await self.db.execute(stmt)
        row = result.one_or_none()
        return tuple(row) if row else None

    async def start(
        self,
        user_id: int,
        session_id: UUID,
        digest: bytes,
        expires_at: datetime,
    ) -> None:
        await self.db.execute(
            insert(user_sessions).values(
                id=session_id,
                user_id=user_id,
                refresh_hash=digest,
                expires_at=expires_at,
            )
        )

    async def rotate(self, old: bytes, new: bytes) -> tuple[int, UUID] | None:
        # Только первый запрос с прежним хешем заменит refresh-токен.
        session = user_sessions.c
        stmt = (
            update(user_sessions)
            .where(
                session.refresh_hash == old,
                session.revoked_at.is_(None),
                session.expires_at > func.now(),
            )
            .values(refresh_hash=new)
            .returning(session.user_id, session.id)
        )
        result = await self.db.execute(stmt)
        row = result.one_or_none()
        return tuple(row) if row else None

    async def revoke(self, session_id: UUID) -> None:
        await self.db.execute(
            update(user_sessions)
            .where(user_sessions.c.id == session_id)
            .values(revoked_at=func.now())
        )

    async def change_password(self, user_id: int, hashed: str) -> None:
        await self.db.execute(
            update(users)
            .where(users.c.id == user_id)
            .values(password_hash=hashed)
        )
        await self.db.execute(
            update(user_sessions)
            .where(
                user_sessions.c.user_id == user_id,
                user_sessions.c.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )
