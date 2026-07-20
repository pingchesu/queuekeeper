from datetime import UTC, datetime

import pytest

from queuekeeper.errors import ValidationError
from queuekeeper.models import Delivery, parse_timestamp


def test_delivery_accepts_finite_json_and_https_endpoint() -> None:
    delivery = Delivery(event_id="order.created:42", endpoint="https://example.invalid/hook", payload={"count": 2})
    assert delivery.payload_json() == '{"count":2}'


def test_delivery_rejects_unsafe_or_nonfinite_values() -> None:
    with pytest.raises(ValidationError, match="absolute http"):
        Delivery(event_id="e1", endpoint="file:///tmp/out", payload={})
    with pytest.raises(ValidationError, match="finite JSON"):
        Delivery(event_id="e1", endpoint="https://example.invalid", payload={"x": float("nan")})


def test_timestamps_are_normalized_to_utc() -> None:
    parsed = parse_timestamp("2026-01-03T09:00:00+08:00")
    assert parsed == datetime(2026, 1, 3, 1, 0, tzinfo=UTC)
    with pytest.raises(ValidationError, match="timezone"):
        parse_timestamp("2026-01-03T09:00:00")
