import asyncio
import os
import sys
from contextlib import asynccontextmanager

import httpx
import pytest

from infrastructure.db import cache
from repository.redis.feed import feed_key


@asynccontextmanager
async def process(module, *args):
    child = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        module,
        *args,
        env={**os.environ, "GIGACHAT_CREDENTIALS": ""},
    )
    try:
        yield child
    finally:
        if child.returncode is None:
            child.terminate()
            try:
                await asyncio.wait_for(child.wait(), timeout=5)
            except TimeoutError:
                child.kill()
                await child.wait()


@pytest.fixture
async def client():
    async with (
        process("uvicorn", "main:app") as server,
        process("workers") as worker,
        httpx.AsyncClient(base_url="http://127.0.0.1:8000/api/v1/") as http,
    ):
        async with asyncio.timeout(15):
            while True:
                assert server.returncode is None
                assert worker.returncode is None
                try:
                    response = await http.get(
                        "http://127.0.0.1:8000/openapi.json"
                    )
                    response.raise_for_status()
                    break
                except httpx.ConnectError:
                    await asyncio.sleep(0.1)
        yield http
        assert worker.returncode is None


async def test_live_feed_and_interactions(api, register, post_data):
    author_id, author = await register("dirizhabl")
    reader_id, reader = await register("fluger")
    owner = author["access_token"]
    token = reader["access_token"]
    await api("PUT", f"users/{author_id}/follow", 204, token)

    first = await api("POST", "posts", 201, owner, json=post_data)
    assert first["analysis"]["status"] == "skipped"
    page = await api("GET", "feed", token=token)
    assert page["items"] == [first]

    key = feed_key(reader_id, 1)

    async def cached_ids():
        return [int(value) for value in await cache.zrevrange(key, 0, -1)]

    assert await cached_ids() == [first["id"]]
    data = dict(post_data, title="Запасной парашют для капибары")
    second = await api("POST", "posts", 201, owner, json=data)
    expected = [second["id"], first["id"]]
    async with asyncio.timeout(10):
        while await cached_ids() != expected:
            await asyncio.sleep(0.1)

    page = await api("GET", "feed", token=token)
    assert [item["id"] for item in page["items"]] == expected
    path = f"posts/{second['id']}"
    await api("PUT", path + "/like", 204, token)
    await api(
        "POST",
        path + "/comments",
        201,
        token,
        json={"content": "А где приземлился шушпанчик?"},
    )
    card = await api("GET", path, token=token)
    assert card["likes_count"] == card["comments_count"] == 1
    await api("DELETE", path, 403, token)
    await api("DELETE", path, 204, owner)
    page = await api("GET", "feed", token=token)
    assert page["items"] == [first]
