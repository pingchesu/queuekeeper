"""SQLite-backed durable outbox with explicit state transitions."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from queuekeeper.errors import StoreConflictError
from queuekeeper.models import Delivery, DeliveryState, parse_timestamp

_SCHEMA_VERSION = 1


class SQLiteOutbox:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.executescript(
                """
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS schema_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS deliveries (
                    event_id TEXT PRIMARY KEY,
                    endpoint TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    state TEXT NOT NULL CHECK (state IN ('pending', 'leased', 'delivered', 'dead')),
                    attempt_count INTEGER NOT NULL CHECK (attempt_count >= 0),
                    available_at TEXT NOT NULL,
                    leased_until TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    last_error TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_deliveries_ready
                    ON deliveries(state, available_at, leased_until);
                COMMIT;
                """
            )
            existing = connection.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'").fetchone()
            if existing is None:
                connection.execute(
                    "INSERT INTO schema_meta(key, value) VALUES ('schema_version', ?)",
                    (str(_SCHEMA_VERSION),),
                )
            elif int(existing["value"]) != _SCHEMA_VERSION:
                raise StoreConflictError(f"unsupported database schema version: {existing['value']}")

    def enqueue(self, delivery: Delivery) -> bool:
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT endpoint, payload_json FROM deliveries WHERE event_id = ?",
                (delivery.event_id,),
            ).fetchone()
            if existing is not None:
                connection.rollback()
                if existing["endpoint"] == delivery.endpoint and existing["payload_json"] == delivery.payload_json():
                    return False
                raise StoreConflictError(f"event_id already exists with different content: {delivery.event_id}")
            connection.execute(
                """
                INSERT INTO deliveries(
                    event_id, endpoint, payload_json, state, attempt_count,
                    available_at, leased_until, created_at, updated_at, last_error
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    delivery.event_id,
                    delivery.endpoint,
                    delivery.payload_json(),
                    delivery.state.value,
                    delivery.attempt_count,
                    delivery.available_at.astimezone(UTC).isoformat(),
                    delivery.leased_until.astimezone(UTC).isoformat() if delivery.leased_until else None,
                    delivery.created_at.astimezone(UTC).isoformat(),
                    delivery.updated_at.astimezone(UTC).isoformat(),
                    delivery.last_error,
                ),
            )
            connection.commit()
            return True

    def lease_pending(self, *, now: datetime, limit: int, lease_seconds: int) -> list[Delivery]:
        if now.tzinfo is None:
            raise ValueError("now must include a timezone")
        if limit < 1 or lease_seconds < 1:
            raise ValueError("limit and lease_seconds must be positive")
        now_utc = now.astimezone(UTC)
        lease_until = now_utc + timedelta(seconds=lease_seconds)
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                """
                SELECT * FROM deliveries
                WHERE (state = 'pending' AND available_at <= ?)
                   OR (state = 'leased' AND leased_until <= ?)
                ORDER BY available_at, created_at, event_id
                LIMIT ?
                """,
                (now_utc.isoformat(), now_utc.isoformat(), limit),
            ).fetchall()
            event_ids = [str(row["event_id"]) for row in rows]
            if event_ids:
                placeholders = ",".join("?" for _ in event_ids)
                connection.execute(
                    "UPDATE deliveries SET state = 'leased', leased_until = ?, updated_at = ? "
                    f"WHERE event_id IN ({placeholders})",
                    (lease_until.isoformat(), now_utc.isoformat(), *event_ids),
                )
            connection.commit()
        return [self.get(event_id) for event_id in event_ids]

    def record_outcome(
        self,
        event_id: str,
        *,
        now: datetime,
        delivered: bool,
        retry_at: datetime | None,
        error: str | None,
    ) -> Delivery:
        if now.tzinfo is None or (retry_at is not None and retry_at.tzinfo is None):
            raise ValueError("outcome timestamps must include a timezone")
        if delivered and retry_at is not None:
            raise ValueError("delivered outcome cannot include retry_at")
        if delivered:
            next_state = DeliveryState.DELIVERED
        elif retry_at:
            next_state = DeliveryState.PENDING
        else:
            next_state = DeliveryState.DEAD
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT state FROM deliveries WHERE event_id = ?", (event_id,)).fetchone()
            if row is None:
                connection.rollback()
                raise KeyError(event_id)
            if row["state"] != DeliveryState.LEASED.value:
                connection.rollback()
                raise StoreConflictError(f"delivery is not leased: {event_id}")
            connection.execute(
                """
                UPDATE deliveries
                SET state = ?, attempt_count = attempt_count + 1,
                    available_at = ?, leased_until = NULL, updated_at = ?, last_error = ?
                WHERE event_id = ?
                """,
                (
                    next_state.value,
                    (retry_at or now).astimezone(UTC).isoformat(),
                    now.astimezone(UTC).isoformat(),
                    error,
                    event_id,
                ),
            )
            connection.commit()
        return self.get(event_id)

    def get(self, event_id: str) -> Delivery:
        with self._connection() as connection:
            row = connection.execute("SELECT * FROM deliveries WHERE event_id = ?", (event_id,)).fetchone()
        if row is None:
            raise KeyError(event_id)
        return _delivery_from_row(row)

    def counts(self) -> dict[str, int]:
        result = {state.value: 0 for state in DeliveryState}
        with self._connection() as connection:
            rows = connection.execute("SELECT state, COUNT(*) AS count FROM deliveries GROUP BY state").fetchall()
        for row in rows:
            result[str(row["state"])] = int(row["count"])
        return result


def _delivery_from_row(row: sqlite3.Row) -> Delivery:
    payload = json.loads(str(row["payload_json"]))
    if not isinstance(payload, dict):
        raise StoreConflictError("stored payload must be a JSON object")
    return Delivery(
        event_id=str(row["event_id"]),
        endpoint=str(row["endpoint"]),
        payload=payload,
        state=DeliveryState(str(row["state"])),
        attempt_count=int(row["attempt_count"]),
        available_at=parse_timestamp(str(row["available_at"])),
        leased_until=parse_timestamp(str(row["leased_until"])) if row["leased_until"] else None,
        created_at=parse_timestamp(str(row["created_at"])),
        updated_at=parse_timestamp(str(row["updated_at"])),
        last_error=str(row["last_error"]) if row["last_error"] is not None else None,
    )
