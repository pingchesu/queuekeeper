import json
from pathlib import Path

import pytest

from queuekeeper.cli import main


def config_file(tmp_path: Path) -> Path:
    path = tmp_path / "queuekeeper.toml"
    path.write_text(
        "[queuekeeper]\n"
        f"database_path = '{tmp_path / 'queue.db'}'\n"
        f"receipt_path = '{tmp_path / 'receipts.jsonl'}'\n",
        encoding="utf-8",
    )
    return path


def test_init_enqueue_status_and_redacted_inspect(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = config_file(tmp_path)
    assert main(["--config", str(config), "init"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "initialized"

    args = [
        "--config",
        str(config),
        "enqueue",
        "event-1",
        "https://user:pass@example.invalid/hook?token=abc",
        "--payload",
        '{"token":"secret","value":1}',
    ]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "created"
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "already_exists"

    assert main(["--config", str(config), "status"]) == 0
    counts = json.loads(capsys.readouterr().out)["counts"]
    assert counts["pending"] == 1

    assert main(["--config", str(config), "inspect", "event-1", "--include-payload"]) == 0
    inspected = json.loads(capsys.readouterr().out)
    assert inspected["endpoint"] == "https://example.invalid/hook"
    assert inspected["payload"]["token"] == "[REDACTED]"


def test_missing_event_is_an_operator_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    config = config_file(tmp_path)
    assert main(["--config", str(config), "inspect", "missing"]) == 2
    assert "queuekeeper error" in capsys.readouterr().err
