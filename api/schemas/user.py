from datetime import date

from pydantic import BaseModel


class Author(BaseModel):
    id: int
    username: str


class Profile(Author):
    first_name: str
    last_name: str
    followers_count: int
    following_count: int
    is_following: bool


class MyProfile(Profile):
    birth_date: date
