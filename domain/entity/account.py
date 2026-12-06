from dataclasses import dataclass, field
from datetime import date

ACCESS_TOKEN_TTL_SECONDS = 15 * 60


@dataclass(frozen=True, slots=True)
class Registration:
    username: str
    first_name: str
    last_name: str
    birth_date: date
    password: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class TokenPair:
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    token_type: str = "Bearer"
    expires_in: int = ACCESS_TOKEN_TTL_SECONDS
