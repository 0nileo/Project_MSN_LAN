import random
import time
from uuid import uuid4


class Recovery:
    """In-memory state for one signed-in account, independent of the UI."""

    def __init__(self, login: str):
        self.login = login.casefold()
        self.cursor = 0
        self._live: set[int] = set()
        self._pending: dict[str, tuple[float, dict]] = {}
        self._attempt = 0
        self._closed = False
        self._ping: str | None = None

    def disconnected(self) -> int | None:
        """Return the next retry delay in milliseconds, or None after logout."""
        self._ping = None
        if self._closed:
            return None
        ceiling = min(30000, 1000 * 2**self._attempt)
        self._attempt = min(5, self._attempt + 1)
        return random.randint(ceiling // 2, ceiling)

    def close(self) -> None:
        self._closed = True
        self._pending.clear()
        self._live.clear()
        self._ping = None

    def heartbeat(self) -> dict | None:
        """At each interval a missing pong requires a reconnect."""
        if self._closed or self._ping is not None:
            return None
        self._ping = uuid4().hex
        return {"version": 1, "id": self._ping, "type": "ping", "payload": {}}

    def pong(self, request_id: str) -> None:
        if request_id == self._ping:
            self._ping = None

    def compose(self, recipient: str, text: str, style: dict | None = None) -> dict:
        if self._closed:
            raise RuntimeError("Session ended")
        key = uuid4().hex
        command = {
            "version": 1,
            "id": key,
            "type": "message.send",
            "payload": {"recipient": recipient, "text": text},
        }
        if style:
            command["payload"]["style"] = style.copy()
        self._pending[key] = (time.monotonic(), command)
        return command

    def received(self, message: dict) -> bool:
        """Return whether this live event or synchronized row is new."""
        if self._closed:
            return False
        if message["sender"] == self.login:
            self._pending.pop(message["client_id"], None)
        mid = message["message_id"]
        if mid <= self.cursor or mid in self._live:
            return False
        self._live.add(mid)
        return True

    def synchronize(self, page: dict) -> list[dict]:
        fresh = [item for item in page["items"] if self.received(item)]
        self.cursor = max(self.cursor, page["cursor"] or 0)
        self._live = {mid for mid in self._live if mid > self.cursor}
        if not page["has_more"]:
            self._attempt = 0
        return fresh

    def retries(self) -> list[dict]:
        if self.expired_attempts():
            raise TimeoutError("Remove expired sends before retrying")
        return [command for _, command in self._pending.values()]

    def expired_attempts(self) -> list[str]:
        threshold = time.monotonic() - 30 * 86400
        return [key for key, (start, _) in self._pending.items() if start <= threshold]

    def take_failed(self, request_id: str) -> dict | None:
        entry = self._pending.pop(request_id, None)
        return entry[1]["payload"] if entry else None
