import os
from typing import Literal

from pydantic import Field, PositiveInt
from pydantic_settings import BaseSettings, SettingsConfigDict
from redis.asyncio import Redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


class Settings(BaseSettings):
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    database_url: str
    jwt_secret: str = Field(min_length=32, repr=False)
    redis_url: str = "redis://localhost"
    age_policy: Literal["hide", "warn"] = "hide"

    feed_cache_size: PositiveInt = 200
    feed_cache_ttl: PositiveInt = 300
    feed_fanout_batch_size: PositiveInt = 500

    gigachat_credentials: str = Field(default="", repr=False)
    analysis_batch_size: PositiveInt = 100
    analysis_request_size: PositiveInt = 10

    @property
    def analysis_enabled(self) -> bool:
        return bool(self.gigachat_credentials.strip())


if (
    os.getenv("POSTGRES_PASSWORD") == "postgres_password"
    or os.getenv("JWT_SECRET") == "jwt_secret"
):
    raise SystemExit(
        "Замените заглушки POSTGRES_PASSWORD и JWT_SECRET в .env. "
        "JWT_SECRET должен содержать не менее 32 символов."
    )

config = Settings()
engine = create_async_engine(
    config.database_url, pool_pre_ping=True, hide_parameters=True
)
sessions = async_sessionmaker(engine, expire_on_commit=False)

cache = Redis.from_url(
    config.redis_url,
    socket_timeout=0.4,
    socket_connect_timeout=0.4,
    decode_responses=True,
    retry=Retry(NoBackoff(), 0),
)
