import pytest


async def test_comments_and_permissions(api, register, post_data):
    _, author = await register("glukofon")
    _, reader = await register("bublik")
    author_token = author["access_token"]
    reader_token = reader["access_token"]

    post = await api("POST", "posts", 201, author_token, json=post_data)
    path = f"posts/{post['id']}"

    comment = await api(
        "POST",
        path + "/comments",
        201,
        reader_token,
        json={"content": "А компас у капибары был?"},
    )
    comment_path = f"comments/{comment['id']}"
    thread = await api("GET", path + "/comments", token=author_token)
    assert thread["items"] == [comment]

    await api(
        "PATCH",
        comment_path,
        403,
        author_token,
        json={"content": "Или только астролябия?"},
    )
    edited = await api(
        "PATCH",
        comment_path,
        token=reader_token,
        json={"content": "Или только астролябия?"},
    )
    assert edited["content"] == "Или только астролябия?"
    card = await api("GET", path, token=reader_token)
    assert card["comments_count"] == 1

    await api("DELETE", comment_path, 204, reader_token)
    card = await api("GET", path, token=reader_token)
    assert card["comments_count"] == 0


@pytest.mark.parametrize(("length", "status"), [(500, 201), (501, 422)])
async def test_comment_length(api, register, post_data, length, status):
    _, author = await register("shkatulka")
    token = author["access_token"]
    post = await api("POST", "posts", 201, token, json=post_data)
    await api(
        "POST",
        f"posts/{post['id']}/comments",
        status,
        token,
        json={"content": "ё" * length},
    )
