# Two pelts, five turns and one piece of leather

We opened a private Forest Edge campaign with 64,000 turns. One Field Mouse dropped a Rat Pelt. We offered 50 turns at camp and needed 16 to recover. The next mouse dropped a Rat Tail and a second pelt. Returning to Millbrook was free. After two 50-turn hunts and the rest, the character had 63,884 turns.

At 360 pixels wide, **Workshop → All 196 recipes → Tanning** showed both pelts in the backpack. Filtering to recipes we could make left just Rat Leather. One order took both pelts, cost five turns and gave eight Tanning XP and two character XP. The recipe now showed **Need 2 more**. Inventory offered to sell the tail and the leather separately. The sixth save had 63,879 turns. Every byte matched the projection for the fixed clock. This route began with a prepared adventurer. Both drops came from the fights.

[Player guide](../README.md) · [Production contract](../CONTRACT.md) · [Workshop logic](../../app/src/production.rt) · [Measured build](build.json)

## What a recipe needs

The original [seed data](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/recipes.ts) defines 196 recipes. The first seven local recipes retain their earlier numbers. The [catalogue generator](../../checks/artisan.mjs) joins items, potion effects, mob families and recipes using their stable keys. It preserves 106 earlier material keys and adds 33 new stackable outputs and two boss trophy inputs. The [resulting table](../src/data.rt) includes every ingredient and quantity, trade, requirement, output and base charge. The game stages 458 images, including the additional item artwork.

Millbrook accepts required levels through 20, covering 157 catalogue entries. Of these, 50 are stackable recipes. Thornwall has no further level restriction beyond the player's training. The station checks the recipe's requirement. Having level 45 does not let a character make a level 28 recipe in Millbrook. Some gear entries also require an unlock from a particular family.

All 59 stackable outputs can be produced with the right supplies and training. The four producing trades are Refining, Alchemy, Tanning and Weaving. The remaining five trades are represented in the character and catalogue. Individual gear was a preview in this measured release. The [subsequent equipment report](../../smith/results/REPORT.md) covers production and use of those pieces. In this experiment even a successful inventory check for one of the 137 equipment entries could not spend turns or create a piece of gear. Some advanced materials are only available in the test setup.

## What matched

| Recorded check | Coverage |
|---|---|
| [Production](produce_replay.json) | 1,237 rows, 1,204 original service calls, 191 successful orders |
| [Catalogue](produce_replay.json) | 196 recipes, 59 stackable outputs made, 137 equipment capacity refusals |
| [Carried potions](phials_replay.json) | 23 original fights, 17 potions consumed from the five new types |
| [Campaigns](artisan_restart.json) | 14 groups, 65 projected saves, 30 malformed or invalid clock cases |
| [First day](arrival_compare.json) | 2 characters, 4 restarts and 16 snapshots |

The [reference harness](../../checks/produce-reference.mjs) calls the original [crafting service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts) with private inventories, skills and clocks. It checks results against a transaction substitute. The [replay](../../checks/produce_replay.mjs) compares the proposals with the [native probe](../probe/src/main.rt) in both success and refusal cases. The 33 other rows cover eleven station lookups, three schema examples, two local stack limits, six invalid state inputs and eleven malformed requests. A successful synthetic order demonstrates that the rule can run. It does not demonstrate the player can find every material in a normal campaign.

The [HTTP scenarios](../../checks/artisan_restart.py) begin with projected saves and the [original recipe list](../../checks/production-seeds.mjs). One case makes a Copper Ingot from the starter deposits without added stock. Others supply trained players and inventories to exercise the final available turn, an overfull backpack, the two stations, an advanced unlock, pending loot and a last-unit race. The race and the lost-reply case each leave exactly one paid order. A change that would put the save over 64 KiB leaves the original bytes intact.

The [additional combat comparison](../../checks/phials_replay.mjs) checks the five new carried potion types alongside the previous nine. Cleansing Potion, Stamina Potion, Greater Stamina Potion, Minor Mana Potion and Supreme Mana Potion each appeared in the consumption record. The previous [direct hunt grid](../../tactics/results/tactics_replay.json) is kept separately. For a stored encounter, only a report with at least one new supply at departure needs the wider stock record. A later purchase cannot retroactively add it to an old battle.

## Why keeping two stack counts was insufficient

Consider 14 pelts in the backpack and five in storage. If three carried pelts are older than the stash, an order for one leather leaves 12 carried and five stashed. The next order for two leather takes the final older pelt and three from the stash. Eleven carried and two stashed remain. Ordering six more leather takes the last two stored pelts and ten from the pack. The player has one pelt left.

The [oldest-first rule](../src/lib.rt) keeps the number of carried units that predate the stash row. A single count per location cannot express that ordering. We track the count across withdrawals, deposits, consumption, sales and a replacement item found during the same hunt. The earlier format had this information for the first eighteen keys. A previously split world stack had no stored dates. We treat the stash as older in that one case. That is a deterministic migration choice, with no claim to recover missing history.

The capacity check happens before taking inputs. A stashed output stack does not let the player add a new carried stack when the backpack is full. An existing carried stack can grow if there is room within the stack limit. A failed proposal charges nothing, including when the first ingredient would have been sufficient and the second is missing.

## The skill clock matters

In a synthetic named game with 2,506 pelts, an order for 1,251 leather earned 10,008 Tanning XP. The grant used the efficiency at the start of the order, so it could cross the 10,000 XP window threshold. Another craft one millisecond before twelve hours produced leather but no extra XP. Weaving could still earn eight XP on a separate clock. Exactly at twelve hours, one more piece of leather added eight Tanning XP, taking the total to 10,016 with eight in the new window. The level and nine earned skill points survived reopening the file.

For named players the first clock starts at character creation. Earlier local campaigns without a creation time start the new skill's clock on its first award. The [talent budget](../../app/src/study.rt) includes the new training levels without counting the older skills twice.

## Checks and repairs

The [contract](https://github.com/Clar17y/PocketRealm-Rattle/commit/72a3b6793e8c228073b9b492684ca0e103b4bc3a) preceded the [catalogue and rule implementation](https://github.com/Clar17y/PocketRealm-Rattle/commit/e38e81c37a74a46bdb748807cd76abb9b74974ef) and [playable integration](https://github.com/Clar17y/PocketRealm-Rattle/commit/dadcc502adb15199b65fb0092c3f614e6f0eb024). The [formal definitions](../specs/Lib.antt) and native postconditions cover station limits, admission order, multiplication bounds, oldest-first conservation, slot requirements and payment. The checks of the catalogue, routing, persistence, HTTP forms and original service are empirical. We did not verify fault tolerance of a production database or simultaneous remote clients.

The first integration needed explicit guards on the XP grant and level calculation. The first HTTP fixture sent revision 37 with a learned recipe from revision 49. That correctly returned a stale-form error before testing materials. We now use the actual revision from each input. The first diagnostic comparison also expected examples from every rejection. We matched the observed solver evidence and the two distinct FIFO return paths. All fifteen new deliberate faults were refused. Ten produced a concrete solver example. The equivalent level test passed.

The recipe page already knew the turn balance and free slots. We now reuse them across the batch-size search and still calculate a new budget for a submitted order. The inventory key behind a potion label is shared with the function that consumes it. The test for each trade reads the ordered card and form IDs once, so a duplicated offer fails the check. We did not time these changes independently.

## Build and verification cost

The [build record](build.json) lists the successful steps. The original workshop rule and probe build took 40.57 seconds. The first successful integrated game took 285.43 seconds. After the cleanup the [full verification script](../../../scripts/verify-realm.sh) took 2,941.87 seconds, reached 1,548,448 KiB and rejected 204 deliberate faults across the game. That run preceded the [removal of an unreachable hunt label](../../tactics/results/REPORT.md#release-check).

The build with that change took 230.00 seconds, reached 4,992,496 KiB and produced a 1,840,248-byte executable. The game matched its verification output and had no outstanding axiom file. The 39 native targets passed 433 tests, including 113 application tests. We repeated the two probes and two application observations on the measured binaries. The originating character and projected writes matched the earlier [character replay](../../tactics/results/arrival_compare.json). The new [first-day capture](arrival_compare.json) records the response hash including the new trade pages and links. That first-day replay and 30 other checks brought the total to 31 previous campaigns. The new workshop suite ran separately.

The runs used an existing build cache. Other compilation could run at the same time. Separate automated workers prepared the catalogue, rule library, original service comparison, player screens, inventory lifecycle and workload. The measured times include neither a clean compiler build nor a timed comparison with human authors.

## Local workshop requests

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/artisan_bench.py) · [Check the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Tanning recipes (ms) | 128 | 0.3744 | 0.4530 | 0.3680 | 0.4651 |
| Craft Rat Leather (ms) | 128 | 3.1337 | 3.3769 | 3.0610 | 3.3843 |
| Storage (ms) | 128 | 0.3573 | 0.4419 | 0.3635 | 0.4572 |
| Deposit (ms) | 128 | 3.1240 | 3.4658 | 3.1139 | 3.4825 |
| Withdraw (ms) | 128 | 3.1274 | 3.5326 | 3.1081 | 4.1505 |
| Inventory (ms) | 128 | 0.3647 | 0.4442 | 0.3705 | 0.4668 |
| Sell Rat Leather (ms) | 128 | 3.0792 | 3.3402 | 3.0724 | 3.3043 |
| Inventory after sale (ms) | 128 | 0.3376 | 0.4109 | 0.3417 | 0.4261 |
| Ready (ms) | 8 | 0.6163 | 0.8253 | 0.6476 | 0.7890 |
| First tanning response (ms) | 8 | 1.1113 | 2.2523 | 1.1502 | 2.1142 |
| Process elapsed (ms) | 8 | 563.2755 | 588.0087 | 560.0196 | 622.5349 |
| Server peak (KiB) | 8 | 2028.0 | 2032 | 2028.0 | 2032 |

Both runs used eight new Linux game processes on CPUs 14 and 15. Each opened twenty prepared named characters at a fixed clock. The first four cycles warmed the process. A cycle read the Tanning page, made nine or ten pieces of Rat Leather, opened Storage, deposited three, withdrew all three, read Inventory, sold two and read Inventory again. The last read shows the result of a sale in the same running process. Startup and restart checks are separate.

Each process made 190 leather from 380 pelts and paid 950 turns across the twenty characters including warmups. The driver checked each intermediate save against its prediction. A ten-piece batch reached Tanning level two. Replaying an old action after the timed section could not charge the player again. The supplies are synthetic. The [two-mouse example](../../checks/artisan_restart.py) separately exercises collecting both pelts in combat.

Each request time covers connecting over loopback and reading the entire response. Process elapsed time includes checking pages and files. Server peak is Linux VmHWM. With eight processes the nearest-rank p95 is the largest sample. No browser rendering, remote database or multiplayer service is timed. The numbers cannot establish a speedup over the original online service.
