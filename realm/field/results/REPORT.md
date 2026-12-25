# Traveling, gathering and selling in a native campaign

**The complete four-request cycle took 12.6 and 11.9 ms in two local runs.** A player could return to the same saved campaign and continue mining with the correct skill level, remaining node balance and next gem roll. The first departure cost 50 turns. The next outward trip was free. A check against the original travel service confirmed that the previous-location rule works in both directions.

[Play and reproduce](../README.md) · [Original services](../../checks/field-reference.mjs) · [Compared actions](field_compare.json) · [Upgrade checks](upgrade.json) · [Build record](build.json)

## A level can change the yield of the next batch

A browser playthrough of a fresh campaign reproduced these results. We used a fixed clock to see the changes without passive regeneration. The 86,400-turn starter grant initially displayed as 64,800.

| Action | Displayed turns | Ore | Rubies | Mining XP | Gold |
|---|---:|---:|---:|---:|---:|
| Travel to Forest Edge | 64,750 | 0 | 0 | 0 | 0 |
| Offer 480 turns for copper | 64,270 | 16 | 2 | 80 | 0 |
| Return and sell seven ore | 64,270 | 9 | 2 | 80 | 7 |
| Travel back to the forest | 64,270 | 9 | 2 | 80 | 7 |
| Offer 319 turns for copper | 63,970 | 20 | 2 | 130 | 7 |

The first batch reached Mining level two. The next ten actions then yielded eleven units. Rounding the yield down separately on each action would have credited ten. The offer was a limit. The game spent only 300 turns. A cumulative 27 units had been taken from the node. Selling seven did not restore any of its capacity.

## What the replay checked

The [comparison](../../checks/field_compare.py) started the Linux executable on private loopback ports. The [reference](../../checks/field-reference.mjs) loaded pinned game code with synthetic storage, a fixed clock and recorded draws. It exercised the original travel, gathering, XP, turn and sale logic. We compared every saved field, revision and refusal code with the projected records. The reference supplies synthetic IDs, known discoveries, empty guild and event context, and local guards for storage and revision handling. It does not run production middleware, validate real account permissions or exercise remote services.

| Outcome | Count |
|---|---:|
| Accepted moves | 11 |
| Accepted gathering batches | 39 |
| Accepted sales | 10 |
| Refusals with unchanged saves | 31 |
| Total across 21 games | 91 |

Every case matched. The [full counts](field_compare.json) include an empty bank, an exact spend after regeneration, expired and active Champion, an XP window at 12 hours, decay at 20 hours and a sale that would overflow signed storage. A Champion receiving a larger yield can fill an 80-unit node with 73 actions for 2,190 turns instead of 80 actions for 2,400 turns. A gem roll uses the level before that batch’s XP award.

We corrected a mistake in the first reference fixture. A harvested node at zero units had remained visible to its next lookup. The original service deletes that row. The revised fixture and Rattle application now distinguish a missing node from one that was present but exhausted by elapsed decay. In the latter case the original service can delete the row on refusal. The local campaign preserves all saved bytes on refusal and continues to display zero usable units. The next successful action always compares the original snapshot first.

The local program also applies material, gem, XP and turn changes in one save. The game service can perform several transactions. Matching successful results does not establish equivalent behavior under a database interruption. The [298 earlier actions](compare.json) were rerun through the new save format and agreed. The historical and current replay digests differ because the successful writes now include the new fields.

## Proof and testing

The [written rule](../CONTRACT.md) preceded the [first port](https://github.com/Clar17y/PocketRealm-Rattle/commit/3b38e79e3fbffd2477e1916f3dc1082b36f98a35). The explicit [fare equation](../specs/Lib.antt) was added after that first integration. The [field library](../src/lib.rt) checks the price and resulting locations, subtraction of previously counted decay, a bound on gem successes and the preconditions of the reused [gathering](../../../events/README.md), [draw](../../../rolls/README.md), [XP](../../../progression/README.md) and [sale](../../../sales/README.md) rules. These guarantees do not prove that every service guard or UI transition agrees with the original.

Six deliberate mistakes in the route and capacity calculation failed at the specified proof goals with solver witnesses. Reordering the fare comparison verified. All 24 corrupted diagnostic checks failed as expected. The application now has 45 native tests across six targets. It also passed nine storage groups, the earlier lifecycle cases, the PR1-to-PR2 transition checks, and all 3,460 earlier training replays. The first control setup stopped before compilation because the packaging helper expected a specification directory. We recorded the explicit fare rule and ran the controls twice.

## What happens after a year away

We found a permanent lockout in the first integration. Our own libraries reject intervals longer than one year. The original has no such limit. An unused skill or a first discovery would inevitably grow older, even if the player logged in every day. Rejecting those timestamps at startup would prevent every future action.

The [campaign adapter](../LONG_SAVES.md) now translates older intervals into equivalent bounded inputs without changing the checks of those libraries. It preserves the last ten seconds of each turn interval because the Champion carry repeats every ten whole ticks. It leaves stored timestamps unchanged for every resource that was not written. Replay included a five-year-old unused skill, its reset on first gathering, an expired forest reopened two years later, and all ten Champion carry phases after three years. The earlier one-year boundary, future clocks and malformed dates have separate checks.

## Timing a real round trip

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/field_bench.py) · [Reader](check.py)

Each run launched eight local game processes, one at a time. Each had a new private save, a fixed clock, one recovery, four warmup cycles and sixteen measured cycles. A cycle travels out, gathers once for 30 turns, returns and sells that unit. Nodes rotate between copper, oak and sage. The paid first departure occurs during warmup. All timed travel follows the free return rule and still writes the new location. Each process ended at revision 81, with 64,025 turns and 20 gold. The game and Python client used CPUs 14 and 15.

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| To Forest Edge (ms) | 128 | 3.1246 | 3.4190 | 2.9615 | 3.7455 |
| Gather (ms) | 128 | 3.1459 | 3.3659 | 2.9464 | 3.2731 |
| To Millbrook (ms) | 128 | 3.1274 | 3.4603 | 2.9920 | 3.3244 |
| Sell (ms) | 128 | 3.1390 | 3.4616 | 2.9597 | 3.2351 |
| Sum of four requests (ms) | 128 | 12.5906 | 13.4970 | 11.9385 | 12.9945 |
| Ready (ms) | 8 | 3.3186 | 4.5472 | 3.2353 | 3.7095 |
| First town response (ms) | 8 | 3.6678 | 5.7130 | 3.5745 | 4.9959 |
| Server peak (KiB) | 8 | 546.0 | 556 | 552.0 | 556 |

Request times include connecting, the server’s work, the save and reading the HTML through the end of the response. Receipt and full snapshot validation take place outside each timed interval. The sum uses the four individual durations from each cycle. It excludes the checks between requests. The 95th percentile uses the nearest rank. With eight process observations that is the maximum. Peak is the server’s own approximate Linux VmHWM and excludes the client and browser. Ready and first response start before process launch. No browser assets are downloaded by the timing driver. This is a local sequential test with neither network latency to a remote machine nor a competing player load.

The final cached test and build command took 29.69 seconds, with 1,675,264 KiB maximum resident memory. The 437,120-byte whole-program O3 executable matched its verdict. The [record](build.json) includes six successful build commands and 128 source hashes. The [earlier build and timings](https://github.com/Clar17y/PocketRealm-Rattle/blob/c7261a7bdb4c90cb5aa6876495480510753a9d70/realm/field/results/REPORT.md) are preserved. The full verification script took 203.90 seconds before the long-save correction and 218.29 seconds after it, including five previous and six new negative builds. The initial logic, independent reference and interface assignments took about 423, 377 and 230 seconds respectively, with overlapping work and host integration outside those times. The experiment provides no human productivity comparison.
