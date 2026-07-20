import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from queuekeeper.config import Settings
from queuekeeper.errors import TransportError
from queuekeeper.metrics import WorkerMetrics
from queuekeeper.models import Delivery, DeliveryState
from queuekeeper.receipts import JsonlReceiptSink
from queuekeeper.service import DeliveryService
from queuekeeper.store import SQLiteOutbox
from queuekeeper.transport import TransportResponse

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@dataclass
class FakeTransport:
    outcomes: list[int | Exception]

    def deliver(self, delivery: Delivery, *, timeout_seconds: int) -> TransportResponse:
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return TransportResponse(outcome, 0)


def build_service(
    tmp_path: Path,
    outcomes: list[int | Exception],
) -> tuple[DeliveryService, SQLiteOutbox, Path, WorkerMetrics]:
    settings = Settings(
        database_path=tmp_path / "queuekeeper.db",
        receipt_path=tmp_path / "receipts.jsonl",
        batch_size=10,
        lease_seconds=20,
        retry_base_seconds=2,
        retry_cap_seconds=20,
    )
    store = SQLiteOutbox(settings.database_path)
    store.initialize()
    store.enqueue(
        Delivery(
            event_id="event-1",
            endpoint="https://example.invalid/hook",
            payload={"value": 1},
            available_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    metrics = WorkerMetrics()
    service = DeliveryService(
        settings=settings,
        store=store,
        transport=FakeTransport(outcomes),
        receipts=JsonlReceiptSink(settings.receipt_path),
        metrics=metrics,
        clock=lambda: NOW,
    )
    return service, store, settings.receipt_path, metrics


def test_successful_delivery_records_state_receipt_and_metrics(tmp_path: Path) -> None:
    service, store, receipts, metrics = build_service(tmp_path, [204])
    assert service.process_once() == 1
    assert store.get("event-1").state is DeliveryState.DELIVERED
    row = json.loads(receipts.read_text(encoding="utf-8"))
    assert row["outcome"] == "delivered"
    assert metrics.snapshot().delivered == 1


def test_transient_status_schedules_retry(tmp_path: Path) -> None:
    service, store, receipts, metrics = build_service(tmp_path, [503])
    assert service.process_once() == 1
    delivery = store.get("event-1")
    assert delivery.state is DeliveryState.PENDING
    assert delivery.available_at > NOW
    assert json.loads(receipts.read_text(encoding="utf-8"))["outcome"] == "retried"
    assert metrics.snapshot().retried == 1


def test_transport_error_is_redacted_and_retried(tmp_path: Path) -> None:
    service, store, receipts, metrics = build_service(tmp_path, [TransportError("token=abc connection failed")])
    service.process_once()
    delivery = store.get("event-1")
    assert delivery.state is DeliveryState.PENDING
    assert "abc" not in (delivery.last_error or "")
    row = json.loads(receipts.read_text(encoding="utf-8"))
    assert "abc" not in row["error"]
    assert metrics.snapshot().transport_errors == 1
