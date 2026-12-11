from infrastructure.db import config
from repository.postgres import outbox
from repository.redis.feed import RedisTimeline


async def fanout() -> bool:
    size = config.feed_fanout_batch_size
    batch = await outbox.claim(size)
    if not batch:
        return False

    job, readers = batch
    success = await RedisTimeline().push(job.id, job.created_at, readers)
    await outbox.finish(job, readers, batch_size=size, success=success)
    return True
