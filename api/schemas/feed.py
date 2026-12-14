from typing import Literal

from .common import Paging


class Feed(Paging):
    type: Literal["following", "global"] = "following"
