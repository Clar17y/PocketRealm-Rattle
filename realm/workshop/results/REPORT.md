# From Forest Edge to a finished item

**A complete trip to gather, return, craft and sell took a median of 16.08 ms in the first local run and 16.30 ms in a repeat.** Each of the five operations used its own request and saved the updated campaign. The times include no human interaction or rendering in a browser.

[Play and reproduce](../README.md) · [Contract](../CONTRACT.md) · [Recorded build](build.json) · [Service outcomes](work_compare.json) · [Restart and save checks](work_restart.json)

## What a player can do

A browser test started at 35 of 125 HP with the clock held fixed. A free character paid 50 turns to leave Millbrook and 180 each for sage and copper. The original turn grant displayed at the 64,800 cap. After returning free, the player had 64,390 turns, six sage, six ore and two pieces of Raw Amber.

| Action | Result | Turns left |
|---|---|---:|
| Refine three ingots | Six ore consumed, 24 Refining XP | 64,375 |
| Brew two health potions | Four sage consumed, 12 Alchemy XP | 64,365 |
| Brew one stamina potion | Two remaining sage consumed, 6 Alchemy XP | 64,360 |
| Drink both health potions | First healed 50, second healed the missing 40 | 64,360 |
| Sell the stamina potion | Two gold credited | 64,360 |
| Refine one Cut Amber | Two Raw Amber consumed, 6 Refining XP | 64,355 |

The final skill screen showed 30 Refining XP and 18 Alchemy XP. Character XP reached 30 including the earlier gathering awards. We checked the forms and recipe layout at desktop and phone widths. The stamina potion had a combat-only label and no drink button.

## What the comparison established

The [reference harness](../../checks/work-reference.mjs) loaded pinned TypeScript code for crafting, inventory, consumables, selling, health, turn accounting and XP. Its store and item identifiers are synthetic. Clock, equipment, zone and boost inputs are controlled. Schema middleware and external side effects are outside the fixture. The [native replay](../../checks/work_compare.py) used the real Linux process on private loopback ports. It compared the saved numbers, success or refusal, revision and order of effects across 23 campaigns.

All **128 submissions** agreed with the expected projection. The 66 successes included 36 crafts, 18 finished-product sales, eight uses, two recoveries and two raw sales. Of the 62 refusals, 16 were stale retries, 14 involved missing items, eight lacked ingredients and seven lacked turns. The [remaining categories](work_compare.json) cover health, location, limits and combat-only use. Local revisions, synthetic IDs and explicit refusal of a balance beyond signed storage are application policies. Agreement does not certify the original database transaction boundaries.

A long-idle campaign exposed a difference between the preview and the submitted command. The command projected old clocks into the kernel’s supported range. The page checked the raw dates, hid all seven forms and reported a progress limit. We reproduced the missing forms in a PR2 campaign with an old discovery date and a PR3 campaign with inactive skill clocks. The renderer now uses the same projected copy as submission. New tests verify the exact available forms before and after a craft, and still check the saved timestamps. We kept the [initial build and measurements](https://github.com/Clar17y/PocketRealm-Rattle/blob/f576cc7c39ca3ea55527a83f3e7bbf9f69c6023b/realm/workshop/results/REPORT.md) and repeated both timing runs after the fix.

The [restart tests](../../checks/work_restart.py) cover an earlier campaign, the first craft, stale retries after reopening, independent long-idle skill clocks and invalid PR3 snapshots. The earlier 298 recovery and rest actions, 91 field actions, 3,460 training fights and the save interruption tests also passed. The port is still missing other recipes, equipment creation, external account and reward effects, and live transaction isolation.

## Where the proof applies

The [human rules](../CONTRACT.md) came before the [first implementation](https://github.com/Clar17y/PocketRealm-Rattle/commit/9783b4a5d66c32160b799aac2de03771e9f2d848). That implementation included bounds, batch accounting and health-potion obligations. We subsequently added [explicit recipe definitions](../specs/Lib.antt) for the ingredient, skill and raw reward mapping. The [library](../src/lib.rt) checks these mappings, sale unit prices, exact quantities and turn costs, and the clipped healing and stock decrement. It uses the existing inventory, XP, bank and sale kernels. The full UI, saved bytes and transaction ordering are tested separately.

An equivalent calculation of the material total passed. All nine [deliberate changes](../../checks/controls.py) failed at the expected obligations. Seven gave solver witnesses. Charging oak for a health potion and giving one unit’s XP for a full batch produced missed proofs without witnesses. All 36 altered diagnostic checks were refused. We tested these changes first in separate builds, then through the [bounded parallel runner](../../../measure/batch.py). That runner can now copy a nested package whose path and target name differ, so the revision, field and workshop controls use the same attribution checks.

## Timing the five requests

[Driver](../../checks/work_bench.py) · [First run](timing.json) · [Repeat](repeat.json) · [Offline reader](check.py)

Each run used eight new local servers and a Python client on CPUs 14 and 15. Recovery was setup. Each process then completed four warmup trips and sixteen measured trips. Each trip visited Forest Edge, mined for 60 turns, returned, made one ingot for five turns and sold it for one gold. The first paid trip was in warmup. All measured travel was free, and still changed the saved location. Both mining and refining crossed their first level threshold during a process.

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| To Forest Edge (ms) | 128 | 3.1954 | 3.4484 | 3.2402 | 3.4746 |
| Gather (ms) | 128 | 3.1814 | 3.3699 | 3.2486 | 3.4612 |
| To Millbrook (ms) | 128 | 3.1985 | 3.5245 | 3.2495 | 3.6120 |
| Craft (ms) | 128 | 3.2008 | 3.5074 | 3.2418 | 3.4809 |
| Sell ingot (ms) | 128 | 3.2253 | 3.4594 | 3.2471 | 3.5095 |
| Sum of five requests (ms) | 128 | 16.0763 | 17.0341 | 16.3038 | 17.2612 |
| Ready (ms) | 8 | 3.4300 | 4.0946 | 3.4556 | 4.3072 |
| First town response (ms) | 8 | 3.7439 | 5.4072 | 3.8069 | 5.5271 |
| Server peak (KiB) | 8 | 612.0 | 616 | 608.0 | 612 |

The client timed each connection through reading the complete response and validated the receipt and full save separately. The cycle sums those five timed intervals. Each process finished at revision 101 with 63,325 turns, 20 gold, 200 Mining XP, 160 Refining XP, 100 character XP and four rubies. The nearest-rank 95th percentile of eight observations is the maximum. Startup includes opening a new save. Peak is approximate Linux VmHWM of the server alone. These data do not measure remote latency, a production database, many simultaneous players or a matched TypeScript deployment.

The final cached build and test command took 23.84 seconds, with peak resident memory of 1,737,856 KiB. The checked O3 binary was 478,400 bytes. The [build record](build.json) tracks the previous integration attempts and 149 source hashes. All 55 native tests passed. End-to-end verification, including all 20 deliberate proof failures, took 174.05 seconds initially and 172.37 seconds after the preview fix. Initial worker assignments for the game rules, service comparison and presentation took about 319, 435 and 266 seconds respectively. These elapsed times overlap and exclude primary integration work. No human repair was required.
