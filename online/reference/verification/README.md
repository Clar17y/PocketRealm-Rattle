# Full replay against the original

On 26 December 2026 the comparison code at `62beef70` replayed all 55 suites
against PocketRealm `49b2bb4e` in three isolated labs. Each suite ran once.
The original matched **2,650 of 2,685 steps** after binding generated IDs
and tokens. All steps matched in 43 suites. Strict comparison returned exit 1
for **477 field differences in 35 steps**.

The [per-suite totals](summary.json) and [raw differences](original-v-original.jsonl.gz)
come from that run alone. The compressed file preserves every JSON line in
lab group order. These counts describe one schedule. Earlier controls on
the previous 2,668-step recordings matched 2,639 and 2,633 steps. The new
set includes two ordered boss signups, a delayed treasury upgrade and 14
additional turn-bank attempts.

| Source of variation | Steps | Fields |
| --- | ---: | ---: |
| Competing turn-bank writers and their retries | 19 | 271 |
| Simultaneous HTTP requests | 11 | 169 |
| Later reads of contested state | 3 | 14 |
| Concurrent guild notifications | 1 | 22 |
| Parallel catalogue lookups | 1 | 1 |
| **Total** | **35** | **477** |

## Turn-bank writers

In `versions`, 13 recorded successes became 409 conflicts. Three conflicts
became successes in batch salvage, item repair and Arena scouting. Two other
steps still returned 200 but gained a chat message and an activity row each.
The first successful craft and journey announced Dedicated and Wanderer.
On replay the first attempts failed, moving both announcements to the retries.
The probes [restore PostgreSQL rows](../README.md#concurrent-state-changes)
between attempts. The original's per-player, per-event Redis cooldown persists
within the suite (`apps/api/src/services/chatActivityService.ts:151-183`).

In `rooms/concurrent-round-3` the fight completed instead of returning 409.
The subsequent profile showed one more character XP and a cleared site ID.

## Simultaneous requests

* The winner switched for potion use and single-item repair in `baglimits`,
  the reroll sacrifice in `craftlimits`, the final postage payment in `friends`
  and the guild project contribution. Both treasury grant batches matched,
  including the delayed upgrade that spent all 8,000 turns.
* In `recovery` the winner changed for rest, knockout recovery and outfit repair.
  The repaired item's current and maximum durability were 36 instead of 35.
  Double room resolution matched this time.
* In `contention` the 12-turn exchange finished first. All three exchanges
  succeeded and the total debit remained 33.
* The two roulette bets appeared in reverse order in the live messages and
  the following round read. In `pvp` the defender's current and best ratings
  ended at 1,017 instead of 1,015. The notification list reversed the matches.
  Those two reads and the `rooms` profile account for the three later steps.

### Boss signup order

The `boss` suite matched in full. An earlier control reversed the two concurrent
signups before a one-HP kill. The participant order, killer and rewards changed
**nine later steps and 157 fields**, including 109 fields at round resolution.
The original [reads the participants without an explicit sort](../FINDINGS.md#concurrency).
The refreshed suite signs up the fighters sequentially for the kill and keeps
`boss-signup-concurrent-ab` on a separate encounter cancelled before combat.

## Concurrent notifications

In `contracts/finish-gathering` one recipient saw a zone announcement and a
personal achievement unlock in reverse order. All 22 differing fields matched
at the opposite positions. The reply and database changes matched. The original
checks both members concurrently in `apps/api/src/services/guildService.ts:453`.

## Parallel catalogue lookups

The only change in `unseeded/vex-no-catalogue` was the missing item named
in the error message. Spirit Essence replaced Alpha Wolf Fang. The catalogue
is empty and the first parallel lookup to fail supplies the name.

## Reproduce

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm replay > rerun.jsonl
python -B -m online.reference.report --show recovery/resolve-twice
python -B -m online.reference.report --show rooms/concurrent-round-3
```

Inspect the [recorded rows](../recordings/) along with replies and live messages.
The separate [fault test](../README.md#test-the-lab) checks the rejected fixture,
a wrong reply and an independent database write.
