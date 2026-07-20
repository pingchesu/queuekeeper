import json
from datetime import UTC, datetime
from pathlib import Path

from queuekeeper.receipts import DeliveryReceipt, JsonlReceiptSink


def test_receipt_sink_appends_redacted_jsonl_with_private_mode(tmp_path: Path) -> None:
    path = tmp_path / "receipts" / "events.jsonl"
    sink = JsonlReceiptSink(path)
    receipt = DeliveryReceipt(
        event_id="event-1",
        endpoint="https://user:pass@example.invalid/hook?token=abc",
        attempted_at=datetime(2026, 1, 1, tzinfo=UTC),
        attempt=1,
        outcome="retried",
        status_code=503,
        retry_at=datetime(2026, 1, 1, 0, 0, 2, tzinfo=UTC),
        error=None,
        metadata={"authorization": "Bearer secret", "decision": "transient"},
    )
    sink.append(receipt)
    sink.append(receipt)
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 2
    assert rows[0]["endpoint"] == "https://example.invalid/hook"
    assert rows[0]["metadata"]["authorization"] == "[REDACTED]"
    assert path.stat().st_mode & 0o777 == 0o600
