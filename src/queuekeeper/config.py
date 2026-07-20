"""TOML and environment configuration with explicit precedence."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from queuekeeper.errors import ConfigurationError

_CONFIG_KEYS = {
    "database_path",
    "receipt_path",
    "max_attempts",
    "lease_seconds",
    "batch_size",
    "timeout_seconds",
    "retry_base_seconds",
    "retry_cap_seconds",
}
_ENV_KEYS = {f"QK_{key.upper()}": key for key in _CONFIG_KEYS}


@dataclass(frozen=True)
class Settings:
    database_path: Path = Path("queuekeeper.db")
    receipt_path: Path = Path("queuekeeper-receipts.jsonl")
    max_attempts: int = 5
    lease_seconds: int = 30
    batch_size: int = 20
    timeout_seconds: int = 10
    retry_base_seconds: int = 2
    retry_cap_seconds: int = 300

    def __post_init__(self) -> None:
        positive = {
            "max_attempts": self.max_attempts,
            "lease_seconds": self.lease_seconds,
            "batch_size": self.batch_size,
            "timeout_seconds": self.timeout_seconds,
            "retry_base_seconds": self.retry_base_seconds,
            "retry_cap_seconds": self.retry_cap_seconds,
        }
        invalid = [name for name, value in positive.items() if value < 1]
        if invalid:
            raise ConfigurationError(f"settings must be positive: {', '.join(sorted(invalid))}")
        if self.retry_cap_seconds < self.retry_base_seconds:
            raise ConfigurationError("retry_cap_seconds must be >= retry_base_seconds")


def _parse_int(value: object, context: str) -> int:
    if isinstance(value, bool):
        raise ConfigurationError(f"{context} must be an integer")
    if isinstance(value, int):
        return value
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"{context} must be an integer")
    try:
        parsed = int(value)
    except ValueError as exc:
        raise ConfigurationError(f"{context} must be an integer") from exc
    return parsed


def _read_toml(path: Path | None) -> dict[str, object]:
    if path is None:
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigurationError(f"configuration file does not exist: {path}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError(f"invalid TOML in {path}: {exc}") from exc
    section = data.get("queuekeeper", {})
    if not isinstance(section, dict):
        raise ConfigurationError("[queuekeeper] must be a TOML table")
    unknown = set(section) - _CONFIG_KEYS
    if unknown:
        raise ConfigurationError(f"unknown configuration keys: {', '.join(sorted(unknown))}")
    return dict(section)


def load_settings(path: str | Path | None = None, *, environ: Mapping[str, str] | None = None) -> Settings:
    values = _read_toml(Path(path) if path is not None else None)
    env = os.environ if environ is None else environ
    for env_key, key in _ENV_KEYS.items():
        if env_key in env:
            values[key] = env[env_key]

    integer_fields = _CONFIG_KEYS - {"database_path", "receipt_path"}
    kwargs: dict[str, object] = {}
    for key, value in values.items():
        if key in integer_fields:
            kwargs[key] = _parse_int(value, f"queuekeeper.{key}")
        elif key in {"database_path", "receipt_path"}:
            if not isinstance(value, str) or not value.strip():
                raise ConfigurationError(f"queuekeeper.{key} must be a non-empty path")
            kwargs[key] = Path(value)
    return Settings(**kwargs)  # type: ignore[arg-type]
