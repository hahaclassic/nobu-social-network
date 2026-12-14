from datetime import datetime
from typing import Annotated

from pydantic import BaseModel

from .common import Input, nonempty
from .user import Author


class CommentText(Input):
    content: Annotated[str, nonempty(500)]


class Comment(BaseModel):
    id: int
    author: Author
    content: str
    created_at: datetime
    updated_at: datetime
    post_id: int
