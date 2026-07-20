"""Recursive redaction for receipts and operator-facing errors."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit, urlunsplit

_SENSITIVE_KEY_RE = re.compile(r"(?i)(?:authorization|cookie|password|secret|token|api[_-]?key|credential)")
_REDACTED = "[REDACTED]"


def redact(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): (_REDACTED if _SENSITIVE_KEY_RE.search(str(key)) else redact(item))
            for key, item in value.items()
        }
    if isinstance(value, Sequence) and not isinstance(value, str | bytes | bytearray):
        return [redact(item) for item in value]
    return value


def redact_url(url: str) -> str:
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if ":" in host:
        host = f"[{host}]"
    if parsed.port is not None:
        host = f"{host}:{parsed.port}"
    return urlunsplit((parsed.scheme, host, parsed.path, "", ""))


def safe_error(error: BaseException | str, *, max_length: int = 240) -> str:
    text = " ".join(str(error).split())
    text = re.sub(r"(?i)(authorization|token|password|secret|api[_-]?key)=\S+", rf"\1={_REDACTED}", text)
    if len(text) <= max_length:
        return text
    return text[: max_length - 1] + "…"
