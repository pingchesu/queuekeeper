# Configuration

QueueKeeper reads `[queuekeeper]` from an optional TOML file. Environment variables override file values using the `QK_` prefix.

| TOML key | Environment | Default | Meaning |
|---|---|---:|---|
| `database_path` | `QK_DATABASE_PATH` | `queuekeeper.db` | SQLite database path |
| `receipt_path` | `QK_RECEIPT_PATH` | `queuekeeper-receipts.jsonl` | Append-only receipt path |
| `max_attempts` | `QK_MAX_ATTEMPTS` | `5` | Total delivery attempt budget |
| `lease_seconds` | `QK_LEASE_SECONDS` | `30` | Worker lease duration |
| `batch_size` | `QK_BATCH_SIZE` | `20` | Maximum rows per run |
| `timeout_seconds` | `QK_TIMEOUT_SECONDS` | `10` | HTTP timeout per attempt |
| `retry_base_seconds` | `QK_RETRY_BASE_SECONDS` | `2` | Exponential retry base |
| `retry_cap_seconds` | `QK_RETRY_CAP_SECONDS` | `300` | Maximum retry delay |

Unknown TOML keys, malformed integers, non-positive limits, and retry caps below the base fail closed. Paths are process-relative unless absolute.
