import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

from domain.entity.account import ACCESS_TOKEN_TTL_SECONDS, TokenPair
from domain.errors import UnauthorizedError


class Security:
    def __init__(self, secret: str) -> None:
        self.secret = secret
        self.hasher = PasswordHasher()

    def decode(self, token: str) -> tuple[int, UUID]:
        try:
            payload = jwt.decode(
                token,
                self.secret,
                algorithms=["HS256"],
                options={"require": ["exp", "sub", "sid"]},
            )
            session_id = UUID(payload["sid"])
            user_id = int(payload["sub"])
        except jwt.InvalidTokenError, ValueError, TypeError, AttributeError:
            raise UnauthorizedError from None
        return user_id, session_id

    async def hash_password(self, password: str) -> str:
        return await asyncio.to_thread(self.hasher.hash, password)

    async def verify(self, hashed: str, password: str) -> None:
        try:
            await asyncio.to_thread(self.hasher.verify, hashed, password)
        except VerificationError:
            raise UnauthorizedError from None

    def issue_tokens(
        self, user_id: int, session_id: UUID, token: str
    ) -> TokenPair:
        access = jwt.encode(
            {
                "sub": str(user_id),
                "sid": str(session_id),
                "exp": datetime.now(UTC)
                + timedelta(seconds=ACCESS_TOKEN_TTL_SECONDS),
                "jti": secrets.token_hex(12),
            },
            self.secret,
            algorithm="HS256",
        )
        return TokenPair(access_token=access, refresh_token=token)
