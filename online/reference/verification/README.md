# Full replay against the original

On 26 December 2026 the comparison code at `0f13c3f9` replayed all 55 suites
against PocketRealm `49b2bb4e` on Alpine with musl. The run used three isolated
labs. Each suite ran once.
The original matched **2,648 of 2,684 steps** after binding generated IDs
and tokens. All steps matched in 46 suites. Strict comparison returned exit 1
for **531 field differences in 36 steps**.

The [per-suite totals](summary.json) and [raw differences](original-v-original.jsonl.gz)
come from that run alone. The compressed file preserves every JSON line in
lab group order. These counts describe one schedule. Two earlier controls
on the previous cases matched 2,639 and 2,633 of 2,668 steps. Since the
2,685-step run at `e38dde0c`, the expedition suite gained three steps and
the turn-bank probes needed four fewer attempts.

Since `cbffd3e1` replay compares table snapshots taken before the first sockets
connect and before the first step. In another run of the same 55 suites,
the snapshots showed no net row changes in any suite. That run
matched 2,656 of 2,684 steps, 48 suites completely. Its output is not published
here. The other 28 steps are 16 in `versions`, four in `recovery`, three in
`baglimits`, two in `craftlimits` and one each in `guild`, `friends` and
`contention`. In `friends` the other of two letters got the last postage. In
`contention` three simultaneous exchanges of turns for gold took effect in
another order.

On 27 December 2026 the suite `outside` was recorded for eight addresses of Discord,
payments and push messages, with all three switched off. `guards` gained 21 steps for
the same addresses, its other 799 steps came out the same as before apart from generated
IDs. The original then matched all 860 steps of these two suites in one replay.

On the same day the suite `ranks` was recorded. It has an elite and a mini-boss in a
room, and a wounded `Dryad` that returns with 35 HP and heals to her saved maximum of 36.
The original matched its four steps in one replay too.

On 28 December 2026 the 14 suites `found-*` and `walk-*` with 2,966 steps were recorded. The
original then matched all of them in two replays, and `walk-guild-26` in two more.
Later that day `found-fights`, `found-roads` and `walk-odd-6` were recorded again, 407 steps in all.
The original matched them too, `walk-odd-6` in three replays and the other two in one.

Other walks do not repeat so well: a second recording with the seed of `walk-guild-26` differed at 16
steps with 294 fields in one replay and at three steps with 38 fields in the next. The original
reads the fighters of an expedition and of a boss without asking for an order. Replay uses the saved
requests and setup changes without running the walk generator.

The output of these later replays is not published here. The [per-suite totals](summary.json)
cover only the first 55-suite run above.

| Source of variation | Steps | Fields |
| --- | ---: | ---: |
| Competing turn-bank writers and their retries | 25 | 382 |
| Simultaneous HTTP requests | 7 | 136 |
| Later reads of contested state | 3 | 12 |
| Parallel catalogue lookups | 1 | 1 |
| **Total** | **36** | **531** |

## In the image for speed tests

On 27 December 2026 the comparison code at `0bc4c712` replayed all 57 suites against the original in
[`pocketrealm-hosted`](../measurements/README.md#the-system-under-the-servers), so on Ubuntu with glibc
instead of Alpine with musl. It matched **2,729 of 2,749 steps**, and all steps in 53 suites. The
[per-suite totals](summary-glibc.json) and [raw differences](original-v-original-glibc.jsonl.gz) come from
this one run.

Of the other 20 steps, 15 have competing turn-bank writers and four have simultaneous requests. One reads the
result of such requests. They are in `versions`, `recovery`, `pvp` and `contention`.

The following sections explain the run on Alpine.

## Turn-bank writers

In `versions`, ten recorded successes became 409 conflicts and 13 conflicts
became successes. The recorder reached a conflict for all 26 operations
and saved 15 earlier successes. Replay sends all 41 requests once, restoring
the [starting rows](../README.md#concurrent-state-changes) between attempts.

Two other requests that had returned 409 succeeded on replay. Each affected
one later step.

* In `rooms/concurrent-round-3` the fight completed. The next profile showed
  one more character XP and a cleared site ID.
* In `spar/contended-spar` the first fight spent 200 turns and created two
  skill allocation rows. The next fight used those rows and took the balance
  from 9,800 to 9,600 instead of 10,000 to 9,800.

## Simultaneous requests

* After disband, `guild` uses a new guild for the two grant cases.
  In `guild-grant-before-upgrade` the client set a 250 ms delay for the upgrade.
  Both requests returned 200 and the treasury reached zero in both runs.
  The next setup deletes the upgrade and resets the balance to 3,000.
  In the final undelayed race, the upgrade returned
  400 during recording and 200 on replay. The grant committed first on replay,
  so the upgrade spent all 8,000 turns and added an upgrade and a log row.
  No later observation depends on the winner.
* The winner switched for potion use in `baglimits` and the forge upgrade
  sacrifice in `craftlimits`. The forge destroyed a different item.
* In `recovery` the winner changed for rest, outfit repair and room resolution.
  The repaired item's current and maximum durability were 36 instead of 35.
  Room resolution still returned one 200 and one 500 and spent 50 turns once.
  The winning request scored a critical hit in round one. The player finished
  with 104 HP instead of 101 and the chest had two material rolls instead of three.
* The two roulette bets appeared in reverse order in each player's messages
  and in the subsequent round read, the third later step.

### Signup order

Both `boss` and `expedition` matched in full. In an earlier replay the two players
who signed up concurrently appeared in reverse order before a one-HP boss kill.
The killer and rewards also changed. Across **nine later steps, 157 fields differed**,
including 109 at resolution. The original [reads participants without an explicit sort](../FINDINGS.md#concurrency).
Both suites now sign up fighters sequentially before combat. The signup races
use a boss cancelled before combat and an expedition abandoned after its wipe
reopened recruitment.

## Parallel catalogue lookups

The only change in `unseeded/vex-no-catalogue` was the missing item named
in the error message. Spirit Essence replaced Alpha Wolf Fang. The catalogue
is empty and the first parallel lookup to fail supplies the name.

## Reproduce

Run the first command at `e34f6f92` for the 55 Alpine suites and the second at
`0bc4c712` for the 57 glibc suites. `e34f6f92` follows `0f13c3f9` and published
the recordings of the first run. Its code is the same. Both commands replay every suite in the
local checkout against its local recording. Race outcomes can change on replay.

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm replay > rerun.jsonl
python -B -m online.reference.lab --game /path/to/PocketRealm \
  --original-image pocketrealm-hosted:49b2bb4e replay > rerun-glibc.jsonl
python -B -m online.reference.report --show recovery/resolve-twice
python -B -m online.reference.report --show rooms/concurrent-round-3
```

Inspect the [recorded rows](../recordings/) along with replies and live messages.
The separate [fault test](../README.md#test-the-lab) checks the rejected fixture,
a wrong reply and an independent database write.
