# Original-against-original control

On 26 December 2026, a fresh instance of the original API played all checked-in
recordings using the frozen clock and recorded random streams. All 46 suites completed.
**2,518 of 2,541 steps matched exactly** after binding newly generated IDs and tokens.
There were 267 field differences across 23 steps. The strict runner returned 1.
There were no fixture-application errors.

[Per-suite totals](summary.json) include the suites with zero differences.
[All 267 differences](original-v-original.jsonl.gz) are the runner's JSON lines,
compressed without removing, sorting or accepting any outcomes. The difference count
can change on another run. To see the same information for a candidate, redirect the
runner's stdout to a file and leave its stderr separate.

| Where the differences occurred | Steps | Examples |
| --- | ---: | --- |
| Overlapping HTTP requests | 11 | Which mail spent the remaining postage, which player used the guild treasury, which item repair committed, and the order of roulette broadcasts |
| Subsequent boss and Arena observations | 10 | The first sign-up affected boss participant order and later damage totals. Arena notifications changed order. |
| Manual combat with two bank writers | 1 | The recorded terminal round returned 409. This run committed the fight and returned 200. |
| Profile after that fight | 1 | Character XP reflected the completed fight. |

A schedule can affect both presentation and accounting. Inspect the actual response,
recipient and before/after values in the [recording](../recordings/) before deciding
whether an observed difference is acceptable. These examples do not suppress future
differences. The deliberately faulty journey is a separate test and is excluded from
these totals.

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
