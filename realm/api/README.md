# Request checks

`routes::find` matches the method and path and extracts the named address fields.
Build a `Call` with those fields, the sender determined by the server, the query and the body.
For the administrator's routes take the role from the stored account, not from the token.
Pass the matched route and the call to `routes::check`. Keep the route alongside a successful `Input`
so that the game knows which operation to run. On failure use the status and `Refusal::body(request_id)`.
Nine routes look at the state before they refuse wrong fields. For them `check` succeeds with `Input::Refused`,
and the game gives that refusal back unless the state refuses earlier. Do not log the input. It can contain
credentials.

The [246 routes](ROUTES.md) have one [table](src/routes.rt). Each row names a [field check](src/heads.rt).
Routes that take the same input can share a check. Direct calls keep the panic guarantee visible to the prover.
The caller still enforces limits and season checks that need a clock or stored state.

## Verification

The proof build ruled out panics during matching, validation and refusal construction.
Test assertions and fixture helpers can panic so that a failed check fails the test.
The [contract](CONTRACT.md) describes which decisions depend on the caller.

The [recording comparison](../checks/api_replay.mjs) checks the methods, paths and guard order, compares the
status and JSON of early refusals, and checks which route and typed input continue. Run it with
`node realm/checks/api_replay.mjs PROBE online/reference/recordings [GAME]`. GAME defaults to the local game
repository under `game/`. Use only disposable fixtures. The probe returns converted values to the comparison
through a private pipe and can include test credentials.
The [report](../../online/base/REPORT.md) describes the boundary checks and deliberate faults.
The [unit tests](src/tests.rt) also inspect parsed values, including nested objects, duplicate keys and numeric conversions.
All 966 early refusals matched in the recorded requests. These checks sample agreement with the original implementation.

Not covered are the HTTP reader, everything that needs stored state or a clock, and whether every request outside
of the recordings gets the original's answer.
