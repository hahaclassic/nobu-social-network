import base64
import hmac
import json
from datetime import datetime

from domain.entity.post import Paging
from domain.entity.viewer import Viewer
from domain.errors import InvalidError


class PaginationWindow:
    def __init__(
        self,
        current_user: Viewer,
        scope: str,
        params: Paging,
        cursor_secret: str,
    ) -> None:
        self.limit = params.limit
        # Подпись курсора учитывает пользователя и параметры запроса.
        context = f"{cursor_secret}:{current_user.id}:{scope}:{params.context}"
        self.key = context.encode()
        self.after = (
            self._decode_cursor(params.cursor) if params.cursor else None
        )

    def _decode_cursor(self, cursor: str) -> tuple[datetime, int]:
        try:
            raw = base64.b64decode(cursor, altchars=b"-_", validate=True)
            payload, signature = raw[:-32], raw[-32:]
            expected = hmac.digest(self.key, payload, "sha256")
            if not hmac.compare_digest(signature, expected):
                raise InvalidError

            created_at, item_id = json.loads(payload)
            return datetime.fromisoformat(created_at), item_id
        except ValueError, TypeError:
            raise InvalidError from None

    def page(self, items: list[dict]) -> dict:
        if len(items) <= self.limit:
            return {"items": items, "next_cursor": None}

        items = items[: self.limit]
        last = items[-1]
        payload = json.dumps(
            [last["created_at"].isoformat(), last["id"]]
        ).encode()
        signature = hmac.digest(self.key, payload, "sha256")
        cursor = base64.urlsafe_b64encode(payload + signature).decode()

        return {"items": items, "next_cursor": cursor}
