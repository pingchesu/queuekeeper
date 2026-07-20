"""Deterministic retry classification and backoff."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RetryDecision:
    retryable: bool
    reason: str
    delay_seconds: int | None


def backoff_seconds(attempt: int, *, base_seconds: int, cap_seconds: int) -> int:
    if attempt < 1:
        raise ValueError("attempt must be >= 1")
    if base_seconds < 1 or cap_seconds < base_seconds:
        raise ValueError("invalid backoff bounds")
    return min(cap_seconds, base_seconds * (1 << (attempt - 1)))


def classify_response(
    status_code: int,
    *,
    attempt: int,
    max_attempts: int,
    base_seconds: int,
    cap_seconds: int,
) -> RetryDecision:
    if not 100 <= status_code <= 599:
        raise ValueError("status_code must be between 100 and 599")
    if attempt >= max_attempts:
        return RetryDecision(False, "attempt-budget-exhausted", None)
    if status_code in {408, 425, 429} or 500 <= status_code <= 599:
        return RetryDecision(
            True,
            "transient-http-status",
            backoff_seconds(attempt, base_seconds=base_seconds, cap_seconds=cap_seconds),
        )
    return RetryDecision(False, "terminal-http-status", None)
