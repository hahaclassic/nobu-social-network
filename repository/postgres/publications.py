from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import case, delete, exists, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from domain.entity.post import Filters
from domain.entity.viewer import Viewer
from domain.service.paging import PaginationWindow

from .common import paginate, toggle
from .models import (
    analysis_jobs,
    categories,
    comments,
    follows,
    likes,
    outbox,
    posts,
    users,
)


def post_query(user_id: int):
    def count(table):
        return (
            select(func.count())
            .select_from(table)
            .where(table.c.post_id == posts.c.id)
            .scalar_subquery()
        )

    return (
        select(
            posts,
            case(
                (posts.c.age_rating.is_not(None), "ready"),
                (analysis_jobs.c.id.is_(None), "skipped"),
                (analysis_jobs.c.available_at.is_(None), "failed"),
                else_="pending",
            ).label("analysis_status"),
            users.c.username,
            categories.c.name,
            count(likes).label("likes_count"),
            count(comments).label("comments_count"),
            exists()
            .where(likes.c.post_id == posts.c.id, likes.c.user_id == user_id)
            .label("liked_by_me"),
        )
        .join_from(posts, users)
        .join_from(posts, categories)
        .outerjoin_from(posts, analysis_jobs)
    )


def visible(max_rating: int):
    return posts.c.age_rating.is_(None) | (posts.c.age_rating <= max_rating)


@dataclass
class PublicationRepository:
    db: AsyncSession
    analysis_enabled: bool

    async def categories(self) -> list[dict]:
        result = await self.db.execute(
            select(categories).order_by(categories.c.id)
        )
        return [dict(row) for row in result.mappings()]

    async def category_exists(self, category_id: int) -> bool:
        query = select(exists().where(categories.c.id == category_id))
        return bool(await self.db.scalar(query))

    async def create(self, user_id: int, values: dict) -> int:
        post_id = await self.db.scalar(
            insert(posts)
            .values(**values, author_id=user_id)
            .returning(posts.c.id)
        )
        # Создаём пост и фоновые задания в одной транзакции.
        await self.db.execute(insert(outbox).values(post_id=post_id))
        if self.analysis_enabled:
            await self.db.execute(
                insert(analysis_jobs).values(post_id=post_id)
            )
        return post_id

    async def edit(self, post_id: int, values: dict, reanalyze: bool) -> None:
        if reanalyze:
            values = dict(values, age_rating=None, sentiment=None)

        await self.db.execute(
            update(posts)
            .where(posts.c.id == post_id)
            .values(**values, updated_at=func.now())
        )
        if reanalyze:
            await self.db.execute(
                delete(analysis_jobs).where(analysis_jobs.c.post_id == post_id)
            )
            if self.analysis_enabled:
                await self.db.execute(
                    insert(analysis_jobs).values(post_id=post_id)
                )

    async def remove(self, post_id: int) -> None:
        await self.db.execute(delete(posts).where(posts.c.id == post_id))

    async def set_like(
        self, post_id: int, user_id: int, enabled: bool
    ) -> None:
        await toggle(
            self.db, likes, {"post_id": post_id, "user_id": user_id}, enabled
        )

    async def get_post(
        self,
        user_id: int,
        post_id: int,
        max_rating: int | None,
        lock: str | None,
    ) -> dict | None:
        stmt = post_query(user_id).where(posts.c.id == post_id)
        if max_rating is not None:
            stmt = stmt.where(
                (posts.c.author_id == user_id) | visible(max_rating)
            )

        if lock:
            stmt = stmt.with_for_update(of=posts, read=lock == "read")
        result = await self.db.execute(stmt)
        row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def recent(
        self, user_id: int, size: int
    ) -> list[tuple[int, datetime]]:
        query = (
            select(posts.c.id, posts.c.created_at)
            .where(posts.c.author_id.in_(subscriptions(user_id)))
            .order_by(posts.c.created_at.desc(), posts.c.id.desc())
            .limit(size)
        )
        result = await self.db.execute(query)
        return [(post_id, created_at) for post_id, created_at in result]

    async def list_posts(
        self,
        viewer: Viewer,
        window: PaginationWindow,
        max_rating: int | None,
        *,
        filters: Filters,
        following: bool = False,
        candidates: list[int] | None = None,
    ) -> list[dict]:
        stmt = post_query(viewer.id)
        if max_rating is not None:
            stmt = stmt.where(visible(max_rating))
        if filters.author_id:
            stmt = stmt.where(posts.c.author_id == filters.author_id)
        if filters.category_id:
            stmt = stmt.where(posts.c.category_id.in_(filters.category_id))
        if filters.created_from:
            stmt = stmt.where(posts.c.created_at >= filters.created_from)
        if filters.created_before:
            stmt = stmt.where(posts.c.created_at < filters.created_before)

        if following:
            stmt = stmt.where(posts.c.author_id.in_(subscriptions(viewer.id)))
        if candidates is not None:
            version = (
                select(users.c.following_version)
                .where(users.c.id == viewer.id)
                .correlate(None)
                .scalar_subquery()
            )
            stmt = stmt.where(
                posts.c.id.in_(candidates), version == viewer.following_version
            )

        result = await self.db.execute(paginate(window, stmt, posts))
        return [dict(row) for row in result.mappings()]


def subscriptions(user_id: int):
    return select(follows.c.followee_id).where(
        follows.c.follower_id == user_id
    )
