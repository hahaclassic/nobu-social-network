from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from domain.entity.viewer import Viewer
from domain.policy import Visibility
from domain.service.accounts import AuthService, ProfileService
from domain.service.comments import CommentService
from domain.service.feed import PushFeed
from domain.service.posts import PostService
from infrastructure.db import config, sessions
from infrastructure.security import Security
from repository.postgres.accounts import AccountRepository
from repository.postgres.comments import CommentRepository
from repository.postgres.profiles import ProfileRepository
from repository.postgres.publications import PublicationRepository
from repository.redis.feed import RedisTimeline

security = Security(config.jwt_secret)


class Services:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.profiles = ProfileService(repository=ProfileRepository(db))
        self.auth = AuthService(
            repository=AccountRepository(db),
            profiles=self.profiles,
            security=security,
        )

    def posts(self, viewer: Viewer) -> PostService:
        repository = PublicationRepository(
            self.db, analysis_enabled=config.analysis_enabled
        )
        visibility = Visibility(
            age=viewer.age(datetime.now(UTC).date()),
            hide=config.age_policy == "hide",
        )

        return PostService(
            repository=repository,
            profiles=self.profiles.repository,
            viewer=viewer,
            visibility=visibility,
            cursor_secret=config.jwt_secret,
            feed=PushFeed(
                repository=repository,
                cache=RedisTimeline(),
                cache_size=config.feed_cache_size,
            ),
        )

    def comments(self, viewer: Viewer) -> CommentService:
        return CommentService(
            repository=CommentRepository(self.db), posts=self.posts(viewer)
        )


@asynccontextmanager
async def services() -> AsyncIterator[Services]:
    async with sessions.begin() as db:
        yield Services(db)
