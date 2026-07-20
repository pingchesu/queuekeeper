"""Delivery worker orchestration."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta

from queuekeeper.config import Settings
from queuekeeper.errors import TransportError
from queuekeeper.metrics import WorkerMetrics
from queuekeeper.models import Delivery, utc_now
from queuekeeper.receipts import DeliveryReceipt, JsonlReceiptSink
from queuekeeper.redaction import safe_error
from queuekeeper.retry import RetryDecision, backoff_seconds, classify_response
from queuekeeper.store import SQLiteOutbox
from queuekeeper.transport import Transport


class DeliveryService:
    def __init__(
        self,
        *,
        settings: Settings,
        store: SQLiteOutbox,
        transport: Transport,
        receipts: JsonlReceiptSink,
        metrics: WorkerMetrics | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self.settings = settings
        self.store = store
        self.transport = transport
        self.receipts = receipts
        self.metrics = metrics or WorkerMetrics()
        self.clock = clock

    def process_once(self) -> int:
        now = self.clock()
        leased = self.store.lease_pending(
            now=now,
            limit=self.settings.batch_size,
            lease_seconds=self.settings.lease_seconds,
        )
        self.metrics.increment("leased", len(leased))
        for delivery in leased:
            self._deliver_one(delivery)
        return len(leased)

    def _deliver_one(self, delivery: Delivery) -> None:
        attempted_at = self.clock()
        attempt = delivery.attempt_count + 1
        status_code: int | None = None
        error: str | None = None
        try:
            response = self.transport.deliver(delivery, timeout_seconds=self.settings.timeout_seconds)
            status_code = response.status_code
            decision = classify_response(
                response.status_code,
                attempt=attempt,
                max_attempts=self.settings.max_attempts,
                base_seconds=self.settings.retry_base_seconds,
                cap_seconds=self.settings.retry_cap_seconds,
            )
            delivered = 200 <= response.status_code <= 299
            if delivered:
                decision = RetryDecision(False, "delivered", None)
            elif not decision.retryable:
                error = f"http-status-{response.status_code}"
        except TransportError as exc:
            error = safe_error(exc)
            self.metrics.increment("transport_errors")
            if attempt < self.settings.max_attempts:
                decision = RetryDecision(
                    True,
                    "transport-error",
                    backoff_seconds(
                        attempt,
                        base_seconds=self.settings.retry_base_seconds,
                        cap_seconds=self.settings.retry_cap_seconds,
                    ),
                )
            else:
                decision = RetryDecision(False, "attempt-budget-exhausted", None)
            delivered = False

        if decision.retryable:
            if decision.delay_seconds is None:
                raise RuntimeError("retryable decision must include a delay")
            retry_at = attempted_at + timedelta(seconds=decision.delay_seconds)
        else:
            retry_at = None
        stored = self.store.record_outcome(
            delivery.event_id,
            now=attempted_at,
            delivered=delivered,
            retry_at=retry_at,
            error=error,
        )
        outcome = "delivered" if delivered else ("retried" if decision.retryable else "dead")
        self.metrics.increment(outcome)
        self.receipts.append(
            DeliveryReceipt(
                event_id=delivery.event_id,
                endpoint=delivery.endpoint,
                attempted_at=attempted_at,
                attempt=stored.attempt_count,
                outcome=outcome,
                status_code=status_code,
                retry_at=retry_at,
                error=error,
                metadata={"decision": decision.reason},
            )
        )
