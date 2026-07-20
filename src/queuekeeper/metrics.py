"""Small in-process metrics boundary used by the worker and CLI."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True)
class MetricsSnapshot:
    leased: int
    delivered: int
    retried: int
    dead: int
    transport_errors: int


class WorkerMetrics:
    def __init__(self) -> None:
        self._values = {"leased": 0, "delivered": 0, "retried": 0, "dead": 0, "transport_errors": 0}
        self._lock = Lock()

    def increment(self, key: str, count: int = 1) -> None:
        if key not in self._values:
            raise KeyError(key)
        if count < 0:
            raise ValueError("metric increment must not be negative")
        with self._lock:
            self._values[key] += count

    def snapshot(self) -> MetricsSnapshot:
        with self._lock:
            values = dict(self._values)
        return MetricsSnapshot(**values)
