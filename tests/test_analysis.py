import asyncio
import json
from contextlib import suppress
from unittest.mock import AsyncMock, Mock

import pytest
from gigachat.models import Chat
from sqlalchemy import func, select, update

from infrastructure.analysis import GigaChatAnalyzer
from infrastructure.db import cache, config, sessions
from repository.postgres.models import analysis_jobs, posts
from repository.redis.feed import feed_key
from workers import __main__ as worker
from workers import analysis


@pytest.fixture
async def author(register, monkeypatch):
    monkeypatch.setattr(config, "gigachat_credentials", "test")
    _, tokens = await register("shushpanchik")
    return tokens["access_token"]


async def run_batch(handler):
    client = Mock(achat=AsyncMock(side_effect=handler))
    return await analysis.analyze_batch(GigaChatAnalyzer(client))


def reply(results):
    content = json.dumps({"results": results})
    choice = Mock(message=Mock(content=content))
    return Mock(choices=[choice])


async def test_skipped_until_text_changes(api, author, post_data, monkeypatch):
    monkeypatch.setattr(config, "gigachat_credentials", "")
    post = await api("POST", "posts", 201, author, json=post_data)
    assert post["analysis"] == {
        "status": "skipped",
        "sentiment": None,
        "age_rating": None,
    }
    assert post["notice"] == "unrated"
    monkeypatch.setattr(config, "gigachat_credentials", "test")
    path = f"posts/{post['id']}"
    updated = await api("PATCH", path, token=author, json={"category_id": 2})
    assert updated["analysis"] == post["analysis"]
    assert not await run_batch(lambda _: pytest.fail("Skipped post was sent"))
    edited = await api(
        "PATCH", path, token=author, json={"title": "Парад самоваров"}
    )
    assert edited["analysis"]["status"] == "pending"


async def test_batch_sizes_and_result_order(
    api, author, post_data, monkeypatch
):
    monkeypatch.setattr(config, "analysis_batch_size", 25)
    for i in range(26):
        await api(
            "POST",
            "posts",
            201,
            author,
            json=dict(post_data, title=f"Гравицапа {i}"),
        )

    sizes = []

    def classify(request):
        body = Chat.model_validate(request).model_dump(by_alias=True)
        response_format = body["response_format"]
        assert response_format["type"] == "json_schema"
        assert response_format["schema"]["required"] == ["results"]
        batch = json.loads(body["messages"][1]["content"])
        assert all(set(item) == {"id", "title", "content"} for item in batch)
        assert [item["id"] for item in batch] == list(range(1, len(batch) + 1))
        sizes.append(len(batch))
        return reply(
            [
                {
                    "id": item["id"],
                    "age_rating": 6 if item["id"] == 1 else 0,
                    "sentiment": "positive",
                }
                for item in reversed(batch)
            ]
        )

    assert await run_batch(classify)
    assert sizes == [10, 10, 5]
    async with sessions() as db:
        ratings = await db.scalars(
            select(posts.c.age_rating).order_by(posts.c.id)
        )
        assert list(ratings) == ([6] + [0] * 9) * 2 + [6, 0, 0, 0, 0, None]


async def test_partial_response_and_age_policy(
    api, author, register, post_data, monkeypatch
):
    _, reader = await register("baklazhan")
    token = reader["access_token"]
    for _ in range(3):
        await api("POST", "posts", 201, author, json=post_data)
    page = await api("GET", "feed?type=global", token=token)
    assert all(post["notice"] == "unrated" for post in page["items"])
    first = page["items"][-1]
    path = f"posts/{first['id']}"
    duplicate = {"id": 2, "age_rating": 0, "sentiment": "neutral"}
    await run_batch(
        lambda _: reply(
            [
                {"id": 1, "age_rating": 16, "sentiment": "negative"},
                duplicate,
                duplicate,
                {"id": 3, "age_rating": 7, "sentiment": "neutral"},
            ]
        )
    )
    await api("GET", path, 404, token)
    await api("PUT", path + "/like", 404, token)
    visible = await api("GET", "feed?type=global", token=token)
    assert [item["analysis"]["status"] for item in visible["items"]] == [
        "pending",
        "pending",
    ]
    monkeypatch.setattr(config, "age_policy", "warn")
    restricted = await api("GET", path, token=token)
    assert restricted["notice"] == "age_limit"
    assert restricted["analysis"] == {
        "status": "ready",
        "age_rating": 16,
        "sentiment": "negative",
    }


async def test_failed_analysis_keeps_post_visible(
    api, author, post_data, register
):
    _, reader = await register("yantar")
    post = await api("POST", "posts", 201, author, json=post_data)
    for _ in range(3):
        async with sessions.begin() as db:
            await db.execute(
                update(analysis_jobs).values(available_at=func.now())
            )
        assert await run_batch(TimeoutError)

    assert not await run_batch(lambda _: pytest.fail("Retries exhausted"))
    card = await api(
        "GET", f"posts/{post['id']}", token=reader["access_token"]
    )
    assert card["analysis"] == {
        "status": "failed",
        "age_rating": None,
        "sentiment": None,
    }
    assert card["notice"] == "unrated"


async def test_edits_and_deletes_invalidate_inflight_results(
    api, author, post_data
):
    first = await api("POST", "posts", 201, author, json=post_data)
    second = await api("POST", "posts", 201, author, json=post_data)
    path = f"posts/{first['id']}"

    async def edit_during_request(request):
        await api(
            "PATCH", path, token=author, json={"title": "Капибара вернулась"}
        )
        await api("DELETE", f"posts/{second['id']}", 204, author)
        return reply(
            [
                {"id": i, "sentiment": "neutral", "age_rating": 12}
                for i in (1, 2)
            ]
        )

    await run_batch(edit_during_request)
    card = await api("GET", path, token=author)
    assert card["title"] == "Капибара вернулась"
    assert card["analysis"]["status"] == "pending"
    await api("GET", f"posts/{second['id']}", 404, author)
    async with sessions() as db:
        assert list(await db.scalars(select(analysis_jobs.c.post_id))) == [
            first["id"]
        ]


async def test_feed_survives_analyzer_init_failure(
    api, register, post_data, monkeypatch
):
    author_id, author = await register("samovar")
    reader_id, reader = await register("blinchik")
    owner, token = author["access_token"], reader["access_token"]
    await api("PUT", f"users/{author_id}/follow", 204, token)
    await api("POST", "posts", 201, owner, json=post_data)
    await api("GET", "feed", token=token)

    failed = asyncio.Event()

    def unavailable(**kwargs):
        failed.set()
        raise RuntimeError("SDK unavailable")

    monkeypatch.setattr(config, "gigachat_credentials", "test")
    monkeypatch.setattr(worker, "GigaChat", unavailable)
    task = asyncio.create_task(worker.main())
    try:
        async with asyncio.timeout(5):
            await failed.wait()
            post = await api("POST", "posts", 201, owner, json=post_data)
            assert post["analysis"]["status"] == "pending"
            while await cache.zcard(feed_key(reader_id, 1)) != 2:
                await asyncio.sleep(0.05)
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
