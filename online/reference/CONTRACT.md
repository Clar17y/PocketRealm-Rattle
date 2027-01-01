# Reference server acceptance criteria

The [reference lab](README.md) runs PocketRealm at `49b2bb4e`.
Only the disposable database, synthetic accounts and local test signing key belong here.
The adapter exercises the original routes through HTTP and Socket.IO. It does not supply game outcomes.

| Invariant | Checks | Evidence |
| --- | --- | --- |
| Independent draws | Interleave two requests, one seeded with zero. | [Clock and stream checks](test-clock.cjs) |
| One clock | Compare timestamps. | Recorded times and [one full replay against the original](verification/README.md) |
| Correct account and character | Register, duplicate, failed login, login, refresh, logout, revoked tokens, switch character, wrong role and frozen season | Status, JSON, socket recipients and changed rows at each boundary |
| Refusals preserve the original side effects | Test missing or invalid auth separately from malformed inputs and domain checks. Keep writes even on unsuccessful responses. | Per-case before and after values across the whole public schema |
| Record competing updates even when the original loses a write | Simultaneous mail and gift attempts, guild treasury, Arena, boss, expedition and roulette requests in overlapping batches | Ordered replies per sender, ordered events per recipient, one committed row delta per batch. Scheduling differences must remain visible. |
| Replay is independent of the implementation | Recreate prerequisites from fixture rows. Rebind new opaque IDs consistently. Preserve stable IDs, arrays, error codes, balances and timestamps. | [Journey fault injection](README.md#test-the-lab) and checks for missing and extra data |
| Compare equivalent load | 1, 10, 100 and 1,000 authenticated actors on the same workload. Both servers take turns, each trial in a fresh process on a fresh copy of the same database. Keep setup, warm-up, row scans and compilation outside timed intervals. | Samples, errors, throughput, latency percentiles, CPU time and memory with the server, its SHA-256 or commit, storage and settings in [every result](measurements/README.md#how-much-work-a-server-gets-done) |
| Load with pauses | Both servers get the same players, planned schedule and duration. | [Results](measurements/README.md#how-many-people-a-server-can-bear) |

The stream test draws from JavaScript's `Math.random` after each of five waits per request.
It compares the two sequences with fixed values. PostgreSQL defaults, Prisma timestamps and JavaScript time must agree.

[The measurement guide](measurements/README.md#how-many-people-a-server-can-bear) describes the pauses, the polling and
the limits of `bench --people`. Compare scheduled, answered, late and failed requests.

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
| [tavern](cases/tavern.mjs) | Check achievement and discovery reactions for `b`. A repeat read must return none. After expiry, neither `b` nor the new listener `c` should get a reaction. |
| [guild](cases/guild.mjs) | After disband, use a new guild. Grant 5,000 turns on top of 3,000 and delay Crafting Fortune by 250 ms. Require both successes and a zero balance. Record the upgrade deletion and reset to 3,000 before the final undelayed race. Check the balance against its replies. |
| [expedition](cases/expedition.mjs) | Sign up fighters sequentially before combat. When the wipe reopens recruitment, race two signups, verify both members and abandon the expedition. |
| [recovery](cases/recovery.mjs) | Resolve the same one-room site twice concurrently. Require one 200 and one 500 `INTERNAL_ERROR` and verify that the turn bank fell by exactly 50. |
| [boss](cases/boss.mjs) | The wounded boss must die and the event must end. Check that `rewardsByPlayer` is truthy. Race two signups and cancel a second encounter. Check for an empty active list after each encounter. |
| [combat](cases/combat.mjs) and [forage](cases/forage.mjs) | Remove starter discoveries before testing empty lists. Win with three attack skills and verify a defeat leaves a wounded creature in storage. |
| [rechecks](cases/rechecks.mjs) | Require 409 `OUT_OF_BRACKET` after a rating change, 409 `CONCURRENT_MODIFICATION` after a round advance and 409 `ENCOUNTER_SITE_UNAVAILABLE` after abandonment. |
| [contention](cases/contention.mjs) | All three exchanges must succeed and together spend exactly 33 turns. |
| [rooms](cases/rooms.mjs), [spar](cases/spar.mjs) and [versions](cases/versions.mjs) | Competing writers must cause `TURN_STATE_CHANGED`. Each [missing bank](cases/versions-missing.mjs) must yield 404 `NOT_FOUND`. |
| [membership](cases/membership.mjs), [validation](cases/validation.mjs), [inventory](cases/inventory.mjs) and [shop](cases/shop.mjs) | Check the HTTP status and error code of each refusal, including the distinction between leader and officer permissions. |

## Synthetic states

These are examples of deliberate departures from normal play. To check a suite,
group its `setup` rows by table and changed column. Compare the scenario writes,
shared fixtures, cache entries and concurrent writers with the original handlers.
Responses and their side effects are observations, even when the original itself leaves an inconsistent state.

* The shared accounts skip progression, verification, tutorial and token history.
  Balances, skill and character levels, points, titles, premium access, gear,
  achievements, buffs, ratings and timestamps can be assigned independently.
  This includes the custom point budgets in `conquest` and `escapes`, the
  ranked seasonal characters and reward tiers in `finale`, and the event
  and prior winner in `seasons`. `auth` installs known token hashes.
  `guards` puts a character into an ended season and uses stale identities.
* `friends`, `gifts` and `membership` fill caps with accounts lacking normal
  registration data. The guild fillers have no starter inventory, bank or
  skills. `membership` also stages a pending request beside membership of
  another guild and creates a completed project without contribution history.
  `spar` aligns account and character IDs. Both `spar` and `gifts` keep a
  friendship beside a block that would normally remove it.
* `baglimits`, `craftlimits`, `closed` and `travel` remove the current zone.
  `baglimits` also removes the home town. `combat`, `pvp` and `travel` isolate
  zero HP outside recovery. Actual knockout fixtures use zero HP and a
  recovery cost of one turn per maximum HP. The starting maximum is 104
  (100 base, five per vitality point at zero vitality, four from the buckler).
  The Arena race resets both attackers to one HP and clears recovery costs.
  Guild XP measures progress **within** a level. The original subtracts each
  level's cost, so a new level can start at zero XP. The last `guild` batch
  removes an active upgrade before its normal expiry to repeat the purchase.
* `inventory` and `craftlimits` stack non-stackable swords. `craftlimits`
  uses an unknown recipe skill and a missing material. `baglimits` adds
  slotless armour, a weapon with an unknown skill, an inert potion and ore
  with a missing or non-stackable template. `catalog` hides a reward template,
  moves a mob across seasons and breaks material references. `loot` forces
  a guaranteed drop. Capacity tests directly fill or overfill bags.
* `quests` and `baglimits` exhaust the reroll pools. `questing` and `contracts`
  use custom rotations, targets and rewards. `casino` supplies simultaneous
  settled rounds. `closed` advances a round, holds a resolution lock and
  supplies a malformed loot session. `tax` ages one contribution counter
  and `tavern` ages an announcement.
* Encounter fixtures include hand-built sites, room lists and activity locks
  without a complete discovery or combat history. `pvp` uses an empty town
  site, `player` a stale site in another zone and `combat` legacy fight logs.
  `rooms` deletes a site or bank during combat. `boss` and `bossfall` wound
  a boss and make a round due. `bossfall` also skips intervening rounds.
  `conquest` leaves each generated enemy at one HP.
* `expedition` supplies a missing shop template, stages knockouts and moves
  a room cursor beyond the last room. `admin` and `expedition` use abbreviated
  cooldown histories. `admin` adds empty and roaming-only mob families,
  omits recruiting room details, disables potion stacking and seeds latency data.
  `interruptions` uses a retired theme after a wipe and an unreadable session.
* `outside` stores one purchase that an administrator granted. Its keys for push
  messages are no real keys, nothing is ever sent.
* The suites `pay-*`, `push-*` and `discord-*` run with invented keys against stand-ins. Payments, browsers and
  people of Discord exist only there. The keys of a browser come from its name, so that everybody can read its messages.
* `ranks` stores a mini-boss and an elite in the first two slots of a room.
  The `start-room` and `auto-resolve` replies list the two ordinary enemies first, then the elite and the mini-boss.
  The suite also sets a Dryad's evasion to 1,000 and gives her 35 of 36 HP. A fresh Dryad has 45 HP.
* The random walks assign levels, points, gear, balances, guilds and old times at the start.
  Between their steps they heal or hurt, move and pay players without play, end waiting times,
  weaken bosses and the enemies of expeditions and give guild members another rank.
  `walk-fights-5`, `walk-trade-2` and `walk-odd-6` give a Field Mouse a guaranteed drop.
  `walk-guild-26` writes the fighters of a boss again before each round and spreads the times of
  signing up for an expedition, so that both servers see them in one order. `walk-fights-1` and
  `found-fights` add accounts with player IDs. Only `walk-fights-1` links its players to the new accounts.
  `found-roads` and `found-fights` leave two players a single skill each, so that no reply lists rows in an order
  that chance decides.
* `rechecks` installs a retired project and changes a rating or round under
  a lock without playing the intervening match or round. `versions`, `rooms`
  and `spar` advance fractional regeneration with competing writers.
  `versions-missing` and `stale` remove banks. `stale` also uses missing
  players and accounts. `missing` hides starter data and `unseeded` uses
  a bare character without a catalogue.

## Interpreting the replay

Check each suite's route, status and error code combinations against the recordings.
Inspect the [full replay](verification/README.md) for competing requests,
turn-bank conflicts and later reads of contested state. Apply the
[observation limits](README.md#observation-limits) when interpreting a match.

Use the [refusal audit](REFUSALS.md) to distinguish middleware, validation and
state-dependent errors. Report untested paths and outcomes that vary between runs.
