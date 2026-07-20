# QueueKeeper

QueueKeeper is a small, local-first webhook outbox. It accepts JSON events,
persists them in SQLite, leases pending deliveries to a worker, retries
transient failures, writes redacted receipts, and exposes a deterministic CLI.

The project is intentionally dependency-light and operationally explicit. Its
state machine, retry decisions, redaction behavior, and recovery boundaries are
documented and covered by public tests.

## Quick start

```bash
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/pytest -q
.venv/bin/ruff check src tests
.venv/bin/mypy src
```

The CLI and operational workflow are documented as the implementation grows.

## Data boundary

QueueKeeper stores caller-supplied payloads in SQLite and writes redacted
delivery receipts. It does not provide encrypted storage or tenant
authorization; operators must place the database inside an appropriate trust
boundary. Examples and tests use generated identifiers only.

## License

MIT.
