import re
from pathlib import Path

import httpx
import pytest
import yaml
from jsonschema import Draft202012Validator
from sqlalchemy import text

from infrastructure.db import cache, config, engine
from main import app

OPENAPI = yaml.safe_load(Path("api/openapi.yaml").read_text())


def validate_response(method, path, status, data):
    route = next(
        pattern
        for pattern in OPENAPI["paths"]
        if re.fullmatch(
            re.sub(r"{[^}]+}", "[0-9]+", pattern), "/" + path.split("?")[0]
        )
    )
    result = OPENAPI["paths"][route][method.lower()]["responses"][str(status)]
    if "$ref" in result:
        result = OPENAPI["components"]["responses"][
            result["$ref"].split("/")[-1]
        ]
    schema = result["content"]["application/json"]["schema"]
    Draft202012Validator(
        dict(schema, components=OPENAPI["components"])
    ).validate(data)


@pytest.fixture(autouse=True)
async def clean(monkeypatch):
    assert engine.url.database == "network_test"
    assert config.redis_url.endswith("/15")

    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
    await cache.flushdb()

    monkeypatch.setattr(config, "age_policy", "hide")
    monkeypatch.setattr(config, "gigachat_credentials", "")


@pytest.fixture
async def client():
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1/"
    ) as client:
        yield client


@pytest.fixture
def api(client):

    async def call(method, path, status=200, token=None, **kwargs):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        response = await client.request(
            method, path, headers=headers, **kwargs
        )
        assert response.status_code == status, (
            method,
            path,
            response.status_code,
            response.text[:300],
        )
        if status == 204:
            assert not response.content
            return None

        data = response.json()
        validate_response(method, path, status, data)
        return data

    return call


@pytest.fixture
def password():
    return "mandragora-krendel-85"


@pytest.fixture
def post_data():
    return {
        "title": "Экспедиция за шушпанчиками",
        "content": "Сегодня капибара захватила дирижабль "
        "и улетела в Кострому.",
        "category_id": 1,
    }


@pytest.fixture
def register(api, password):
    async def create_account(name):
        credentials = {"username": name, "password": password}
        user = await api(
            "POST",
            "auth/register",
            201,
            json=dict(
                credentials,
                first_name="Аграфена",
                last_name="Кувшинникова",
                birth_date="2015-01-01",
            ),
        )
        tokens = await api("POST", "auth/login", json=credentials)
        return user["id"], tokens

    return create_account
