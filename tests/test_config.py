from pathlib import Path

import pytest

from queuekeeper.config import ConfigurationError, Settings, load_settings


def test_defaults_are_operational() -> None:
    settings = load_settings(environ={})
    assert settings.database_path == Path("queuekeeper.db")
    assert settings.max_attempts == 5
    assert settings.retry_cap_seconds >= settings.retry_base_seconds


def test_environment_overrides_toml(tmp_path: Path) -> None:
    config = tmp_path / "queuekeeper.toml"
    config.write_text("[queuekeeper]\nmax_attempts = 4\ndatabase_path = 'from-file.db'\n", encoding="utf-8")
    settings = load_settings(config, environ={"QK_MAX_ATTEMPTS": "7", "QK_DATABASE_PATH": "from-env.db"})
    assert settings.max_attempts == 7
    assert settings.database_path == Path("from-env.db")


def test_unknown_toml_keys_fail_closed(tmp_path: Path) -> None:
    config = tmp_path / "queuekeeper.toml"
    config.write_text("[queuekeeper]\nsecret_mode = true\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="unknown configuration keys"):
        load_settings(config, environ={})


def test_invalid_integer_and_bounds_are_rejected() -> None:
    with pytest.raises(ConfigurationError, match="must be an integer"):
        load_settings(environ={"QK_BATCH_SIZE": "many"})
    with pytest.raises(ConfigurationError, match="retry_cap_seconds"):
        Settings(retry_base_seconds=20, retry_cap_seconds=10)
