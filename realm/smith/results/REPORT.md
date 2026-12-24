# From six ore to a working helmet

At Forest Edge a new character mined the starting deposit for 180 turns. The result was six Copper Ore. The return to Millbrook cost nothing. Refining three Copper Ingots cost fifteen turns. The [workshop](../README.md) then charged ten turns for **Common Copper Helm #1000001271**. Equipping it moved armor from zero to four. The buckler stayed on the other arm.

The browser run at 360 pixels used a fixed clock. The character had 64,595 turns left. The [independent campaign](../../checks/smith_restart.py) allows one second to pass before the helmet order, so it ends with **64,596**. The first Armorsmithing order gave fifteen skill XP and four character XP in that campaign. Neither route needed added stock or an edited starting skill.

[Player guide](../README.md) · [Rules](../CONTRACT.md) · [Production code](../../app/src/production.rt) · [Build record](build.json)

## What changed in the workshop

All 137 individual recipes now make numbered items. Together with the [59 stackable recipes](../../artisan/results/REPORT.md) they cover nine trades. A search of the [recipe table](../../artisan/src/data.rt) gives 107 equipment designs within Millbrook's station limit and 30 that need Thornwall. A separate gate checks the 36 learned designs. Those overlap the 36 cache and site drops. The three training weapons and the starting buckler have no recipe. Twenty-one further entries in the [162-item catalogue](../../wardrobe/src/data.rt) have no local source.

A working production rule does not guarantee that a new character can find the inputs. The tests include four boss recipes and skill, luck and Champion values supplied by the harness. No boss was added to obtain a missing trophy. The available routes and synthetic setups are identified separately in the [campaign record](smith_restart.json).

## What matched the original game

| Recorded check | Coverage |
|---|---|
| [Original equipment rolls](smith_replay.json) | 12,074 items across 137 recipes and 12 positions |
| [Rarity](smith_replay.json) | 1,860 common, 2,784 uncommon, 4,004 rare and 3,426 epic |
| [Bonus and durability](smith_replay.json) | 959 consecutive item pairs, 1,105 level boundaries, 26 lower durability floors |
| [Campaigns](smith_restart.json) | 8 routes, 12 orders, 25 pieces, 49 projected saves and 27 invalid cases |
| [Character creation](arrival_compare.json) | 16 saved snapshots |

The [fixture](../../checks/smith-reference.mjs) extracts the original [item-production loop](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts) before its transaction. It calls the pinned crafting and rarity functions. The [comparison](../../checks/smith_replay.mjs) sends each recipe, level, equipment luck, membership flag and starting random word to a separate [Rattle probe](../probe/src/main.rt). It compares the resulting kind, rarity, durability, random cursor, draw count, compact representation and every ordered bonus. The 12,074 rows are deliberately concentrated near cutoffs. Their frequencies cannot estimate players' chances.

### The first bonus disappears but its draws matter

A common item costs one draw. A critical success also rolls a stat and its amount. The service discards that first pick and rolls the actual bonuses again. This happened in 10,214 rows. Uncommon, rare and epic pieces use five, seven and nine draws respectively. Forgetting the discarded pick can change both the current item and the next one in a batch.

We checked eight consecutive items per design, hence 959 adjacent pairs. The harness counted 2,616 repeated stat picks within individual pieces, including 340 repeats of critical chance or damage. In 40 observations, rounding a combined critical stat to two decimal places changed its binary64 value. The [item code](../src/lib.rt) preserves the order and amount of each pick. Combat can then repeat the original additions. An epic Wooden Sword in a prepared game gained one attack three times, taking its attack from four to seven.

### A five percent step can finish one point low

With a base durability of 100, a level 35 smith and a level 5 recipe, the original calculation multiplies 100 by the binary64 value of 1.15. The product falls just below 115. Rounding down gives **114**. We retained that result and the case where 90 times 1.40 gives **125**. The [boundary tests](../src/tests.rt) include both examples. At 26 of 1,105 ten-level steps the integer calculation would have given more durability.

The [linked campaign cases](../../checks/smith-campaigns.mjs) include a ring with four working Luck. With the selected draws, the first Wooden Sword was uncommon instead of common. Both swords made in one order had maximum durability 70. The order raised Weaponsmithing to level eleven. Only the next order reached 73. Other controlled inputs changed only the Champion flag at each of three rarity cutoffs. That changed the result in 822 paired comparisons.

## What survives a restart

The server checks backpack space for the entire order before taking ingredients. The [rack](../../app/src/rack.rt) reserves individual serial numbers and never reuses a retired one. A load test swapped a 38-slot backpack for a 32-slot one while carrying 33 occupied slots. The swap succeeded. The next order was refused. Equipping the larger backpack again restored five free slots. The test ended there.

One game deposited the rolled sword, equipped it from storage, fought two mice, paid for a repair, removed it, withdrew it in town and sold it. The old number no longer worked. The next sword had another number and the earlier room still replayed with its departure bonuses. The save keeps the first crafted serial even after all crafted gear is gone. Old reports retain the effects. A retired serial after the first craft can also have belonged to a drop. The file cannot distinguish those origins once the item is gone, so a hand-edited history could use such a gap to account for a missing craft.

The HTTP checks cover 31 accepted actions, nine barriers, a last-unit race and a lost reply. An order that cannot fit its new record within 64 KiB leaves the old save intact. The other supplied cases cover a learned design, a rejected sale, the final ten turns, an entitlement boundary, exhausted numbers and malformed saves. These are local requests with a single writer. We did not inject physical storage faults.

## Verification and corrections

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/50a106c6b02e8a0175766827ac97fd8b29574cdd) precedes [native item rolls](https://github.com/Clar17y/PocketRealm-Rattle/commit/6f7ffbb3dc767951a7b09735ff4ff1858e1c7a58) and [playable production](https://github.com/Clar17y/PocketRealm-Rattle/commit/9fd1818122659b89448bcee237181e3e376e1d8b). The [formal definitions](../specs/Lib.antt) and checked postconditions cover the slot mapping, supported bonuses, maximum durability, random tape, retained picks and their encoding. The HTTP transaction, item origin, historical replay, UI and correspondence to the TypeScript program have empirical coverage.

The first build needed separate scalar equalities for a tuple. A totals test needed explicit rank and base-stat bounds. The fault reader initially expected different diagnostic names and examples. After correcting the diagnostic checks, all seventeen new [deliberate faults](../../checks/controls.py) failed verification. Eleven produced a concrete witness. The equivalent expression passed. We reused the validated item identity, calculated occupancy once and shared the check for report tables. The first browser check also exposed a wrapped link in the crafting receipt. A fresh asset bundle and one contiguous link allowed the same narrow-screen click to reach the right piece.

## Build cost

The rule build took 46.02 seconds. The final integrated build took 206.39 seconds and reached 5,243,200 KiB. The 1,894,560-byte executable matched its verified output with no outstanding axiom file. All 468 tests on 40 native targets passed, including 127 application tests. The first-day replay and 31 other earlier checks passed alongside the new campaigns. The [manifest](build.json) binds 657 source and supporting files, including the shared crafting and bonus libraries.

The [full verification script](../../../scripts/verify-realm.sh) took 4,081.22 seconds and reached 1,595,728 KiB. It rejected all 221 deliberate faults across the native game and completed the historical replays with the same executable.

The runs used an existing cache and shared the machine with other compilation. Separate workers investigated the original service, wrote the roll and effect logic, implemented inventory and screens, and built comparison and timing fixtures. The measurements do not isolate development time, human effort or the cost of the verifier alone.

## Local requests

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/smith_bench.py) · [Check the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Armorsmithing recipes (ms) | 128 | 0.4175 | 0.5186 | 0.4197 | 0.5135 |
| Craft Copper Helm (ms) | 128 | 3.3843 | 3.9205 | 3.4447 | 4.1064 |
| Inventory (ms) | 128 | 0.3685 | 0.4615 | 0.3740 | 0.4703 |
| Inspect equipment (ms) | 128 | 0.3740 | 0.4754 | 0.3720 | 0.4812 |
| Equip Copper Helm (ms) | 128 | 3.3765 | 3.7614 | 3.4454 | 4.2519 |
| Reload equipment (ms) | 128 | 0.3735 | 0.4702 | 0.3736 | 0.4841 |
| Ready (ms) | 8 | 0.6063 | 0.7608 | 0.5899 | 0.7893 |
| First armorsmithing response (ms) | 8 | 1.2178 | 2.2193 | 1.1748 | 2.2770 |
| Process elapsed (ms) | 8 | 531.0392 | 542.2683 | 533.1994 | 622.6087 |
| Server peak (KiB) | 8 | 2136.0 | 2140 | 2140.0 | 2144 |

Each run started eight measured processes on Linux CPUs 14 and 15. Each process began with twenty named saves just before the order. The first four characters warmed up the server, leaving sixteen measured cycles per process. The driver also reopened the final character in another process and retried both old forms outside the timed requests. The process elapsed time includes checks between requests. Server peak is the measured process's own high-water mark.

Crafting took a median of 3.3843 and 3.4447 ms, including a local durable save and rendered response. Opening the recipe list took 0.4175 and 0.4197 ms. This is one private Linux workload. It gives no comparative estimate for a hosted API, a shared database or the complete game.
