from dataclasses import dataclass

from domain.entity.post import Filters
from domain.entity.viewer import Viewer
from domain.repository import Publications, Timeline

from .paging import PaginationWindow


@dataclass
class PushFeed:
    repository: Publications
    cache: Timeline
    cache_size: int

    async def page(
        self,
        viewer: Viewer,
        window: PaginationWindow,
        *,
        following: bool,
        max_rating: int | None,
    ) -> list[dict]:
        if following and window.after is None:
            rows = await self._first_page(viewer, window, max_rating)
            if rows is not None:
                return rows

        return await self.repository.list_posts(
            viewer=viewer,
            window=window,
            filters=Filters(),
            following=following,
            max_rating=max_rating,
        )

    async def _first_page(
        self, viewer: Viewer, window: PaginationWindow, max_rating: int | None
    ) -> list[dict] | None:
        cached_ids = await self.cache.read(viewer)
        if cached_ids is None:
            return None

        if not cached_ids:
            # Воркер сможет добавлять посты уже во время чтения БД.
            token = await self.cache.begin_fill(viewer)
            if token is None:
                return None
            recent_posts = await self.repository.recent(
                viewer.id, self.cache_size
            )
            await self.cache.fill(viewer, token, recent_posts)
            return None

        rows = await self.repository.list_posts(
            viewer=viewer,
            window=window,
            filters=Filters(),
            following=True,
            max_rating=max_rating,
            candidates=cached_ids,
        )
        # Если кеша недостаточно для пагинации, читаем из PostgreSQL.
        return rows if len(rows) > window.limit else None
