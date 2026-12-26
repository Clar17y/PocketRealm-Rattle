# Reference server acceptance criteria

The source is PocketRealm 49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31.
Only the disposable database, synthetic accounts and local test signing key belong here.
The adapter exercises the original routes through HTTP and Socket.IO. It does not supply game outcomes.

| Invariant | Checks | Evidence |
| --- | --- | --- |
| One clock, independent draws per request | PostgreSQL defaults, Prisma timestamps and JS agree. Interleave two request streams, including seed zero, and check the Rattle generator after each await. | [Clock and stream checks](test-clock.cjs), recorded timestamps and two full replays against the original |
| Correct account and character | Register, duplicate, failed login, login, refresh, logout, revoked tokens, switch character, wrong role and frozen season | Status, JSON, socket recipients and changed rows at each boundary |
| Refusals preserve the original side effects | Test missing or invalid auth separately from malformed inputs and domain checks. Keep writes even on unsuccessful responses. | Per-case before and after values across the whole public schema |
| Record competing updates even when the original loses a write | Simultaneous mail and gift attempts, guild treasury, Arena, boss, expedition and roulette requests in overlapping batches | Ordered replies per sender, ordered events per recipient, one committed row delta per batch. Scheduling differences must remain visible. |
| Replay is independent of the implementation | Recreate prerequisites from fixture rows. Rebind new opaque IDs consistently. Preserve stable IDs, arrays, error codes, balances and timestamps. | Clean journey replay plus intentional answer and row mutations, including missing and extra data |
| Compare equivalent load | 1, 10, 100 and 1,000 authenticated actors on the same workload. Keep setup, warm-up, row scans and compilation outside timed intervals. | Samples, errors, throughput and latency percentiles with environment recorded separately |

## Scenario checks during recording

The following checks must pass before a suite can save its recording. Replay uses
the resulting requests and setup rows without running the scenario code again.

| Suite | Required observation |
| --- | --- |
| [tax](cases/tax.mjs) | Compare each tax with the actual turn debit, treasury credit and both contribution counters, including a spend below the threshold and a stale weekly counter. |
| [questing](cases/questing.mjs) | Each tested daily and weekly quest must show partial credit before completion. Claim a kill reward and verify the token balance and claimed status. |
| [contracts](cases/contracts.mjs) | Two members complete one gathering contract. A further action must leave the reward totals and completion log count unchanged. Check progress for every contract type. |
| [bossfall](cases/bossfall.mjs) | Compare personal rewards and the public view after a kill. Check that a party wipe leaves the boss available and the event active. |
| [conquest](cases/conquest.mjs) | After every room compare member and player tokens separately. Check the final history, guild XP, cooldowns and bestiary for the completed expedition. |
| [brews](cases/brews.mjs) | Follow potion use through effect expiry and an empty stack. Track scroll charges through the last use and compare protected and unprotected forge failures. |
| [escapes](cases/escapes.mjs) | Observe both kinds of escape and a knockout. Meet a wounded opponent again, age the wound and verify full health and removal of the old row. |
| [finale](cases/finale.mjs) | Rank seasonal characters, grant permanent rewards and reconcile each merge result with the character, archive, account view and final season status. |
| [tavern](cases/tavern.mjs) | Link reactions to achievement and discovery announcements. Check a second read and an expired announcement for both a returning and a new listener. |

## Interpreting the controls

Compare each suite's route, status and error code combinations with the previous
generation. Preserve competing requests and turn-bank conflicts even if a different
schedule lets the original succeed. Inspect each replay difference in the
[controls](verification/README.md), including later reads of contested state.

A route count cannot show refusal coverage. Distinguish middleware, validation and reachable
state-dependent errors. Disclose unexercised paths, nondeterministic outcomes and measurement limits.
Compare selected HTTP headers where recorded, live deliveries and committed row changes
through the final suite check. Redis contents and key lifetimes are outside the comparison.
