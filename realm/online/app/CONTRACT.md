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
