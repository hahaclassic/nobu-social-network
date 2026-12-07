from dataclasses import dataclass

from sqlalchemy import exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .common import toggle
from .models import follows, users


@dataclass
class ProfileRepository:
    db: AsyncSession

    async def profile(self, user_id: int, viewer_id: int) -> dict | None:
        def count(condition):
            return (
                select(func.count())
                .select_from(follows)
                .where(condition)
                .scalar_subquery()
            )

        is_following = exists().where(
            follows.c.follower_id == viewer_id,
            follows.c.followee_id == user_id,
        )
        query = select(
            users.c.id,
            users.c.username,
            users.c.first_name,
            users.c.last_name,
            count(follows.c.followee_id == user_id).label("followers_count"),
            count(follows.c.follower_id == user_id).label("following_count"),
            is_following.label("is_following"),
        ).where(users.c.id == user_id)

        if viewer_id == user_id:
            query = query.add_columns(users.c.birth_date)

        result = await self.db.execute(query)
        row = result.mappings().one_or_none()
        return dict(row) if row else None

    async def exists(self, user_id: int) -> bool:
        return bool(
            await self.db.scalar(
                select(users.c.id).where(users.c.id == user_id)
            )
        )

    async def subscription(
        self, user_id: int, target_user_id: int, enabled: bool
    ) -> None:
        changed = await toggle(
            self.db,
            follows,
            {"follower_id": user_id, "followee_id": target_user_id},
            enabled,
        )
        if changed:
            # После смены подписок читаем ленту по новому ключу.
            await self.db.execute(
                update(users)
                .where(users.c.id == user_id)
                .values(following_version=users.c.following_version + 1)
            )
