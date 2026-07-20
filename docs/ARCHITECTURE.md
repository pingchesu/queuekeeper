# Architecture

QueueKeeper has five explicit boundaries:

1. **Contract** — `models.py` validates identifiers, endpoints, timestamps, and finite JSON payloads.
2. **Durability** — `store.py` owns SQLite schema/versioning and atomic queue state transitions.
3. **Delivery** — `transport.py` performs HTTP I/O; `retry.py` classifies responses and computes deterministic backoff.
4. **Orchestration** — `service.py` leases a bounded batch and coordinates transport, state, metrics, and receipts.
5. **Operator surface** — `cli.py` provides deterministic initialization, enqueue, status, inspect, and one-shot worker commands.

## State machine

```text
pending -> leased -> delivered
                 -> pending (retry)
                 -> dead
leased --lease expiry--> leased by a later worker
```

Every outcome transition requires the row to be leased. Attempts increment only when an outcome is recorded. An expired lease may be reclaimed without counting a failed attempt because no outcome was observed.

## Durability assumptions

- SQLite is the single durable source of queue state.
- Event IDs are idempotency keys. Reusing an ID with different endpoint/payload is a conflict.
- Receipt JSONL is append-only diagnostic evidence, not the authority for queue state.
- One process may run several one-shot workers; SQLite `BEGIN IMMEDIATE` serializes lease selection.
- Wall-clock inputs are timezone-aware UTC timestamps at persistence boundaries.

## Compatibility

Schema version `1` is stored in `schema_meta`. A newer/older unknown schema fails closed rather than silently opening incompatible state. Migration work must preserve event IDs and delivery state.
