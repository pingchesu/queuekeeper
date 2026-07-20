"""Append-only, redacted delivery receipts."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from queuekeeper.redaction import redact, redact_url


@dataclass(frozen=True)
class DeliveryReceipt:
    event_id: str
    endpoint: str
    attempted_at: datetime
    attempt: int
    outcome: str
    status_code: int | None
    retry_at: datetime | None
    error: str | None
    metadata: dict[str, Any]

    def as_json(self) -> str:
        payload = asdict(self)
        payload["endpoint"] = redact_url(self.endpoint)
        payload["attempted_at"] = self.attempted_at.astimezone(UTC).isoformat()
        payload["retry_at"] = self.retry_at.astimezone(UTC).isoformat() if self.retry_at else None
        return json.dumps(redact(payload), allow_nan=False, sort_keys=True, separators=(",", ":"))


class JsonlReceiptSink:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(self, receipt: DeliveryReceipt) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = (receipt.as_json() + "\n").encode("utf-8")
        descriptor = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.write(descriptor, data)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
