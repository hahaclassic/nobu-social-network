from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from bootstrap import services
from controllers.errors import register_exception_handlers
from controllers.http import auth, comments, feed, posts, users
from infrastructure.db import cache, engine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    await cache.aclose()
    await engine.dispose()


app = FastAPI(title="Network", version="0.2.0", lifespan=lifespan)

for router in [
    auth.router,
    users.router,
    posts.router,
    feed.router,
    comments.router,
]:
    app.include_router(router, prefix="/api/v1")

app.state.services = services
register_exception_handlers(app)
