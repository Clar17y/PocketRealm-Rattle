# Online health service and loopback probe

Native Rattle health controller (`//online/health:health_service`) and test-only
loopback HTTP harness (`//online/health/probe:probe`) matching the PocketRealm
`/health/live`, `/health/ready`, and `/health` routes.

## Authority and reuse

- Route-to-decision logic delegates to `//online/policy:online_policy` (`check`
  and `health`).
- HTTP parsing and responses in `probe` reuse `//realm/http:localhttp`
  unchanged, including strict `127.0.0.1:<port>` `Host` validation and bounded
  read/write deadlines.
- Dependency I/O is caller-injected via `DependencyChecks` (`check_postgres`,
  `check_redis`). No database wire protocols, credentials, or third-party
  clients live in this package.

## Controller contract (`//online/health:health_service`)

| Route | Draining | Probes run | Both up | Either down or timed out |
| --- | --- | --- | --- | --- |
| `GET /health/live` | either | no | `200 {"status":"ok"}` | `200 {"status":"ok"}` |
| `GET /health/ready` | yes | no | `503 {"status":"shutting_down"}` | `503 {"status":"shutting_down"}` |
| `GET /health/ready` | no | yes | `200 {"status":"ok"}` | `503 {"status":"error"}` |
| `GET /health` | either | yes | `200 {"status":"ok"}` | `200 {"status":"degraded"}` |

Bodies contain only `{"status":"..."}` with no diagnostic details.

Invariants:
- **Sticky draining and shutdown race**: `mark_draining()` is permanent.
  `/health/ready` never starts probes once draining, and re-checks draining
  while waiting and before finalizing so a drain racing an in-flight probe
  still yields `503 {"status":"shutting_down"}`. `/health` always returns `200`
  and still probes while draining.
- **Per-dependency single-flight coalescing**: PostgreSQL and Redis each have
  one dedicated worker thread and an independent active-flight slot. Concurrent
  callers join an in-flight probe for that dependency instead of starting
  duplicates. Completing a flight clears the slot atomically; there is no
  post-flight caching, so subsequent requests start fresh probes concurrently.
- **Bounded deadline and shared slow probes**: The combined readiness or
  snapshot wait is bounded to `DEFAULT_PROBE_TIMEOUT_SECS` (2 seconds). If a caller
  times out, unresolved dependencies count as down for that caller while the
  active raw probe remains shared with new callers until it finishes.
- **Lock and responsiveness discipline**: Shared coordination locks are held
  only for short in-memory state transitions, never over I/O. `/health/live`
  never waits on dependency probes or probe locks. No per-request probe threads
  are spawned.

## Test-only HTTP probe (`//online/health/probe:probe`)

- **Invocation**: `probe <pg-test-port> <redis-test-port>` (exactly two
  nonzero decimal TCP ports). Both dependency fixtures are contacted only on
  `127.0.0.1`.
- **Raw fixture protocol**: Each raw probe opens one `TcpStream` to
  `127.0.0.1:<port>`, performs no writes, and reads one ASCII byte with an 8s
  timeout (longer than the 2s policy deadline). `'1'` means healthy; `'0'`,
  EOF, timeout, or any I/O error means down.
- **Loopback listener and control**: Binds `127.0.0.1:0`, prints
  `PORT\t<port>\n` once to stdout with explicit flush. Reads stdin lines; on
  `DRAIN\n`, marks the service draining and flushes `DRAINING\n` to stdout. No
  HTTP drain route and no extra stdout. The listener exits on control pipe EOF.
- **Bounded HTTP handling**: Fixed worker pool (24 workers, bounded queue)
  serving >=8 simultaneous connections without per-request thread spawning.
  Query parameters do not affect routing. Unmatched paths and methods return
  `404` when the request passes the local HTTP parser. Malformed requests and
  foreign hosts are refused earlier. The listener exposes no gameplay routes.

## Scope of verification

- `online_policy` proves the pure route/draining/status matrix.
- `//online/health:health_service_test` exercises liveness, degraded states,
  draining and drain-during-probe races, concurrent coalescing, per-dependency
  independence, timeout sharing, recovery, and liveness under stuck probes.
- Real Docker PostgreSQL/Redis fixtures, end-to-end HTTP matrix, and process
  lifecycle are tested by the parent harness.
