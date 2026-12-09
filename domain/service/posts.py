from dataclasses import asdict, dataclass

from domain.entity.post import Filters, NewPost, Paging, PostPatch
from domain.entity.viewer import Viewer
from domain.errors import InvalidError, MissingError
from domain.interfaces import Feed
from domain.policy import Visibility
from domain.repository import Profiles, Publications

from .paging import PaginationWindow


def build_author(row: dict) -> dict:
    return {"id": row["author_id"], "username": row["username"]}


@dataclass
class PostService:
    repository: Publications
    profiles: Profiles
    viewer: Viewer
    visibility: Visibility
    cursor_secret: str
    feed: Feed

    def build_post_card(self, row: dict) -> dict:
        return dict(
            row,
            author=build_author(row),
            category={"id": row["category_id"], "name": row["name"]},
            analysis={
                "status": row["analysis_status"],
                "sentiment": row["sentiment"],
                "age_rating": row["age_rating"],
            },
            notice=self.visibility.notice(row["age_rating"]),
        )

    def _window(self, scope: str, params: Paging) -> PaginationWindow:
        return PaginationWindow(
            current_user=self.viewer,
            scope=scope,
            params=params,
            cursor_secret=self.cursor_secret,
        )

    async def get_feed(self, params: Paging, *, following: bool) -> dict:
        window = self._window("feed", params)
        rows = await self.feed.page(
            self.viewer,
            window,
            following=following,
            max_rating=self.visibility.max_rating,
        )
        return window.page([self.build_post_card(row) for row in rows])

    async def list_posts(
        self, params: Paging, scope: str, *, author_id: int | None = None
    ) -> dict:
        if author_id and not await self.profiles.exists(author_id):
            raise MissingError

        mine = scope == "mine"
        window = self._window(scope, params)
        rows = await self.repository.list_posts(
            viewer=self.viewer,
            window=window,
            max_rating=None if mine else self.visibility.max_rating,
            filters=params.filters
            or Filters(author_id=self.viewer.id if mine else author_id),
        )
        return window.page([self.build_post_card(row) for row in rows])

    async def get_post(self, post_id: int, lock: str | None = None) -> dict:
        post = await self.repository.get_post(
            user_id=self.viewer.id,
            post_id=post_id,
            max_rating=self.visibility.max_rating,
            lock=lock,
        )
        if post is None:
            raise MissingError
        if lock == "write":
            self.viewer.require_author(post["author_id"])
        return post

    async def read(self, post_id: int) -> dict:
        return self.build_post_card(await self.get_post(post_id))

    async def categories(self) -> list[dict]:
        return await self.repository.categories()

    async def check_category(self, category_id: int | None) -> None:
        if category_id and not await self.repository.category_exists(
            category_id
        ):
            raise InvalidError

    async def publish(self, data: NewPost) -> dict:
        await self.check_category(data.category_id)
        post_id = await self.repository.create(self.viewer.id, asdict(data))
        return await self.read(post_id)

    async def edit(self, post_id: int, data: PostPatch) -> dict:
        post = await self.get_post(post_id, lock="write")
        await self.check_category(data.category_id)

        values = data.changes()
        text_changed = any(
            values[field] != post[field]
            for field in ("title", "content")
            if field in values
        )

        await self.repository.edit(post_id, values, reanalyze=text_changed)
        return await self.read(post_id)

    async def remove(self, post_id: int) -> None:
        await self.get_post(post_id, lock="write")
        await self.repository.remove(post_id)

    async def set_like(self, post_id: int, enabled: bool) -> None:
        await self.get_post(post_id, lock="read")
        await self.repository.set_like(post_id, self.viewer.id, enabled)
