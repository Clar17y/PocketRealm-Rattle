# Salvage and inventory checks

The table describes the stored records. The full check repeated them with the released, proved program.

| Recorded check | Coverage |
|---|---|
| [Comparison](salvage_replay.json) | 7,526 requests and 29 altered answers |
| Salvage | 162 kinds of gear, 137 recipes, 3,059 singles and 618 batches |
| Repair | 3,096 requests, 11,575 pieces repaired and 1,050 destroyed |
| Combat history | 630 lists with 1,827 entries |
| Additional inventory and text cases | 123 |
| [HTTP restart](salvage_restart.json) | 3 members, 4 altered saves and 6 interrupted replacements |

## What the comparison measures

The [driver](../../checks/salvage_replay.mjs) runs the pinned TypeScript routes and services with in-memory tables, fixed clocks and matching draws. The turn bank subtracts supplied costs. The database adapter evaluates the known history filters and sort orders without PostgreSQL. For earlier campaigns the [history reader](../../checks/hunt_compare.py) checks the structure of the optional PR51 fight list and compares the older records byte for byte. This projection accepts no salvage orders. The [salvage campaign](../../checks/salvage_restart.py) checks the new record itself.

The original leaves repair order unspecified. The native game follows the order in which the original creates the slots.

## What players notice

The original offers [bulk sales](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sellService.ts#L58-L90) in storage but skips every stashed item. The native page explains how to withdraw first. The original charges guild tax on salvage but gives no guild discount on repairing all worn gear. A rare item gives the same ingredients as a common one.

The [site chest](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/chestService.ts#L498-L515) can grant equipment directly. Its [recipe](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/recipes.ts#L299-L303) can therefore yield Alpha Wolf Fangs or Spirit Essences without a boss victory. The native save counts those returns separately so that Vex can accept the trophies after a restart.

The pinned [recipes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/recipes.ts#L246-L268) use Sprite Dust and Lich Dust. There is no separate Arcane Dust currency. The [refund calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/helpers.ts#L113-L129) treats dust like the other ingredients.

Combat history keeps summaries to stay inside the save limit. A manual room cleared on the same round as a knockout appears as cleared, as in the original. Its room report describes the knockout. The text for copying a hunt uses end-of-round health because the native replay keeps round snapshots. A letter filter replaces text search in storage. Prices beside a batch cover the full group. The receipt gives the exact price of the selection.

## Build and full check

Salvage was released together with ten other areas. The [report on the seasons](../../seasons/results/REPORT.md#measured-cost) describes their common build, its tests and the full check. That check refused all 50 [deliberate faults](../../checks/controls.py) in these rules, 29 of them with a printed counterexample, and repeated the comparison and the played games of the table with the released program. We did not time these pages.
