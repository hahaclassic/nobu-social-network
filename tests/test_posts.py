import pytest
from sqlalchemy import select

from infrastructure.db import config, sessions
from repository.postgres.models import analysis_jobs, outbox, posts
from repository.postgres.publications import PublicationRepository


async def test_post_validation(api, register, post_data):
    _, author = await register("glukofon")
    token = author["access_token"]

    categories = await api("GET", "categories", token=token)
    assert len(categories) == 4

    for data in [
        dict(post_data, author_id=3),
        dict(post_data, title=" "),
        dict(post_data, category_id=99),
    ]:
        await api("POST", "posts", 422, token, json=data)


async def test_post_lifecycle_and_likes(api, register, post_data):
    author_id, author = await register("glukofon")
    _, reader = await register("bublik")
    owner, token = author["access_token"], reader["access_token"]
    post = await api("POST", "posts", 201, owner, json=post_data)
    path = f"posts/{post['id']}"
    mine = await api("GET", "users/me/posts", token=owner)
    public = await api("GET", f"users/{author_id}/posts", token=token)
    assert mine["items"] == public["items"] == [post]

    change = {"title": "Побег на цеппелине"}
    await api("PATCH", path, 403, token, json=change)
    await api("DELETE", path, 403, token)
    edited = await api("PATCH", path, token=owner, json=change)
    assert edited["title"] == change["title"]

    for _ in range(2):
        await api("PUT", path + "/like", 204, token)
    liked = await api("GET", path, token=token)
    assert liked["liked_by_me"] and liked["likes_count"] == 1
    await api("DELETE", path + "/like", 204, token)
    assert (await api("GET", path, token=token))["likes_count"] == 0

    await api("DELETE", path, 204, owner)
    await api("GET", path, 404, owner)


async def test_post_filters(api, register, post_data):
    author_id, author = await register("glukofon")
    _, reader = await register("bublik")
    token = reader["access_token"]

    await api("GET", "feed?type=bad", 422, token)
    await api("GET", "posts?feed=following", 422, token)

    for category_id in (1, 2, 3):
        data = dict(post_data, category_id=category_id)
        await api("POST", "posts", 201, author["access_token"], json=data)
    await api("POST", "posts", 201, token, json=post_data)

    filters = {
        "author_id": author_id,
        "category_id": [1, 2],
        "created_from": "2020-01-01T00:00:00Z",
    }
    page = await api("GET", "posts", token=token, params=filters)
    assert [item["category"]["id"] for item in page["items"]] == [2, 1]
    assert all(item["author"]["id"] == author_id for item in page["items"])


async def test_post_and_delivery_roll_back_together(
    api, register, post_data, monkeypatch
):
    monkeypatch.setattr(config, "gigachat_credentials", "test")
    _, author = await register("glukofon")

    async def fail_after_insert(self, user_id, post_id, max_rating, lock):
        assert await self.db.scalar(select(outbox.c.post_id)) == post_id
        assert await self.db.scalar(select(analysis_jobs.c.post_id)) == post_id
        raise RuntimeError("Failed to load the new post")

    monkeypatch.setattr(PublicationRepository, "get_post", fail_after_insert)
    with pytest.raises(RuntimeError, match="Failed to load the new post"):
        await api("POST", "posts", 201, author["access_token"], json=post_data)

    async with sessions() as db:
        assert await db.scalar(select(posts.c.id)) is None
        assert await db.scalar(select(outbox.c.post_id)) is None
        assert await db.scalar(select(analysis_jobs.c.id)) is None


@pytest.mark.parametrize(
    ("field", "length", "status"),
    [
        ("title", 120, 201),
        ("title", 121, 422),
        ("content", 1000, 201),
        ("content", 1001, 422),
    ],
)
async def test_post_length(api, register, post_data, field, length, status):
    _, author = await register("glukofon")
    post_data[field] = "я" * length
    await api("POST", "posts", status, author["access_token"], json=post_data)


@pytest.mark.parametrize("day", [1, 2])
async def test_invalid_date_range(api, register, day):
    _, reader = await register("bublik")
    await api(
        "GET",
        "posts",
        422,
        reader["access_token"],
        params={
            "created_from": f"2020-01-0{day}T00:00:00Z",
            "created_before": "2020-01-01T00:00:00Z",
        },
    )
