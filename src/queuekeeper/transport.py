"""HTTP transport boundary for QueueKeeper workers."""

from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol

from queuekeeper.errors import TransportError
from queuekeeper.models import Delivery


@dataclass(frozen=True)
class TransportResponse:
    status_code: int
    response_bytes: int


class Transport(Protocol):
    def deliver(self, delivery: Delivery, *, timeout_seconds: int) -> TransportResponse: ...


class UrlLibTransport:
    def deliver(self, delivery: Delivery, *, timeout_seconds: int) -> TransportResponse:
        body = delivery.payload_json().encode("utf-8")
        request = urllib.request.Request(
            delivery.endpoint,
            method="POST",
            data=body,
            headers={
                "Content-Type": "application/json",
                "User-Agent": "QueueKeeper/0.1",
                "X-QueueKeeper-Event": delivery.event_id,
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                data = response.read()
                return TransportResponse(int(response.status), len(data))
        except urllib.error.HTTPError as exc:
            data = exc.read()
            return TransportResponse(int(exc.code), len(data))
        except (OSError, urllib.error.URLError, TimeoutError) as exc:
            raise TransportError(str(exc)) from exc
