# Reference server acceptance criteria

The source is PocketRealm 49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31.
Only the disposable database, synthetic accounts and local test signing key belong here.
The adapter exercises the original routes through HTTP and Socket.IO. It does not supply game outcomes.

| Invariant | Planned checks | Evidence |
| --- | --- | --- |
| One clock, independent draws per request | PostgreSQL defaults, Prisma timestamps and JS agree. Repeat a journey with the same request IDs. Concurrent requests have separate streams. | Clock assertions, recorded timestamps and clean second replay |
| Correct account and character | Register, duplicate, failed login, login, refresh, logout, revoked tokens, switch character, wrong role and frozen season | Status, JSON, socket recipients and changed rows at each boundary |
| Refusals preserve the original side effects | Test missing or invalid auth separately from malformed inputs and domain checks. Keep writes even on unsuccessful responses. | Per-case before and after values across the whole public schema |
| Record competing updates even when the original loses a write | Simultaneous mail and gift attempts, guild treasury, Arena, boss, expedition and roulette requests in overlapping batches | Ordered replies per sender, ordered events per recipient, one committed row delta per batch. Scheduling differences must remain visible. |
| Replay is independent of the implementation | Recreate prerequisites from fixture rows. Rebind new opaque IDs consistently. Preserve stable IDs, arrays, error codes, balances and timestamps. | Clean journey replay plus intentional answer and row mutations, including missing and extra data |
| Compare equivalent load | 1, 10, 100 and 1,000 authenticated actors on the same workload. Keep setup, warm-up, row scans and compilation outside timed intervals. | Samples, errors, throughput and latency percentiles with environment recorded separately |

A route count cannot show refusal coverage. Distinguish middleware, validation and reachable
state-dependent errors. Disclose unexercised paths, nondeterministic outcomes and measurement limits.
