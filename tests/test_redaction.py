from queuekeeper.redaction import redact, redact_url, safe_error


def test_redaction_is_recursive_and_key_based() -> None:
    raw = {
        "token": "secret-token",
        "nested": [{"Authorization": "Bearer abc", "safe": "kept"}],
        "monkey": "not-sensitive",
    }
    assert redact(raw) == {
        "token": "[REDACTED]",
        "nested": [{"Authorization": "[REDACTED]", "safe": "kept"}],
        "monkey": "not-sensitive",
    }


def test_url_redaction_removes_userinfo_query_and_fragment() -> None:
    assert redact_url("https://user:pass@example.invalid:8443/hook?token=abc#frag") == (
        "https://example.invalid:8443/hook"
    )


def test_url_redaction_preserves_ipv6_brackets() -> None:
    assert redact_url("http://[::1]:8080/hook?token=abc#fragment") == "http://[::1]:8080/hook"


def test_safe_error_redacts_assignments_and_bounds_length() -> None:
    error = safe_error("request failed token=abc password=pw " + "x" * 300, max_length=80)
    assert "abc" not in error and "pw" not in error
    assert len(error) == 80
    assert error.endswith("…")
