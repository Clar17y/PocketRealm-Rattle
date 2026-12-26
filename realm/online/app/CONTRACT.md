# Server entry

The door owns client addresses, HTTP limits, upgrades, polling and WebSocket frames. A route
checks its guards in order and validates fields last. Season and administrator reads resume at the next guard.
Administrator routes check the account role on every request. A missing account or a revoked
role returns 403. A failed role lookup returns 500. A token alone cannot grant this access.
For the nine routes marked in the route table the part sees a refusal of the fields as `Input::Refused`
and answers after it has looked at the state. If no part takes such a request, the refusal is the answer.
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
Cleanup removes receipts older than an hour, 10,000 in each second until none is left. It needs the
index on `made`. The other slots are empty pending rounds. Standstill disables this timer.

## One line for each failure

Each answer from 500 on and each failed action in the background writes one line to stderr:
time, request ID, method, pattern of the route, status, code, SQLSTATE or a word of the worker,
and the first 120 characters of the last statement. `-` means unknown. Actions in the background
have the method `background` and their name as the pattern, refusals of the door `door` and the cause.
No line has a path, a header, a body, a message or a value. The write blocks if nobody reads stderr.

    2026-12-26T21:00:00.000Z 49b2bb4e-... GET /api/v1/turns 500 INTERNAL_ERROR 42703 SELECT t.current_turns, ...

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
