# Check a replay

Run from the repository root.

```sh
python -B realm/online/compare/named.py results/full-1.txt
python -B -m unittest discover -s realm/online/compare
```

The number above is illustrative. Supply one or more complete lab summaries. Each
`full-N.txt` is read with its sibling `out-N.txt` and, if present, the suite selection
in `ask-N.txt`. A bare `replay` checks the suites in the summaries,
so compare the printed number of suites with the catalogue. An explicit selection must match them exactly.
Opening socket differences use the case `opening` and paths at or below `/connect`.
A combined text file may instead contain the summaries and JSON
difference lines together. Do not include the truncated preview from a lab answer.
A suite may occur only once per invocation. Run different schedules separately.

The default list is the one that the release accepts, [differences.json](../../../online/server/differences.json).
Override it with `--names FILE`. Two characters tie in `seasons`, and random IDs decide who leads.
The command accepts both orders and says when the other one came out. Each group names a
suite and a step, gives a reason and identifies its decision or contract. A group with
`race` belongs to two things that happen at the same moment: its `other` holds the names for
the other order, which is just as right, and the command says which of them came out. The order
that matches the recording has an empty list. Each entry in `fields` is one name. Its path is a JSON
pointer relative to the step.
Within one table and step, whole rows can trade positions because the database
snapshot has no fixed row order. Each named position must match exactly once.
Late rows stay separate. Response, message and nested array positions stay literal.
Replay first sorts the response lists `inventoryAdded` and `inventoryUpdated`. It cannot check that an
equipment swap lists the newly equipped item before the displaced one, as the original does.
There are no wildcards or prefix matches.
Changed rows require the table and recorded primary key. Extra mutations without
a recorded key require the exact operation and table and both complete row images.
A version-4 UUID in an extra insert's after.id is bound to its matched path. References
to it in the same step must point to the same insert, including in responses.
References in another step of the suite must also name the step of that insert.

A scalar or absence marker is compared directly. Larger objects and arrays use the
SHA-256 of sorted, compact JSON as calculated by `compact`. These checks prevent a
different error, payment or nested object at a known path from being accepted.
A different race winner can require a fresh assessment. Never name a field
solely because it appeared in a log.

Exit 0 means a one-to-one match for the suites present, including suites with zero
differences. Exit 1 reports unnamed, repeated or unused fields. Exit 2 indicates
invalid rules, a read problem or an incomplete replay. A passing subset says
nothing about suites outside that replay.

## Friends, game mail and PvP

The lab stages executables from online trial packages. The [trial target](trials/BUILD.bazel)
copies the three game probes under distinct names. The separate email renderer uses `mail-probe`.
After a `proved` build, even of probes alone, the service checks each server binary whose `.verdict` file exists.
Include both binaries to refresh those outputs after a quick build. Run these requests on the same revision.

```text
proved //realm/online/compare/trials:game_probes //realm/online/app:onlineapp_test //realm/online/app:online //realm/online/app:standstill
compare friend_replay.mjs friends
compare mail_replay.mjs gamemail
compare pvp_replay.mjs gamepvp
```

For each comparison require exit 0 and a JSON result with `compared` set to `true`.

## Response field order

Run `python -B realm/online/compare/order.py ORIGINAL CANDIDATE` on two website capture directories.
Each holds the journey and group record.jsonl files and the optional knock.json requests.
The check compares the relative order of names on the listed routes, including nested objects.
It skips truncated 400,000-byte captures and material totals keyed by item ID.
It fails if the candidate has once reversed a pair that the original always sends in one order, or on a missing route.
It does not check values, row order or fields absent from either side. Use replay for those.

For live checks against the disposable database use `try order.py ./online`,
`try battle.py routes order` and `try world.py order`. The equipment update map uses the
website's alphabetical slot order. The list from GET /player/equipment keeps the database row order.
