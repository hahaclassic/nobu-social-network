from collections.abc import Sequence
from datetime import datetime
from uuid import uuid4

from redis.exceptions import RedisError

from domain.entity.viewer import Viewer
from infrastructure.db import cache, config

# Пока метка стоит первой, читатели берут ленту из PostgreSQL.
BEGIN_FILL = """
if redis.call('EXISTS', KEYS[1]) == 1 then
    return 0
end
redis.call('ZADD', KEYS[1], '+inf', ARGV[1])
redis.call('EXPIRE', KEYS[1], ARGV[2])
return 1
"""

# Обновляем только существующие кеши. Метка не входит в лимит.
PUSH = """
if redis.call('EXISTS', KEYS[1]) == 1 then
    local marker = redis.call('ZCOUNT', KEYS[1], '+inf', '+inf')
    redis.call('ZADD', KEYS[1], ARGV[1], ARGV[2])
    redis.call('ZREMRANGEBYRANK', KEYS[1], 0, -tonumber(ARGV[3]) - marker - 1)
end
"""

# Только владелец метки объединяет выборку с доставленными постами.
FILL = """
if redis.call('ZREM', KEYS[1], ARGV[1]) == 0 then
    return
end
if #ARGV > 3 then
    redis.call('ZADD', KEYS[1], unpack(ARGV, 4))
end
redis.call('ZREMRANGEBYRANK', KEYS[1], 0, -tonumber(ARGV[2]) - 1)
redis.call('EXPIRE', KEYS[1], ARGV[3])
"""


def feed_key(user_id: int, following_version: int) -> str:
    return f"feed:v2:{user_id}:{following_version}"


def feed_member(post_id: int, created_at: datetime) -> tuple[str, int]:
    return f"{post_id:019d}", int(created_at.timestamp() * 1_000_000)


class RedisTimeline:
    async def read(self, viewer: Viewer) -> list[int] | None:
        try:
            values = await cache.zrevrange(
                feed_key(viewer.id, viewer.following_version),
                0,
                config.feed_cache_size - 1,
            )
            if values and values[0].startswith("loading:"):
                return None
            return [int(member_id) for member_id in values]
        except RedisError, OSError, ValueError:
            return None

    async def begin_fill(self, viewer: Viewer) -> str | None:
        token = f"loading:{uuid4().hex}"
        try:
            started = await cache.eval(
                BEGIN_FILL,
                1,
                feed_key(viewer.id, viewer.following_version),
                token,
                config.feed_cache_ttl,
            )
            return token if started else None
        except RedisError, OSError:
            return None

    async def fill(
        self, viewer: Viewer, token: str, rows: list[tuple[int, datetime]]
    ) -> None:
        entries = []
        for post_id, created_at in rows:
            member_id, score = feed_member(post_id, created_at)
            entries.extend([score, member_id])

        try:
            await cache.eval(
                FILL,
                1,
                feed_key(viewer.id, viewer.following_version),
                token,
                config.feed_cache_size,
                config.feed_cache_ttl,
                *entries,
            )
        except RedisError, OSError:
            return

    async def push(
        self,
        post_id: int,
        created_at: datetime,
        readers: Sequence[tuple[int, int]],
    ) -> bool:
        member_id, score = feed_member(post_id, created_at)
        try:
            async with cache.pipeline(transaction=False) as pipeline:
                for user_id, following_version in readers:
                    key = feed_key(user_id, following_version)
                    pipeline.eval(
                        PUSH, 1, key, score, member_id, config.feed_cache_size
                    )
                await pipeline.execute()
            return True
        except RedisError, OSError:
            return False
