from typing import Protocol
from uuid import UUID

from domain.entity.account import TokenPair
from domain.entity.analysis import AnalysisInput, AnalysisResult
from domain.entity.viewer import Viewer
from domain.service.paging import PaginationWindow


class Feed(Protocol):
    async def page(
        self,
        viewer: Viewer,
        window: PaginationWindow,
        *,
        following: bool,
        max_rating: int | None,
    ) -> list[dict]: ...


class ContentAnalyzer(Protocol):
    async def analyze(
        self, posts: list[AnalysisInput]
    ) -> list[AnalysisResult]: ...


class Credentials(Protocol):
    def decode(self, token: str) -> tuple[int, UUID]: ...
    def issue_tokens(
        self, user_id: int, session_id: UUID, token: str
    ) -> TokenPair: ...
    async def hash_password(self, password: str) -> str: ...
    async def verify(self, hashed: str, password: str) -> None: ...
