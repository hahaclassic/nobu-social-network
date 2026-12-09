from dataclasses import dataclass

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from domain.service.paging import PaginationWindow

from .common import paginate
from .models import comments, users


def comment_query():
    return select(comments, users.c.username).join(users)


@dataclass
class CommentRepository:
    db: AsyncSession

    async def thread(
        self, post_id: int, window: PaginationWindow
    ) -> list[dict]:
        stmt = comment_query().where(comments.c.post_id == post_id)
        result = await self.db.execute(
            paginate(window, stmt, comments, ascending=True)
        )
        return [dict(row) for row in result.mappings()]

    async def get(self, comment_id: int) -> dict | None:
        query = comment_query().where(comments.c.id == comment_id)
        result = await self.db.execute(query)
        row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def add(self, post_id: int, user_id: int, content: str) -> int:
        return await self.db.scalar(
            insert(comments)
            .values(post_id=post_id, author_id=user_id, content=content)
            .returning(comments.c.id)
        )

    async def change(self, comment_id: int, content: str) -> None:
        await self.db.execute(
            update(comments)
            .where(comments.c.id == comment_id)
            .values(content=content, updated_at=func.now())
        )

    async def remove(self, comment_id: int) -> None:
        await self.db.execute(
            delete(comments).where(comments.c.id == comment_id)
        )
