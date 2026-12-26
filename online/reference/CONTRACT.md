# Reference server acceptance criteria

The [reference lab](README.md) runs PocketRealm at `49b2bb4e`.
Only the disposable database, synthetic accounts and local test signing key belong here.
The adapter exercises the original routes through HTTP and Socket.IO. It does not supply game outcomes.

| Invariant | Checks | Evidence |
| --- | --- | --- |
| One clock, independent draws per request | PostgreSQL defaults, Prisma timestamps and JS agree. Interleave two request streams, including seed zero, and check the Rattle generator after each await. | [Clock and stream checks](test-clock.cjs), recorded timestamps and [one full replay against the original](verification/README.md) |
| Correct account and character | Register, duplicate, failed login, login, refresh, logout, revoked tokens, switch character, wrong role and frozen season | Status, JSON, socket recipients and changed rows at each boundary |
| Refusals preserve the original side effects | Test missing or invalid auth separately from malformed inputs and domain checks. Keep writes even on unsuccessful responses. | Per-case before and after values across the whole public schema |
| Record competing updates even when the original loses a write | Simultaneous mail and gift attempts, guild treasury, Arena, boss, expedition and roulette requests in overlapping batches | Ordered replies per sender, ordered events per recipient, one committed row delta per batch. Scheduling differences must remain visible. |
| Replay is independent of the implementation | Recreate prerequisites from fixture rows. Rebind new opaque IDs consistently. Preserve stable IDs, arrays, error codes, balances and timestamps. | [Journey fault injection](README.md#test-the-lab) and checks for missing and extra data |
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
| [guild](cases/guild.mjs) | A grant of 5,000 turns raises the treasury from 3,000 to 8,000. An accepted Crafting Fortune upgrade spends the entire balance. An insufficient treasury refusal leaves all 8,000. |
| [boss](cases/boss.mjs) | The final round kills a wounded boss, grants loot, closes the event and removes the boss from the active list. Cancel a separate encounter for expiry. |
| [combat](cases/combat.mjs) and [forage](cases/forage.mjs) | Remove starter discoveries before testing empty lists. Win with three attack skills and verify a defeat leaves a wounded creature in storage. |
| [contention](cases/contention.mjs) | All three exchanges must succeed and together spend exactly 33 turns. |
| [rooms](cases/rooms.mjs), [spar](cases/spar.mjs) and [versions](cases/versions.mjs) | Competing writers must cause `TURN_STATE_CHANGED`. Each [missing bank](cases/versions-missing.mjs) must yield 404 `NOT_FOUND`. |
| [membership](cases/membership.mjs), [validation](cases/validation.mjs), [inventory](cases/inventory.mjs) and [shop](cases/shop.mjs) | Check the HTTP status and error code of each refusal, including the distinction between leader and officer permissions. |

## Synthetic states

The following setups deliberately exercise defensive branches or shorten progression.
They do not demonstrate that ordinary play can create these states.

* `spar` aligns player and account IDs and keeps an accepted friendship beside a block.
  A normal block removes the friendship. `membership` uses filler accounts for the guild limit.
* `inventory` and `craftlimits` stack non-stackable swords. `craftlimits` also supplies an
  unknown recipe skill and a missing material. `catalog` hides a reward template,
  links a mob across seasons and breaks material references.
* `quests` and `baglimits` fill every reroll option. `questing` and `contracts`
  set custom targets and rewards to test partial progress and completion.
* `boss`, `bossfall` and `conquest` wound enemies before resolution. `expedition` adds
  the missing shop template and moves a room cursor past the end. `admin` and
  `expedition` use abbreviated historical rows to exercise cooldowns. The admin
  bot tests omit recruiting room details and temporarily disable potion stacking.
* `rechecks` uses a retired project and advances a round under a lock.
  `interruptions` uses a retired expedition theme and an unreadable session.
  `closed` supplies a malformed loot session. `rooms` removes a site or bank during combat.
* `versions-missing`, `stale`, `missing` and `unseeded` exercise absent data,
  stale identities or an empty catalogue. `guards` adds an ended season.

## Interpreting the replay

Check each suite's route, status and error code combinations against the recordings.
Inspect the [full replay](verification/README.md) for competing requests,
turn-bank conflicts and later reads of contested state. Apply the
[observation limits](README.md#observation-limits) when interpreting a match.

Use the [refusal audit](REFUSALS.md) to distinguish middleware, validation and
state-dependent errors. Report untested paths and outcomes that vary between runs.
