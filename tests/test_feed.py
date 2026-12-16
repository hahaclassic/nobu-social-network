from datetime import UTC, date, datetime
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy import select

from domain.entity.viewer import Viewer
from infrastructure.db import cache, config, sessions
from repository.postgres.models import outbox
from repository.postgres.publications import PublicationRepository
from repository.redis.feed import RedisTimeline, feed_key
from workers.feed import fanout


async def test_push_feed_and_unfollow(api, register, post_data):
    author_id, author = await register("glukofon")
    second_author_id, second_author = await register("bublik")
    reader_id, reader = await register("paporotnik")
    reader_token = reader["access_token"]

    empty_feed = await api("GET", "feed", token=reader_token)
    assert not empty_feed["items"]
    await api("PUT", f"users/{reader_id}/follow", 409, reader_token)

    for target_id in (author_id, author_id, second_author_id):
        await api("PUT", f"users/{target_id}/follow", 204, reader_token)

    async def publish(tokens):
        post = await api(
            "POST", "posts", 201, tokens["access_token"], json=post_data
        )
        return post["id"]

    first = await publish(author)
    await fanout()
    await api("GET", "feed", token=reader_token)

    second = await publish(second_author)
    assert await fanout()
    third = await publish(author)
    assert await cache.zcard(feed_key(reader_id, 2)) == 2
    assert await fanout()

    async with sessions() as db:
        assert not await db.scalar(select(outbox.c.post_id))
    assert await cache.zcard(feed_key(reader_id, 2)) == 3

    page = await api("GET", "feed?limit=2", token=reader_token)
    assert [item["id"] for item in page["items"]] == [third, second]
    cursor = page["next_cursor"]

    await publish(author)
    next_page = await api(
        "GET", "feed", token=reader_token, params={"cursor": cursor}
    )
    assert [item["id"] for item in next_page["items"]] == [first]
    await api("GET", "feed?type=global&cursor=" + cursor, 422, reader_token)

    global_feed = await api("GET", "feed?type=global", token=reader_token)
    assert len(global_feed["items"]) == 4

    await api("DELETE", f"users/{author_id}/follow", 204, reader_token)
    remaining = await api("GET", "feed", token=reader_token)
    assert [item["id"] for item in remaining["items"]] == [second]


async def test_delivery_during_first_feed_read(
    api, register, post_data, monkeypatch
):
    monkeypatch.setattr(config, "feed_cache_size", 2)
    author_id, author = await register("samovar")
    reader_id, reader = await register("fluger")
    token = reader["access_token"]
    await api("PUT", f"users/{author_id}/follow", 204, token)

    async def publish():
        post = await api(
            "POST", "posts", 201, author["access_token"], json=post_data
        )
        assert await fanout()
        return post["id"]

    await publish()
    second = await publish()
    recent = PublicationRepository.recent
    delivered = []

    async def publish_after_snapshot(self, user_id, size):
        rows = await recent(self, user_id, size)
        delivered.append(await publish())
        return rows

    monkeypatch.setattr(
        PublicationRepository, "recent", publish_after_snapshot
    )
    first = await api("GET", "feed?limit=1", token=token)
    again = await api("GET", "feed?limit=1", token=token)
    assert first["items"] == again["items"]
    assert delivered == [first["items"][0]["id"]]
    key = feed_key(reader_id, 1)
    members = await cache.zrevrange(key, 0, -1)
    assert list(map(int, members)) == [delivered[0], second]
    assert 0 < await cache.ttl(key) <= config.feed_cache_ttl


async def test_evicted_feed_rejects_late_fill(monkeypatch):
    monkeypatch.setattr(config, "feed_cache_size", 2)
    reader = Viewer(1, "fluger", date(2000, 1, 1), 0, uuid4())
    timeline = RedisTimeline()
    key = feed_key(reader.id, reader.following_version)
    old = await timeline.begin_fill(reader)
    assert old is not None
    assert await timeline.begin_fill(reader) is None
    await cache.delete(key)
    current = await timeline.begin_fill(reader)
    assert current is not None

    now = datetime.now(UTC)
    for post_id in (1, 2, 3):
        assert await timeline.push(post_id, now, [(reader.id, 0)])
    await timeline.fill(reader, old, [(4, now)])
    assert await timeline.read(reader) is None
    await timeline.fill(reader, current, [])
    assert await timeline.read(reader) == [3, 2]


async def test_cache_failure_and_replay(api, register, post_data, monkeypatch):
    user_id, writer = await register("baklazhan")
    reader_id, reader = await register("arbuz")
    author_token, reader_token = writer["access_token"], reader["access_token"]
    await api("PUT", f"users/{user_id}/follow", 204, reader_token)
    await api("POST", "posts", 201, author_token, json=post_data)
    await fanout()
    await api("GET", "feed", 200, reader_token)
    item = await api("POST", "posts", 201, author_token, json=post_data)

    with monkeypatch.context() as patch:
        patch.setattr(
            cache, "zrevrange", AsyncMock(side_effect=RedisConnectionError())
        )
        page = await api("GET", "feed", token=reader_token)
        assert page["items"][0]["id"] == item["id"]

    await fanout()
    async with sessions.begin() as db:
        await db.execute(outbox.insert().values(post_id=item["id"]))
    await fanout()
    assert await cache.zcard(feed_key(reader_id, 1)) == 2
    await api("DELETE", f"posts/{item['id']}", 204, author_token)
    page = await api("GET", "feed", token=reader_token)
    assert len(page["items"]) == 1
    assert await cache.zcard(feed_key(reader_id, 1)) == 2


@pytest.mark.parametrize(
    ("limit", "status"),
    [
        (0, 422),
        (1, 200),
        (100, 200),
        (101, 422),
    ],
)
async def test_feed_page_size(api, register, limit, status):
    _, reader = await register("paporotnik")
    await api("GET", f"feed?limit={limit}", status, reader["access_token"])
