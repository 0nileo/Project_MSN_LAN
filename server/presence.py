import time
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Availability(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    status: Literal["online", "away", "busy"]
    reason: str | None = Field(default=None, max_length=100)

    @model_validator(mode="after")
    def check_reason(self):
        if self.status != "busy" and self.reason is not None:
            raise ValueError("Only busy users can set a reason")
        return self

    def public(self, login: str) -> dict:
        return {"login": login, **self.model_dump(exclude_none=True)}

    @property
    def silent_nudges(self) -> bool:
        return self.status in ("away", "busy")


class Nudge(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    recipient: str = Field(min_length=1, max_length=192)


class Typing(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    recipient: str = Field(min_length=1, max_length=192)
    active: bool


class NudgeLimiter:
    def __init__(self):
        self._next_allowed: dict[str, float] = {}

    def allow(self, sender: str) -> bool:
        now = time.monotonic()
        if now < self._next_allowed.get(sender, 0):
            return False
        self._next_allowed[sender] = now + 10
        return True
