# Original-against-original controls

On 26 December 2026 the runner replayed the 55 recorded suites against
fresh instances of the original API at `49b2bb4e`. Each control covers 2,664
steps with the game clock frozen and a separate random stream per request.

## First control and repairs

The first pass exposed three problems with the lab. Equal skill and XP scores
let Redis break seasonal ties by newly generated player ID. A mining achievement
announcement could arrive before or after the guild contract notification.
A successful guild creation under contention could also leave a duplicate guild
name in the next independent probe, stopping that suite.

We gave the seasonal entrants distinct scores and the second miner the unrelated
achievement in advance. Replay now reports the competing write and reconstructs
the next bank probe's independent starting rows. We recorded `finale` and
`contracts` again, replayed both and both bank suites, and kept the results
for the other 51 suites. The repaired season, contract and missing-bank cases
matched exactly.

That control had 315 field differences across 30 steps. Twelve were bank
conflicts. Nine requests got through and three explorations that previously
succeeded returned 409. Seven simultaneous batches differed in mining, forge
and salvage, exchanging turns for gold, friendship, guild spending and recovery. Nine later
boss reads reflected participant order and damage after concurrent signup.
The later friend block removed an extra friendship created by simultaneous
requests. The empty catalogue named a different missing item.

## Second control

All 55 suites completed in a fresh run, with **2,633 of 2,664 steps matching
exactly** after binding generated IDs and tokens. The strict comparison returned
1 for 535 field differences across 31 steps. All nine new scenarios matched.
There were no fixture errors.

| Where | Steps | Fields | What differed |
| --- | ---: | ---: | --- |
| Four bank writers competing with a request | 17 | 362 | Twelve recorded conflicts became successes. The Arena challenge passed the bank check and committed a match before returning 500. Two successful explorations became conflicts. Two others returned the same 15 skill objects in a different order after the competing writes. |
| Simultaneous HTTP requests | 11 | 160 | The winner changed for repair, salvage, postage, rest and recovery. Both mutual friend requests succeeded. Guild spending reached a different refusal. The Arena rating and roulette message order changed. Both room resolutions committed, spending 100 turns instead of 50. |
| Later observations | 3 | 13 | Blocking removed the extra friendship. The roulette round listed bets in a different order and the Arena notification list followed the other match order. |

The two exploration lists account for 72 field differences. The original reads
skills without an explicit order in `apps/api/src/services/stateUpdateHelpers.ts:156`.
The comparator preserves array order even where a query leaves it open.

[Per-suite totals](summary.json) include exact matches. [Raw differences](original-v-original.jsonl.gz)
contain the second control's JSON lines in lab group order. No differences were
filtered out. A schedule can change both the reply and the accounting, so check
the [recorded rows](../recordings/) before judging a candidate. The deliberately
faulty journey is separate from both controls.

## Reproduce

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm replay > rerun.jsonl
python -B -m online.reference.report --show guild/guild-upgrade-treasury-race
python -B -m online.reference.report --show rooms/concurrent-round-3
python -B -m online.reference.lab --game /path/to/PocketRealm test
```

The negative control verifies the username in a real HTTP response and the HP value
after a separate database write. It returns success only if the two deliberately changed
values are the sole reported differences. The test also checks stable identities from
the initial database and mid-run fixtures, immediate events on connection, socket
replacement and rejection, and a PostgreSQL sequence advanced by a rolled-back insert.
