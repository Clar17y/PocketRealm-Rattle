# Conditional turn-bank transaction coordinator, v1

`//online/turns:turn_service` owns the bounded read-project-CAS retry loop for
one spend or refund against one caller-scoped player's turn bank. It composes
the verified kernels [`bank::project`](../../bank/CONTRACT.md) and
[`online_policy::write_action`](../policy/CONTRACT.md) over an injected
storage adapter without changing gameplay rules.

## Boundary and inputs

The caller binds the player identity inside its `Store` implementation; this
crate holds no cross-player or process-global state. A `Request` fixes `tier`,
`refund`, `amount`, and `now_ms` once for the entire operation across retries.

| Field | Valid range | Rejection before I/O |
|---|---|---|
| `tier` | `0` free, `1` Champion | Any other value returns `Invalid` with 0 reads and 0 writes |
| `refund` | `0` spend, `1` refund | Any other value returns `Invalid` with 0 reads and 0 writes |
| `amount` | `1..=95042` | `0` or `> 95042` returns `Invalid` with 0 reads and 0 writes |
| `now_ms` | `u64` epoch milliseconds | Fixed once; compared against each read snapshot |

## Snapshot validation and projection

Each attempt reads one `Snapshot { balance, carry, seen_ms }` (or `Missing`,
`Failed`, or `Invalid`) from the injected `Store`. Before calling
`bank::project(tier, refund, amount, 1, balance, carry, elapsed, 1)`, the
coordinator checks:

- `balance <= 95_041`
- `carry <= 99`
- `seen_ms <= now_ms` (no backward clock)
- `now_ms - seen_ms <= 31_536_000_999`

Missing, failed, or out-of-range snapshots never issue a write and terminate
immediately (`Missing`, `Failed`, or `Invalid`). If `bank::project` returns
code `3`, the coordinator returns `Insufficient` without writing.

## Conditional write and retry rules

On a valid tentative projection (`step.code == 0`), the coordinator calls
`Store::compare_and_swap` with the exact read `Snapshot` and the projected
`NextState { balance: step.balance, progress: step.progress, now_ms }`.

Every storage write outcome is classified solely through
`online_policy::write_action(attempt, outcome)` for `attempt` in `1..=3`:

- `Committed` -> `SAVED` -> return `Outcome::Saved(Receipt)` (only path that returns a receipt).
- `Conflict` -> `RETRY` on attempts 1 and 2 (re-read and re-plan with fixed `tier` and `now_ms`), `EXHAUSTED` on attempt 3 -> `Outcome::Exhausted`.
- `Failed` -> `WRITE_FAILED` -> `Outcome::Failed` (never retried).
- `Unknown` or `Unrecognized` -> mapped fail-closed to `online_policy::UNKNOWN` -> `RECONCILE` -> `Outcome::Reconcile` (never retried, no receipt).

## Interactive probe (`//online/turns/probe:probe`)

Test-only adapter over stdin/stdout executing one operation per process. Every
field is delimited by one ASCII tab (`\t`) and terminated by `\n`, flushed
immediately after each output line.

- Input 1: `RUN\t<tier>\t<refund>\t<amount>\t<now_ms>`
- Probe -> caller: `READ`
- Caller -> probe: `ROW\t<balance>\t<carry>\t<seen_ms>` | `MISSING` | `FAILED`
- Probe -> caller: `CAS\t<balance>\t<carry>\t<seen_ms>\t<next_balance>\t<next_carry>\t<now_ms>`
- Caller -> probe: `COMMITTED` | `CONFLICT` | `FAILED` | `UNKNOWN`
- Final output: `DONE\tsaved\t<previous>\t<balance>\t<progress>\t<reported>\t<wait_ms|null>`
  or `DONE\t<insufficient|invalid|missing|exhausted|failed|reconcile>`

Malformed `RUN` or `READ` replies never trigger a `CAS` write. Any malformed,
unrecognized, or EOF reply after `CAS` fails closed as `Unrecognized` and
terminates with `DONE\treconcile`.

## Assumptions and limitations

The original [conditional update](../postgres/turn_bank.sql) compares current
values. Those values can recur. Starting at nine turns, spend one and refund one
at the same millisecond. The original snapshot now matches again. A refund at
the cap can also leave the entire row unchanged. The integration test preserves
both behaviors for comparison. A matching row cannot establish whether a
particular request committed. Safe automatic replay after a lost response would
require a durable request identity and result recorded in the same transaction.

- The caller owns database connectivity, SQL predicate matching, transaction
  commit/rollback verification, player scoping, entitlement lookup (`tier`),
  clock sampling (`now_ms`), and post-`Reconcile` recovery.
- This crate is written in `#![dialect(Rust)]` and enforces all preconditions
  of `bank::project` and `online_policy::write_action` before calling them; it
  adds no new formal axioms or gameplay rules.
- It cannot prove database isolation, durability, clock accuracy, or that an
  adapter honestly reported `COMMITTED` vs `CONFLICT` vs `FAILED`.
