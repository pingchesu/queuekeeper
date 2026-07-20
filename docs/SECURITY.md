# Security model

QueueKeeper is deliberately credential-agnostic. It accepts webhook endpoints and JSON payloads but does not manage authentication tokens.

## Data handling

- Event payloads are stored in SQLite. Treat the database as sensitive if callers enqueue sensitive content.
- Receipts recursively redact keys that look like credentials and remove endpoint userinfo, query, and fragment.
- Receipt files are created with mode `0600`.
- Operator inspection excludes payloads unless explicitly requested.
- Errors are whitespace-normalized, bounded, and redact common `key=value` credentials.

## Network boundary

Only `run-once` performs outbound HTTP. It uses the endpoint stored with the event and does not follow a separate discovery service. Deployments that require SSRF controls must enforce an egress policy outside the process; the current library validates only absolute HTTP(S) URLs.

## Non-goals

QueueKeeper does not provide tenant authorization, encrypted storage, webhook signing, DNS pinning, certificate pinning, or a network daemon. Do not claim those controls from successful unit tests.
