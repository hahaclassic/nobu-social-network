from datetime import timedelta

from sqlalchemy import Row, delete, func, select, update

from infrastructure.db import sessions

from .models import follows, outbox, posts, users

DELIVERY_LEASE = timedelta(seconds=30)
RETRY_DELAYS_SECONDS = (1, 2, 4, 8, 16, 32, 60)


async def claim(batch_size: int) -> tuple[Row, list[tuple[int, int]]] | None:
    next_job = (
        select(
            outbox,
            posts.c.id,
            posts.c.author_id,
            posts.c.created_at,
            (func.now() + DELIVERY_LEASE).label("lease_until"),
        )
        .join(posts)
        .where(outbox.c.available_at <= func.now())
        .order_by(outbox.c.available_at, outbox.c.post_id)
        .limit(1)
        # Пропускаем задания, которые уже резервирует другой воркер.
        .with_for_update(of=outbox, skip_locked=True)
    )

    async with sessions.begin() as db:
        result = await db.execute(next_job)
        job = result.first()
        if job is None:
            return None

        await db.execute(
            update(outbox)
            .where(outbox.c.post_id == job.id)
            .values(available_at=job.lease_until)
        )

        subscribers = (
            select(users.c.id, users.c.following_version)
            .join(follows, follows.c.follower_id == users.c.id)
            .where(
                follows.c.followee_id == job.author_id,
                follows.c.follower_id > job.last_follower_id,
            )
            .order_by(follows.c.follower_id)
            .limit(batch_size)
        )
        readers = await db.execute(subscribers)
        return job, [
            (reader.id, reader.following_version) for reader in readers
        ]


async def finish(
    job: Row, readers: list[tuple[int, int]], batch_size: int, success: bool
) -> None:
    if not success:
        retry_index = min(job.attempts, len(RETRY_DELAYS_SECONDS) - 1)
        delay = RETRY_DELAYS_SECONDS[retry_index]
        change = update(outbox).values(
            attempts=outbox.c.attempts + 1,
            available_at=func.now() + timedelta(seconds=delay),
        )
    elif len(readers) < batch_size:
        change = delete(outbox)
    else:
        last_follower_id, _ = readers[-1]
        change = update(outbox).values(
            last_follower_id=last_follower_id,
            available_at=func.now(),
            attempts=0,
        )

    change = change.where(
        outbox.c.post_id == job.id,
        outbox.c.available_at == job.lease_until,
        outbox.c.last_follower_id == job.last_follower_id,
    )
    async with sessions.begin() as db:
        await db.execute(change)
