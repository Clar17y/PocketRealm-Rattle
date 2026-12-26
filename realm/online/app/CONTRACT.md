# Server entry

The door owns client addresses, HTTP limits, upgrades, polling and WebSocket frames. A route
checks its guards in order and validates fields last. A season read resumes at the next guard.
An authenticated visit schedules a separate activity update at most once a minute per player.
A failed update clears its reservation. The production seed comes from system randomness.
Only standstill uses the request ID as seed and a fixed clock for the door and actions.

Two workers prepare at most 32 outstanding password jobs. They release their connections before
bcrypt and submit results back to the door. Admission to the board includes time already spent
preparing. Overload gets a busy answer.

A committed action queues its answer and live batch before releasing the board keys. The bridge
handles upgrades, heartbeats and session revocation. Membership reads and chat commands run on
the board. A zone or guild publication checks current membership before delivery. Later batches
wait for that read. Failed reads give no permission to see scoped messages. Delivery is best effort.
The send cooldown is two seconds for world and one second for each other channel type.
The temporary chat action lives in the application until the people part exports its action.

Production has one periodic thread. Due seconds cover boss and expedition rounds and roulette,
minutes cover spawns, hours cover cleanup. A skipped interval produces one scan per slot.
The slots are empty pending rounds. Standstill disables this timer.

## Health and startup

Startup checks the private schema and the generated game table descriptions before listening.
Only the reference fixture can initialize the private schema. Liveness is independent of the database.
Readiness requires a connected worker and a recent database response. Draining takes precedence.
The full health view stays informational.

The replay adapter runs a healthy candidate for both fault suites. The probes trial sets each
precondition separately. These three responses account for two status and three body differences.

| Suite | Request | Recorded | Healthy candidate |
| --- | --- | --- | --- |
| degraded | GET /health/ready | 503 error | 200 ok |
| degraded | GET /health | 200 degraded | 200 ok |
| draining | GET /health/ready | 503 shutting_down | 200 ok |
