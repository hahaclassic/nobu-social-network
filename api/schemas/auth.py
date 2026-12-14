from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .common import Input, Name, Password, Username


class Login(Input):
    username: Username
    password: str = Field(min_length=1, max_length=128, repr=False)


class Register(Login):
    password: Password
    first_name: Name
    last_name: Name
    birth_date: date

    @field_validator("birth_date")
    @classmethod
    def past(cls, value):
        if value > datetime.now(UTC).date():
            raise ValueError("future date")
        return value


class Refresh(Input):
    refresh_token: str = Field(min_length=1, max_length=256, repr=False)


class Change(Input):
    current_password: str = Field(max_length=128, repr=False)
    new_password: Password


class Pair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["Bearer"] = "Bearer"
    expires_in: int = 900
