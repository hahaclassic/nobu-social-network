from dataclasses import dataclass


@dataclass(frozen=True)
class Visibility:
    age: int
    hide: bool

    @property
    def max_rating(self) -> int | None:
        return self.age if self.hide else None

    def notice(self, rating: int | None) -> str:
        if rating is None:
            return "unrated"
        return "age_limit" if rating > self.age else "none"
