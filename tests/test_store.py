from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from queuekeeper.errors import StoreConflictError
from queuekeeper.models import Delivery, DeliveryState
from queuekeeper.store import SQLiteOutbox

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def new_store(tmp_path: Path) -> SQLiteOutbox:
    store = SQLiteOutbox(tmp_path / "queuekeeper.db")
    store.initialize()
    return store


def delivery(event_id: str = "event-1", *, payload: dict[str, object] | None = None) -> Delivery:
    return Delivery(
        event_id=event_id,
        endpoint="https://hooks.example.invalid/delivery",
        payload=payload or {"event": event_id},
        available_at=NOW,
        created_at=NOW,
        updated_at=NOW,
    )


def test_enqueue_is_idempotent_but_conflicts_on_changed_content(tmp_path: Path) -> None:
    store = new_store(tmp_path)
    assert store.enqueue(delivery()) is True
    assert store.enqueue(delivery()) is False
    with pytest.raises(StoreConflictError, match="different content"):
        store.enqueue(delivery(payload={"changed": True}))


def test_leases_ready_rows_in_deterministic_order(tmp_path: Path) -> None:
    store = new_store(tmp_path)
    store.enqueue(delivery("event-b"))
    store.enqueue(delivery("event-a"))
    leased = store.lease_pending(now=NOW, limit=1, lease_seconds=10)
    assert [item.event_id for item in leased] == ["event-a"]
    assert leased[0].state is DeliveryState.LEASED
    assert store.counts() == {"pending": 1, "leased": 1, "delivered": 0, "dead": 0}


def test_expired_lease_can_be_reclaimed(tmp_path: Path) -> None:
    store = new_store(tmp_path)
    store.enqueue(delivery())
    store.lease_pending(now=NOW, limit=1, lease_seconds=10)
    assert store.lease_pending(now=NOW + timedelta(seconds=5), limit=1, lease_seconds=10) == []
    reclaimed = store.lease_pending(now=NOW + timedelta(seconds=11), limit=1, lease_seconds=10)
    assert [item.event_id for item in reclaimed] == ["event-1"]


def test_outcomes_require_a_lease_and_increment_attempts(tmp_path: Path) -> None:
    store = new_store(tmp_path)
    store.enqueue(delivery())
    with pytest.raises(StoreConflictError, match="not leased"):
        store.record_outcome("event-1", now=NOW, delivered=True, retry_at=None, error=None)
    store.lease_pending(now=NOW, limit=1, lease_seconds=10)
    retry = store.record_outcome(
        "event-1",
        now=NOW,
        delivered=False,
        retry_at=NOW + timedelta(seconds=2),
        error="temporary",
    )
    assert retry.state is DeliveryState.PENDING
    assert retry.attempt_count == 1
    store.lease_pending(now=NOW + timedelta(seconds=2), limit=1, lease_seconds=10)
    done = store.record_outcome("event-1", now=NOW + timedelta(seconds=2), delivered=True, retry_at=None, error=None)
    assert done.state is DeliveryState.DELIVERED
    assert done.attempt_count == 2
