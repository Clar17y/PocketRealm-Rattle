# Server entry

Admission verifies JWTs and applies route guards in declaration order before validating fields.
An authenticated visit schedules a separate best-effort activity update at most once a minute per player.
A failed update clears its reservation. A season read resumes at the next guard without blocking the door.
The production seed comes from system randomness. Only standstill uses the request ID and fixed clock.

Liveness is independent of the database. Readiness requires a connected worker and a recent database response.
Draining takes precedence over readiness. The full health view stays informational.
Missing schema prerequisites prevent startup. Only the reference fixture may initialize the private schema.

The current transport supplies no client address, custom header output or socket event sink.
Route counters temporarily use the player ID or a common anonymous bucket. The door integration must
supply IP limits, CORS and HTML content type. The first two routes emit no live messages.

## Health replay with the baseline door

The six responses across degraded and draining differ in three headers each.
The door omits Access-Control-Allow-Credentials (true) and Vary (Origin, Accept-Encoding),
and adds Cache-Control (no-store). The reference adapter starts one healthy candidate for both suites.
It neither disconnects its database nor marks it as draining.

| Suite | Request | Recorded | Healthy candidate |
| --- | --- | --- | --- |
| degraded | GET /health/ready | 503 error | 200 ok |
| degraded | GET /health | 200 degraded | 200 ok |
| draining | GET /health/ready | 503 shutting_down | 200 ok |

These account for two status and three body differences in addition to the 18 header differences.
The probes trial sets each precondition separately.
