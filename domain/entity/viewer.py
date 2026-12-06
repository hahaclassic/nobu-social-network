from dataclasses import dataclass
from datetime import date
from uuid import UUID

from domain.errors import ForbiddenError


@dataclass(frozen=True)
class Viewer:
    id: int
    username: str
    birth_date: date
    following_version: int
    session_id: UUID

    def age(self, today: date) -> int:
        birth = self.birth_date
        return (
            today.year
            - birth.year
            - ((today.month, today.day) < (birth.month, birth.day))
        )

    def require_author(self, author_id: int) -> None:
        if self.id != author_id:
            raise ForbiddenError
