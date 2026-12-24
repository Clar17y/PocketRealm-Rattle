# A free upgrade still costs an item

We put two copies of the same backpack into a private game. The recipe required level five. At level nine a common upgrade cost 20 turns. At level ten it cost zero. Both attempts used the same initial draw and produced the same result. The free attempt left the saved turn balance, fractional progress and bank timestamp alone. It still consumed the second backpack.

A second experiment followed a miner to the Forge at Millbrook. This time the target was [the Copper Helm made from the starting deposit](../../smith/results/REPORT.md). We removed the Wayfinder Buckler and selected it as the sacrifice. The screen showed 100 turns, a 60% chance of success and a 40% chance of losing both items. After confirmation the balance fell from 64,596 to 64,496. The helm became Uncommon and kept its number and full durability of 80. Equipping it took armor from zero to four and the equipment HP bonus from zero to one. The buckler was gone.

[Player guide](../README.md) · [Rules](../CONTRACT.md) · [Native Forge](../src/lib.rt) · [Transaction](../../app/src/smithy.rt) · [Build record](build.json)

## A failed roll and a refusal have different consequences

The [original handlers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts) check recovery, location, ownership, type, equipped state and rarity. The sacrifice must be another copy at the same rarity. Upgrades compare weapon versus armor. Rerolls require the same template. A stashed or broken piece can qualify. A full backpack does not block the operation.

A refused proposal preserves the original items, bank, charges and random cursor. A failed upgrade roll is a completed action. It uses a decision draw and consumes both items in this local release. The original online service also supports protection. We supplied that effect in the comparison. No player received it automatically.

In the original handler the payment and sacrifice can commit separately from the final item update and later buff consumption. The native game checks the complete result on a private copy, including its size and ability to reopen, then replaces one file. This changes the failure boundary. The [HTTP tests](../../checks/forge_restart.py) cover conflicting submissions and lost replies. They do not demonstrate recovery from physical disk failure or a database outage.

## What matched

| Recorded check | Coverage |
|---|---|
| [Forge comparisons](forge_replay.json) | 4,976 rows, 141 kinds, 12 positions and 1,609 possible stat amounts across templates |
| [Outcomes](forge_replay.json) | 953 successful upgrades, 251 protected failures, 162 losses and 2,199 rerolls |
| [Saved campaigns](forge_restart.json) | 9 profiles, 32 actions, 66 projected saves, 25 refusals and 30 malformed files |
| [Character creation](arrival_compare.json) | 16 saved snapshots |

The [original fixture](../../checks/forge-reference.mjs) uses the pinned handler, matching helpers and item engine with private players and transaction substitutes. The [comparison](../../checks/forge_replay.mjs) checks ordered picks, exact chance bits, cost, result, item code, next word, draw count and reported and consumed effects. The 4,976 rows include 1,128 matching decisions and 283 unsupported rarity requests. The fixture also runs 32 service admission checks. The 141 kinds are the 137 craftable designs, three training weapons and the starting buckler. The corpus includes 137 initial three-pick codes and sixteen zero-price outcomes. Counts reflect selected cases, not a probability estimate.

### A Luck point can decide which piece survives

A controlled common upgrade used a draw near 60.45%. The advanced recipe was unknown. Ten levels of training therefore gave no discount. The character's single allocated Luck point and four points from a working ring took the chance to 60.5%. The upgrade succeeded. Losing either the allocated point or the ring's contribution put that same draw outside the winning interval.

The [boundary tests](../src/tests.rt) include a rare upgrade with capped Luck. Its chance is exactly one quarter. The word immediately below the cutoff succeeds. Equality fails. Eight chance settings landed exactly on a cutoff. Each was compared with and without Protection, giving sixteen rows. The price, probability and ability to wear the result are separate decisions.

### Four picks must survive the file format

Earlier crafts stored at most three bonuses. A legendary reroll can need four. Each template has at most 24 legal stat and amount combinations. The new code assigns those combinations digits one through 24 in pool order and uses zero for padding. Four base-25 digits and the rarity fit in the space reserved by the [encoder](../src/lib.rt). The original equipment kind remains in the low byte. A reserved marker distinguishes the new representation from an original craft.

An epic drop without an initial bonus can become legendary with just one new pick. A reroll on legendary equipment assigns four. In a [prepared drop case](../../checks/forge-plans.mjs) both the first and fourth picks added critical damage. The game retained 19 and 17 percentage points in order. Across the corpus rounding the final critical stat to two decimal places changed 82 values. The earlier normalized picks and their order remain available to replay.

## What a retired identity proves

The [saved overlay](../../app/src/forge_store.rt) links a surviving number to its current roll. Numbered targets keep their identity. A previously counted stack gives up one copy and the changed survivor gets a new serial. The earlier craft code, durability, equipment position and storage location keep their existing representations.

A sword in a supplied campaign retained its first attack bonus and gained another on upgrade. It fought two mice, wore down, was repaired, rerolled twice, withdrawn and sold. Its earlier report still contained the departure effects. Another case paid twice for identical reroll outcomes. An unchanged bonus code alone cannot prove that a request was a duplicate.

The file checks ownership, legal stat ranges, a lower bound on changes and whether the surviving or retired items can account for historical effects. A report stores effects without the exact serial that produced each one. The compact record cannot prove every detail of a manually edited past. Of the nine HTTP profiles, only the miner begins with an ordinary new character and earned inputs. The browser walkthrough started just before the upgrade with that miner's projected items.

## Checks and repairs

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/f1294e250e048f46ba89bb57bc8dfad966097bf2) precedes the [rules and representation](https://github.com/Clar17y/PocketRealm-Rattle/commit/bd1264d2f85a18896f2babd10f23b2d01edaf8dc) and [first application version](https://github.com/Clar17y/PocketRealm-Rattle/commit/3fef990c3d9adea7661d4c04292a3af24056eff8). New checked postconditions cover admission, matching, representation, ordered draws, prices, chances and failed outcomes. They reuse [earlier verified rarity decisions](../../../rarity/results/REPORT.md). The composed upgrade in `apply` and the full catalogue round trip through `encode` and `decode` rely on tests and comparisons. No end-to-end proof covers them. Comparisons with TypeScript, inventory transitions, replay and page behavior are empirical.

The first comparison looked for the Windows fixture path on Linux. It now uses the same Linux game checkout as the other comparisons. We corrected the expected diagnostic evidence for two deliberate faults. All seventeen new changes were refused and fifteen yielded a concrete solver example. We also extended the armor bound to 249, handled forged starter-region weapons in the old history reader and tested equivalent forms of the eligibility check.

The final implementation shares stock decoding between equipment and the Forge and calculates the selected item's recipe and Luck once per offer. A narrow-screen test found that the result link split into two separate hit regions. The same click at 360 pixels then worked with one contiguous link. Both browser runs ended with the same expected bytes.

## Build cost

The initial rule and probe run took 108.75 seconds. The final game build took 319.65 seconds and reached 5,532,424 KiB. The 2,061,816-byte native executable matched its verification output with no outstanding axiom file. All 519 tests across 41 targets passed, including 166 application tests. The [first-day replay](arrival_compare.json) and 34 other prior checks passed. The [manifest](build.json) records 687 inputs, including the earlier rarity library.

The [full verification script](../../../scripts/verify-realm.sh) took 7,074.78 seconds and reached 1,603,908 KiB. It rejected all 244 deliberate faults across the native game and completed the historical replays with the same executable.

Builds used the existing cache and could overlap other compilation. Separate automated workers handled the domain code, original fixture, controller checks, stored identities, pages and timing workload. The recorded times exclude development and do not measure a human comparison or isolate proof cost.

## Local requests

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/forge_bench.py) · [Check the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Open Forge (ms) | 128 | 0.3468 | 0.4756 | 0.3585 | 0.4431 |
| Review Copper Helm upgrade (ms) | 128 | 0.3706 | 0.4842 | 0.3613 | 0.4602 |
| Upgrade Copper Helm (ms) | 128 | 3.2742 | 3.5866 | 3.5014 | 3.8550 |
| Inspect equipment (ms) | 128 | 0.3648 | 0.4357 | 0.3698 | 0.4740 |
| Equip upgraded helm (ms) | 128 | 3.2785 | 3.5278 | 3.5127 | 3.7963 |
| Reload equipment (ms) | 128 | 0.3641 | 0.4518 | 0.3801 | 0.4895 |
| Ready (ms) | 8 | 0.5683 | 0.8189 | 0.5680 | 0.8480 |
| First Forge response (ms) | 8 | 1.0077 | 2.2827 | 0.9851 | 2.4844 |
| Process elapsed (ms) | 8 | 371.7321 | 377.1846 | 382.8960 | 401.1826 |
| Server peak (KiB) | 8 | 2148.0 | 2152 | 2152.0 | 2156 |

Each run used eight measured processes on Linux CPUs 14 and 15. Each process began with twenty prepared named miners. Four warmups left sixteen sampled cycles per process. An untimed restart reopened the final character and refused the old upgrade and equip forms. The process elapsed time includes checks between the requests. Server peak uses the process's own high-water mark.

The local upgrade took a median of 3.2742 and 3.5014 ms. The quote took 0.3706 and 0.3613 ms. This measures the miner's loopback requests and local file writes. It supplies no comparison against a deployed online API.

## Checking the release after review

The original kit can leave the inventory counts and become an individually numbered piece. Review identified the same copy in both sections. In the measured game, a four-pair test showed **4, 4, 4 and 0** pairs after zero, one and two successful upgrades and then a failed upgrade. The save held **4, 3, 2 and 0** respectively. Each success had already consumed its sacrifice. The correction removes the transformed pair from the grouped counts and leaves its numbered entry. It does not change the save or the Forge transaction.

The [release record](release.json) identifies the three changed source files and the rebuilt program. The [four-page inventory check](inventory.py) now reads 4, 3, 2 and 0. All 166 application tests passed. The 6 affected campaign comparisons matched their earlier recordings byte for byte. The rebuild took 618.59 seconds and reached 5,604,836 KiB. The saved timings and full verification above belong to the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/3af86b2469210ab7df11d3a756eb837d830586c6). The repeated checks used the rebuilt program. No new timing claim is made for the display change.
