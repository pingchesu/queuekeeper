# Contributing

QueueKeeper is intentionally small, but changes must preserve its public state,
configuration, CLI, durability, and redaction contracts.

## Local setup

```bash
python3.11 -m venv .venv
.venv/bin/pip install -e '.[dev]'
make verify
make package-smoke
```

## Change expectations

- Add a regression test for observable behavior changes.
- Keep runtime code on the Python standard library unless a dependency decision is documented.
- Preserve deterministic JSON and stable CLI output.
- Treat SQLite and receipt files as sensitive operator data.
- Update architecture, configuration, operations, and security documentation when their contracts change.

Pull requests should describe the user-visible outcome, compatibility impact,
failure and rollback behavior, and the exact verification commands run.
