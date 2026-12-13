from datetime import timedelta

from sqlalchemy import (
    Row,
    bindparam,
    case,
    delete,
    func,
    select,
    tuple_,
    update,
)
from sqlalchemy.ext.asyncio import AsyncSession

from domain.entity.analysis import AnalysisResult
from infrastructure.db import sessions

from .models import analysis_jobs as jobs
from .models import posts

MAX_ATTEMPTS = 3
LEASE = timedelta(seconds=45)


async def due_ids(limit: int) -> list[int]:
    query = (
        select(jobs.c.id)
        .where(jobs.c.available_at <= func.now())
        .order_by(jobs.c.available_at, jobs.c.id)
        .limit(limit)
    )
    async with sessions() as db:
        return list(await db.scalars(query))


async def claim(ids: tuple[int, ...]) -> list[Row]:
    # Резервируем группу на время запроса без долгой блокировки БД.
    query = (
        select(
            jobs.c.id,
            jobs.c.post_id,
            (jobs.c.attempts + 1).label("attempt"),
            posts.c.title,
            posts.c.content,
        )
        .join(posts)
        .where(jobs.c.id.in_(ids), jobs.c.available_at <= func.now())
        .order_by(jobs.c.available_at, jobs.c.id)
        .with_for_update(of=jobs, skip_locked=True)
    )
    async with sessions.begin() as db:
        rows = (await db.execute(query)).all()
        expired = [row.id for row in rows if row.attempt > MAX_ATTEMPTS]
        if expired:
            await db.execute(
                update(jobs)
                .where(jobs.c.id.in_(expired))
                .values(available_at=None)
            )

        claimed = [row for row in rows if row.attempt <= MAX_ATTEMPTS]
        if claimed:
            await db.execute(
                update(jobs)
                .where(jobs.c.id.in_([row.id for row in claimed]))
                .values(
                    attempts=jobs.c.attempts + 1,
                    available_at=func.now() + LEASE,
                )
            )
        return claimed


async def finish(
    claimed: list[Row], results: dict[int, AnalysisResult]
) -> None:
    succeeded = [job for job in claimed if job.id in results]
    failed = [job for job in claimed if job.id not in results]
    async with sessions.begin() as db:
        if succeeded:
            await save_results(db, succeeded, results)
        if failed:
            await db.execute(
                update(jobs)
                .where(still_reserved(failed))
                .values(
                    available_at=case(
                        (jobs.c.attempts == MAX_ATTEMPTS, None),
                        (
                            jobs.c.attempts == 1,
                            func.now() + timedelta(seconds=2),
                        ),
                        else_=func.now() + timedelta(seconds=4),
                    )
                )
            )


def still_reserved(claimed: list[Row]):
    attempts = [(job.id, job.attempt) for job in claimed]
    return tuple_(jobs.c.id, jobs.c.attempts).in_(attempts) & (
        jobs.c.available_at > func.now()
    )


async def save_results(
    db: AsyncSession, claimed: list[Row], results: dict[int, AnalysisResult]
) -> None:
    await db.execute(
        select(posts.c.id)
        .where(posts.c.id.in_([job.post_id for job in claimed]))
        .order_by(posts.c.id)
        .with_for_update()
    )
    # Игнорируем результат, если автор изменил текст
    # или срок резервирования задания истёк.
    completed = await db.execute(
        delete(jobs)
        .where(still_reserved(claimed))
        .returning(jobs.c.id, jobs.c.post_id)
    )
    ratings = [
        {
            "target_post_id": post_id,
            "sentiment": results[job_id].sentiment,
            "age_rating": results[job_id].age_rating,
        }
        for job_id, post_id in completed
    ]
    if ratings:
        await db.execute(
            update(posts).where(posts.c.id == bindparam("target_post_id")),
            ratings,
        )
