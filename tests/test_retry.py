import pytest

from queuekeeper.retry import backoff_seconds, classify_response


def test_backoff_is_exponential_and_capped() -> None:
    assert [backoff_seconds(i, base_seconds=2, cap_seconds=10) for i in range(1, 6)] == [2, 4, 8, 10, 10]


def test_transient_and_terminal_statuses_are_distinct() -> None:
    retry = classify_response(429, attempt=2, max_attempts=5, base_seconds=2, cap_seconds=30)
    assert retry.retryable is True
    assert retry.delay_seconds == 4
    terminal = classify_response(400, attempt=1, max_attempts=5, base_seconds=2, cap_seconds=30)
    assert terminal.retryable is False
    assert terminal.reason == "terminal-http-status"


def test_attempt_budget_wins_over_transient_status() -> None:
    exhausted = classify_response(503, attempt=5, max_attempts=5, base_seconds=2, cap_seconds=30)
    assert exhausted.retryable is False
    assert exhausted.reason == "attempt-budget-exhausted"


def test_invalid_inputs_fail() -> None:
    with pytest.raises(ValueError):
        backoff_seconds(0, base_seconds=2, cap_seconds=10)
    with pytest.raises(ValueError):
        classify_response(999, attempt=1, max_attempts=5, base_seconds=2, cap_seconds=30)
