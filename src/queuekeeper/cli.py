"""QueueKeeper command-line interface."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from queuekeeper.config import Settings, load_settings
from queuekeeper.errors import QueueKeeperError
from queuekeeper.metrics import WorkerMetrics
from queuekeeper.models import Delivery
from queuekeeper.receipts import JsonlReceiptSink
from queuekeeper.redaction import redact, redact_url
from queuekeeper.service import DeliveryService
from queuekeeper.store import SQLiteOutbox
from queuekeeper.transport import UrlLibTransport


def _load_payload(raw: str) -> dict[str, Any]:
    try:
        value = json.loads(raw, parse_constant=lambda token: (_ for _ in ()).throw(ValueError(token)))
    except (json.JSONDecodeError, ValueError) as exc:
        raise argparse.ArgumentTypeError(f"payload must be finite JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise argparse.ArgumentTypeError("payload must be a JSON object")
    return value


def _settings(args: argparse.Namespace) -> Settings:
    return load_settings(args.config)


def _store(settings: Settings) -> SQLiteOutbox:
    store = SQLiteOutbox(settings.database_path)
    store.initialize()
    return store


def cmd_init(args: argparse.Namespace) -> int:
    settings = _settings(args)
    _store(settings)
    print(json.dumps({"database": str(settings.database_path), "status": "initialized"}, sort_keys=True))
    return 0


def cmd_enqueue(args: argparse.Namespace) -> int:
    settings = _settings(args)
    store = _store(settings)
    created = store.enqueue(Delivery(event_id=args.event_id, endpoint=args.endpoint, payload=args.payload))
    print(json.dumps({"event_id": args.event_id, "status": "created" if created else "already_exists"}, sort_keys=True))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    counts = _store(_settings(args)).counts()
    print(json.dumps({"counts": counts}, sort_keys=True))
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    delivery = _store(_settings(args)).get(args.event_id)
    result = {
        "event_id": delivery.event_id,
        "endpoint": redact_url(delivery.endpoint),
        "state": delivery.state.value,
        "attempt_count": delivery.attempt_count,
        "available_at": delivery.available_at.isoformat(),
        "leased_until": delivery.leased_until.isoformat() if delivery.leased_until else None,
        "last_error": delivery.last_error,
        "payload": redact(delivery.payload) if args.include_payload else None,
    }
    print(json.dumps(result, allow_nan=False, sort_keys=True))
    return 0


def cmd_run_once(args: argparse.Namespace) -> int:
    settings = _settings(args)
    metrics = WorkerMetrics()
    service = DeliveryService(
        settings=settings,
        store=_store(settings),
        transport=UrlLibTransport(),
        receipts=JsonlReceiptSink(settings.receipt_path),
        metrics=metrics,
    )
    processed = service.process_once()
    print(json.dumps({"processed": processed, "metrics": vars(metrics.snapshot())}, sort_keys=True))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Durable local webhook outbox")
    parser.add_argument("--config", type=Path, help="TOML configuration file")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="initialize the SQLite store")
    init.set_defaults(func=cmd_init)

    enqueue = commands.add_parser("enqueue", help="enqueue one JSON event")
    enqueue.add_argument("event_id")
    enqueue.add_argument("endpoint")
    enqueue.add_argument("--payload", required=True, type=_load_payload)
    enqueue.set_defaults(func=cmd_enqueue)

    status = commands.add_parser("status", help="show queue state counts")
    status.set_defaults(func=cmd_status)

    inspect = commands.add_parser("inspect", help="show one redacted delivery")
    inspect.add_argument("event_id")
    inspect.add_argument("--include-payload", action="store_true")
    inspect.set_defaults(func=cmd_inspect)

    run_once = commands.add_parser("run-once", help="lease and deliver one configured batch")
    run_once.set_defaults(func=cmd_run_once)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (QueueKeeperError, KeyError, OSError) as exc:
        print(f"queuekeeper error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
