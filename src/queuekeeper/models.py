"""Domain models shared by the CLI, store, and worker."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from urllib.parse import urlparse

from queuekeeper.errors import ValidationError

_EVENT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


class DeliveryState(StrEnum):
    PENDING = "pending"
    LEASED = "leased"
    DELIVERED = "delivered"
    DEAD = "dead"


def utc_now() -> datetime:
    return datetime.now(tz=UTC)


def parse_timestamp(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError(f"invalid RFC3339 timestamp: {value}") from exc
    if parsed.tzinfo is None:
        raise ValidationError("timestamp must include a timezone")
    return parsed.astimezone(UTC)


@dataclass(frozen=True)
class Delivery:
    event_id: str
    endpoint: str
    payload: dict[str, Any]
    state: DeliveryState = DeliveryState.PENDING
    attempt_count: int = 0
    available_at: datetime = field(default_factory=utc_now)
    leased_until: datetime | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    last_error: str | None = None

    def __post_init__(self) -> None:
        if not _EVENT_ID_RE.fullmatch(self.event_id):
            raise ValidationError("event_id must be 1-128 URL-safe identifier characters")
        parsed = urlparse(self.endpoint)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValidationError("endpoint must be an absolute http(s) URL")
        if self.attempt_count < 0:
            raise ValidationError("attempt_count must not be negative")
        for name, value in (
            ("available_at", self.available_at),
            ("created_at", self.created_at),
            ("updated_at", self.updated_at),
        ):
            if value.tzinfo is None:
                raise ValidationError(f"{name} must include a timezone")
        try:
            json.dumps(self.payload, allow_nan=False, sort_keys=True)
        except (TypeError, ValueError) as exc:
            raise ValidationError("payload must be finite JSON data") from exc

    def payload_json(self) -> str:
        return json.dumps(self.payload, allow_nan=False, sort_keys=True, separators=(",", ":"))
