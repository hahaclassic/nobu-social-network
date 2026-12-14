from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Id = Annotated[int, Field(gt=0, le=2**63 - 1)]
Username = Annotated[str, Field(pattern=r"^[A-Za-z0-9_]{3,32}$")]
Password = Annotated[str, Field(min_length=12, max_length=128, repr=False)]


def nonempty(size):
    return StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=size,
        pattern=r"^[^\x00]+$",
    )


Name = Annotated[str, nonempty(64)]
Title = Annotated[str, nonempty(120)]
Content = Annotated[str, nonempty(1000)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Page[T](BaseModel):
    items: list[T]
    next_cursor: str | None


class Paging(Input):
    limit: int = Field(default=20, ge=1, le=100)
    cursor: str | None = Field(default=None, min_length=1, max_length=1024)
