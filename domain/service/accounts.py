import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from domain.entity.account import Registration, TokenPair
from domain.entity.viewer import Viewer
from domain.errors import ConflictError, MissingError, UnauthorizedError
from domain.interfaces import Credentials
from domain.repository import Accounts, Profiles

SESSION_LIFETIME = timedelta(days=30)
REFRESH_TOKEN_BYTES = 48


def hash_refresh_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


@dataclass
class ProfileService:
    repository: Profiles

    async def profile(self, user_id: int, viewer_id: int) -> dict:
        row = await self.repository.profile(user_id, viewer_id)
        if not row:
            raise MissingError
        return row

    async def subscribe(
        self, current_user: Viewer, target_user_id: int, enabled: bool
    ) -> None:
        if enabled and current_user.id == target_user_id:
            raise ConflictError
        if not await self.repository.exists(target_user_id):
            raise MissingError
        await self.repository.subscription(
            current_user.id, target_user_id, enabled
        )


@dataclass
class AuthService:
    repository: Accounts
    profiles: ProfileService
    security: Credentials

    async def current(self, token: str | None) -> Viewer:
        if not token:
            raise UnauthorizedError

        user_id, session_id = self.security.decode(token)
        viewer = await self.repository.current(user_id, session_id)
        if not viewer:
            raise UnauthorizedError
        return viewer

    async def register(self, data: Registration) -> dict:
        values = {
            "first_name": data.first_name,
            "last_name": data.last_name,
            "birth_date": data.birth_date,
            "username": data.username.lower(),
            "password_hash": await self.security.hash_password(data.password),
        }

        user_id = await self.repository.register(values)
        if not user_id:
            raise ConflictError
        return await self.profiles.profile(user_id, user_id)

    async def verify(self, username: str, password: str) -> int:
        record = await self.repository.credentials(username.lower())
        if not record:
            raise UnauthorizedError
        user_id, hashed = record
        await self.security.verify(hashed, password)
        return user_id

    async def login(self, username: str, password: str) -> TokenPair:
        user_id = await self.verify(username, password)
        session_id = uuid4()
        token = secrets.token_urlsafe(REFRESH_TOKEN_BYTES)

        await self.repository.start(
            user_id=user_id,
            session_id=session_id,
            digest=hash_refresh_token(token),
            expires_at=datetime.now(UTC) + SESSION_LIFETIME,
        )
        return self.security.issue_tokens(user_id, session_id, token)

    async def refresh(self, refresh_token: str) -> TokenPair:
        token = secrets.token_urlsafe(REFRESH_TOKEN_BYTES)
        record = await self.repository.rotate(
            hash_refresh_token(refresh_token), hash_refresh_token(token)
        )
        if not record:
            raise UnauthorizedError
        return self.security.issue_tokens(*record, token)

    async def logout(self, current_user: Viewer) -> None:
        await self.repository.revoke(current_user.session_id)

    async def change_password(
        self, current_user: Viewer, current_password: str, new_password: str
    ) -> None:
        await self.verify(current_user.username, current_password)
        password_hash = await self.security.hash_password(new_password)
        await self.repository.change_password(current_user.id, password_hash)
