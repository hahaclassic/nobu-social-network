from dataclasses import dataclass

from domain.entity.post import Paging
from domain.errors import MissingError
from domain.repository import Comments

from .paging import PaginationWindow
from .posts import PostService, build_author


@dataclass
class CommentService:
    repository: Comments
    posts: PostService

    async def thread(self, post_id: int, params: Paging) -> dict:
        await self.posts.get_post(post_id, lock="read")
        window = PaginationWindow(
            current_user=self.posts.viewer,
            scope=f"comments:{post_id}",
            params=params,
            cursor_secret=self.posts.cursor_secret,
        )
        rows = await self.repository.thread(post_id, window)
        return window.page(
            [dict(row, author=build_author(row)) for row in rows]
        )

    async def get(self, comment_id: int) -> dict:
        row = await self.repository.get(comment_id)
        if row is None:
            raise MissingError
        return dict(row, author=build_author(row))

    async def add(self, post_id: int, content: str) -> dict:
        await self.posts.get_post(post_id, lock="read")
        comment_id = await self.repository.add(
            post_id, self.posts.viewer.id, content
        )
        return await self.get(comment_id)

    async def require_owner(self, comment_id: int) -> None:
        row = await self.get(comment_id)
        await self.posts.get_post(row["post_id"], lock="read")
        self.posts.viewer.require_author(row["author_id"])

    async def change(self, comment_id: int, content: str) -> dict:
        await self.require_owner(comment_id)
        await self.repository.change(comment_id, content)
        return await self.get(comment_id)

    async def remove(self, comment_id: int) -> None:
        await self.require_owner(comment_id)
        await self.repository.remove(comment_id)
