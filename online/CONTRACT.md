# Online storage and readiness

Use the [original server's contracts](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src)
and the existing Rattle [turn bank](../bank/CONTRACT.md) and [account rules](../realm/accounts/CONTRACT.md).
Exercise them on a real PostgreSQL 16 schema and real Redis 7 keys. Preserve the local
game, every existing campaign and the original checkout. The test tools run only on
synthetic accounts. No measured time here represents player latency.

## What must hold

| Invariant | Cases to check | Evidence to require |
| --- | --- | --- |
| All writes stay in the lab | Missing source, nonlocal Docker, partial startup, failure during checks, normal completion | Refuse before use or remove only owned disposable containers. No exposed ports, persistent data or host mounts. |
| Original relational structure | Pinned Git objects, empty database, wrong database, second bootstrap, changed catalog | Check the real migrated catalog. Prove the guard and a drift check can fail. |
| Updates require a matching turn-bank snapshot | Race spends of 7 and 7, then 7 and 2, from 9. Change just the fraction or timestamp. Restore all fields with a same-millisecond refund. | Match the player, previous balance, fractional progress and regeneration time in SQL. On a conflict read and plan again, with three attempts in total. Check the receipts and final rows. |
| Acknowledgement follows commit | Failed transaction, successful commit with a discarded reply and exhausted conflicts | Roll back changes together on error. Only confirmed conflicts may retry. For an uncertain commit, reconcile instead of repeating the action. |
| Unrelated players can progress | Hold one player's row lock while another player updates | Check that a competing writer meets a bounded lock timeout on that row and that an independent writer can commit. |
| One Redis window per account | Simultaneous failures, fourth and fifth failure, expiry, replacement client, explicit reset, unavailable store and malformed state | Check real counts, expiry and independent keys. A missing key is distinct from an error. An unconfirmed increment must never be repeated automatically. |
| Readiness tracks both dependencies | Up, PostgreSQL unavailable, Redis unavailable, both unavailable, recovery, drain | Compare the three health decisions with the [HTTP contract](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/health.ts). Liveness and draining readiness must never start dependency calls. |

The verified functions cover the decisions in [the native contract](policy/CONTRACT.md).
The external checks cover actual service replies, serialization, races and the
test driver's wiring. They do not prove the database, client libraries, network,
deployment or HTTP server correct. Real game storage, public access and the
gameplay rules are outside this change.
