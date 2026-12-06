from dataclasses import asdict, dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class NewPost:
    title: str
    content: str
    category_id: int


@dataclass(frozen=True, slots=True)
class PostPatch:
    title: str | None = None
    content: str | None = None
    category_id: int | None = None

    def changes(self) -> dict[str, str | int]:
        return {
            key: value
            for key, value in asdict(self).items()
            if value is not None
        }


@dataclass(frozen=True, slots=True)
class Filters:
    author_id: int | None = None
    category_id: tuple[int, ...] = ()
    created_from: datetime | None = None
    created_before: datetime | None = None


@dataclass(frozen=True, slots=True)
class Paging:
    limit: int
    cursor: str | None
    context: str
    filters: Filters | None = None
