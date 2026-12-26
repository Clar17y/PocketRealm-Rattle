# Full replay against the original

On 26 December 2026 one replay ran all 55 suites against fresh instances of
PocketRealm `49b2bb4e` in three isolated labs. Each suite ran once with the
same clock and request seeds as the recording. All suites finished.

**2,639 of 2,668 steps matched exactly** after binding generated IDs and
tokens. All steps matched in 46 suites. Strict comparison returned exit 1
for 454 field differences in 29 steps.

[Per-suite totals](summary.json) include the exact matches. The [raw differences](original-v-original.jsonl.gz)
contain every JSON line from this replay in lab group order. No results were
carried over from other runs.

| Source of variation | Steps | Fields |
| --- | ---: | ---: |
| Four competing turn-bank writers | 14 | 196 |
| Simultaneous HTTP requests | 12 | 228 |
| Concurrent guild notifications during one request | 1 | 22 |
| Later reads of contested state | 2 | 8 |
| **Total** | **29** | **454** |

## Turn-bank writers

In `versions`, nine recorded conflicts became successes. Three recorded
successes became conflicts in melee combat, expedition recovery and project
contribution. The Arena challenge passed the bank check and committed a match,
rating changes and a turn debit before returning 500 instead of 409.
Each probe starts from its own [saved state](../README.md#concurrent-state-changes).

In `rooms/concurrent-round-3` the fight completed instead of returning 409.
The later `concurrent-check` showed one more character XP and a cleared site ID.

## Simultaneous requests

* In `baglimits` the other request won the repair and mining races.
  In `craftlimits` the winner changed for a forge sacrifice and both salvage races.
  The two guild project contributions also exchanged outcomes.
* In `recovery` the other request won rest, recovery and outfit repair.
  Both room resolutions committed on replay. The final balance fell to 9,900
  instead of 9,950, a second 50-turn charge.
* In `contention` the 12-turn exchange finished first. All three succeeded
  and the total debit remained 33.
* In `pvp` the defender's current and best ratings ended at 1,017 instead
  of 1,015. The later notification list showed the matches in reverse order.

## Concurrent notifications

`contracts/finish-gathering` is a single request. The original checks both
members' achievements concurrently in `services/guildService.ts:453` under
`apps/api/src`. Each personal unlock can overlap the other member's zone
announcement in `services/achievementService.ts:286`. One recipient saw
the two events in reverse order. Their contents, the HTTP reply and all rows
matched. Replay preserves event order, so both positions appear in the raw data.

## Reproduce

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm replay > rerun.jsonl
python -B -m online.reference.report --show recovery/resolve-twice
python -B -m online.reference.report --show rooms/concurrent-round-3
```

Scheduling can change both replies and accounting. Compare the
[recorded rows](../recordings/) before judging a candidate. The separate [fault test](../README.md#test-the-lab)
checks that a wrong reply and an independent database write are both detected.
