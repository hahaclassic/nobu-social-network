from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field, model_validator

from .common import Content, Id, Input, Paging, Title
from .user import Author


class Category(BaseModel):
    id: int
    name: str


class PostCreate(Input):
    title: Title
    content: Content
    category_id: Id


class PostPatch(Input):
    title: Title | None = None
    content: Content | None = None
    category_id: Id | None = None

    @model_validator(mode="after")
    def provided(self):
        if (
            not self.model_fields_set
            or None in self.model_dump(exclude_unset=True).values()
        ):
            raise ValueError("empty field")
        return self


class Analysis(BaseModel):
    sentiment: Literal["positive", "neutral", "negative"] | None
    age_rating: Literal[0, 6, 12, 16, 18] | None
    status: Literal["ready", "pending", "failed", "skipped"]


class Post(BaseModel):
    id: int
    title: str
    content: str
    author: Author
    category: Category
    created_at: datetime
    updated_at: datetime
    likes_count: int
    comments_count: int
    liked_by_me: bool
    analysis: Analysis
    notice: Literal["none", "unrated", "age_limit"]


class Filters(Paging):
    author_id: Id | None = None
    category_id: list[Id] = Field(default_factory=list)
    created_from: AwareDatetime | None = None
    created_before: AwareDatetime | None = None

    @model_validator(mode="after")
    def interval(self):
        if (
            self.created_from
            and self.created_before
            and self.created_from >= self.created_before
        ):
            raise ValueError("invalid range")
        return self
