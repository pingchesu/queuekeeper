# Operations

## Bootstrap

```bash
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
.venv/bin/queuekeeper --config examples/queuekeeper.toml init
```

## Enqueue and inspect

```bash
.venv/bin/queuekeeper --config examples/queuekeeper.toml enqueue sample-1 \
  https://example.invalid/webhook \
  --payload '{"kind":"sample","count":1}'
.venv/bin/queuekeeper --config examples/queuekeeper.toml status
.venv/bin/queuekeeper --config examples/queuekeeper.toml inspect sample-1
```

`inspect` omits payloads by default and strips endpoint userinfo, query, and fragment. `--include-payload` applies recursive key-based redaction.

## Worker

`run-once` leases at most `batch_size` ready rows, delivers them, writes outcomes, and exits. Use an external scheduler or service manager for repetition. This keeps lifecycle and restart behavior observable.

```bash
.venv/bin/queuekeeper --config examples/queuekeeper.toml run-once
```

Exit code `0` means the batch loop completed, not that every webhook succeeded. Inspect queue counts and receipts to distinguish delivered, pending retry, and dead rows.

## Recovery

- Re-running `init` is idempotent.
- Expired leases are reclaimed automatically.
- Back up the SQLite database before schema changes.
- Receipt loss does not change durable queue state; database loss cannot be reconstructed from receipts.
- If a new release cannot open the schema, roll back the binary before modifying the database.
