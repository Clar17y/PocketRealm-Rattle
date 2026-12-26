# A reroll wipes a boss stone, and the piece never gets another one

In a [private game](vex_restart.json), a character set a **Spiritstone** in Ethereal Robes and later rerolled them at the Forge. The roll replaced every bonus, also the four bonuses of the stone. Vex still listed the robes, but as **already applied**, and refused a second stone. The original [clears the bonuses](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts) in one place and remembers the [stone](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/vexExchangeService.ts) in another. We kept that result, and the Forge now warns before such a reroll. An upgrade keeps the stone.

We supplied the victories, trophies, gold and crafted pieces of this character. In two other games, three hunters earned their first trophies. The Alpha Wolf came by itself, fell after 31 rounds and left 4, 4 and 3 fangs. One hunter bought a **Wayfarer Aegis** and put it on. Another had the shield that every character starts with tempered. The Ancient Spirit fell after 32 rounds and left 2, 4 and 3 essences. These hunters were stronger, and one of them had the sword of that fight tempered.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Native decisions](../src/lib.rt) · [Trade record](../../app/src/trades.rt) · [Vex's page](../../app/src/vex_page.rt) · [Boss pages](../../app/src/boss_guide.rt)

## Six offers that never change

The [original definitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/vexExchangeDefinitions.ts) have no stock, rotation, purchase limit or place. Vex trades in every zone, also with a character who is recovering. The only limit belongs to the piece. It can be tempered once and can hold one boss stone.

The order of the checks decides which message a player sees. A new shield needs a free backpack slot before anything else is checked, even when paying would free one. The original's list of offers does not mention a full backpack. Our page shows a hint there and leaves the button enabled, because the refusal belongs to the trade.

## What a piece remembers

Upgrading a Wayfarer Aegis keeps the item, its rarity and its place on the arm, also below level 16. It removes the bonuses that the Forge gave it, but not the memory of its tempering. A tempered Wayfarer Aegis therefore becomes a Spiritbound Aegis with the ordinary 140 durability that can never be tempered.

Tempering sets the maximum durability to 120% of the template's, or leaves it alone if it is already higher. A crafted piece can be above that. It is then only repaired, and its one tempering is gone.

Boss gear that a player crafts is not soulbound in the original, only the recipe is. Both shields from Vex are, so they cannot be sold. They can still be used at the Forge, even as the piece that is given up.

## More health than the game allowed

The stronger shield, together with a stone in the staff and one in the robes, raises the largest sum of health that equipment can give. The original equipment service puts it at **137**, against 115 before. A character with 160 Vitality can then have 1,037 HP. Six native libraries allowed only 128. We raised that limit for [equipment](../../outfit/src/lib.rt), [fighting styles](../../styles/src/lib.rt), [recovery](../../rest/src/lib.rt), [hunts](../../frontier/src/lib.rt), [rooms](../../arena/src/lib.rt) and [boss rounds](../../bossfight/src/lib.rt). No other stat passes a limit.

Each sum is the best for its own stat, so no single set of equipment reaches all of them.

A character's own file may show more than 1,028 HP only after a trade. The party's shared file of boss fights cannot see who has traded. It accepts 1,037 HP for every fighter.

Fourteen older comparisons that use these libraries gave the same recorded results again. The comparisons for [recovery](reward_replay.json) and [boss rounds](bossfight_replay.json) used to end at 128 and 1,028. Here they go up to the new limits and still agree with the original.

## One count of victories

The World Bosses pages and the Boss Damage ranking read the records that the boss fights already keep. A character's own file has the victories. The party's shared file has the damage and the rounds survived. Nothing is counted a second time.

The ranking lists everyone who ever paid for a place in a fight, also with zero damage.

The original has a second list of a boss's moves, on the page of the ordinary monster with the same name. It shows as many rounds as the player has survived. A victory over the boss is no kill of that monster, so this list needs an ordinary kill first. Its counter follows the last round survived and can show more rounds than the rotation has. We kept both and put the list on the World Bosses page.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Trades](vex_replay.json) | 39,060 decisions about a purchase with 9 reasons to refuse it, and 320 lists of offers |
| [Effects](vex_replay.json) | 288 new and 192 upgraded shields, 672 temperings and 384 stones |
| [Durability](vex_replay.json) | 1,104 maximum durabilities across the catalogue |
| [Boss pages and ranking](vex_replay.json) | 18 pages, 14 moves of the bosses and 90 rankings |
| [Worn equipment](vex_outfit.json) | 825 totals with 366 stones, 318 shields and 463 broken pieces |
| [Forge](vex_forge.json) | 8 upgrades, 26 rerolls and 4 refusals with both shields |
| [Health and recovery](reward_replay.json) | 1,267 states of a character, with up to 137 health from equipment |
| [Boss rounds](bossfight_replay.json) | 189 rounds with 4,042 turns of members, who have up to 1,037 health |
| [Private games](vex_restart.json) | 16 trades, 17 refusals for 12 reasons, 1 failed upgrade that takes two shields, 2 hunts, 128 starts and 229 pages |
| [Earned trophies](vex_restart.json) | 11 fangs after 31 rounds and 9 essences after 32 rounds, each for 3 hunters |
| [Interrupted trade](vex_restart.json) | At least 6 kills while the new save file was being written, and others before and after the trade |
| [Damaged records](vex_restart.json) | 44 altered saves, all refused at the start |

The [reference](../../checks/vex-reference.mjs) runs the pinned original services on data held in memory. The [trade comparison](../../checks/vex_replay.mjs) covers every offer with amounts just below, at and above the price, trophies split between backpack and storage, all orders of two failures, and every weapon and armor template as the target. The [equipment comparison](../../checks/vex_outfit.mjs) adds stones and shields to the original's own totals, and the [Forge comparison](../../checks/vex_forge.mjs) puts both shields on either side.

The [HTTP driver](../../checks/vex_restart.py) asks the original what each trade does and compares the page and the complete save file after it. One member takes every offer, with a restart in between. The driver also sends stale, repeated and damaged forms, another member's form, two copies of one form at the same moment and a form whose sender does not wait for the answer. The character then hunts with the blade and its stone, the stronger shield and tempered gauntlets. In another game, a mage buys two Spiritstones, one for a staff and one for robes, and hunts with both. The original fights the same rounds with the same health and wear. Its blows would differ without any one of these stones or without the shield. It also repairs the blade and the gauntlets to the same durability for the same turns. A single campaign can open the page but cannot pay.

The driver also kills the game at random moments of one trade until it has seen both an untouched character and a finished purchase. To catch at least 6 interruptions with a temporary file still beside the old save, it can also stop the game just before the file replacement. Each time, the next start found either the old character or the finished trade. The same form then paid once, or was refused because it had already paid. No answered trade was lost. A trade replaces one character file in one step, so it needs no recovery of its own. These tests stop the game, not the computer. We did not test a power failure.

Earned trophies paid for a new shield and for both temperings. The hunters began with supplied levels, gold and weapons. For the stronger shield and both stones, the trophies, the earlier victories, the boss recipes and the crafts were supplied. The stand-in for the original's database cannot roll back, so a trade that fails halfway there was not compared. Later an agent played an earlier build of this release as a group of three, partly in a real browser that was 390 or 1,280 pixels wide. All three members earned both shields. One set a Fangstone, and one made a Spirit Staff from trophies and set a Spiritstone in it. That play test is not among the recorded checks.

Agents also reviewed the code of an earlier build. That is not among the recorded checks. They found that a failed upgrade at the Forge that takes two shields from Vex could not be saved, so the game refused it. One of the private games now covers this case.

The times for groups of 2, 8 and 32 members are [below](#measured-cost).

## Proof coverage

The compiler checks the [named rules](../specs/Lib.antt) for every input. They cover the offers and prices, the order of the refusals, tempering, the state of a stone and the boss pages. An accepted purchase takes exactly its price in gold and in trophies. The new health limits are proved in the [recovery library](../../rest/src/lib.rt). The list of suitable pieces, the saved record and the pages rest on the [application tests](../../app/src/trades.rt) and the comparisons above. Nothing here proves that a whole campaign is saved correctly.

All 40 new deliberate faults were refused, 35 of them with a printed counterexample. For the other five the checker names the broken rule. Of the 40, 33 break a rule of Vex, four one of the equipment, two one of the Forge and one the use of materials. The two for the Forge take the place of two older ones, because the Forge now accepts both shields. The [fault runs](../../checks/controls.py) also refused the 52 older faults in the Forge, the equipment, the workshop and the boss rounds.

## Measured cost

Four areas were released together. They share one program, one build and one full check. The other three areas are the accounts, the casino and the zone events.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/078a20c834fbecd4ee990aec7f3e1f1d50b0c900) and its tests took 296.51 seconds with the existing compiler and cache and reached 11,089,692 KiB. No other build ran at that time. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/5532619652eabd4b50cf123b57d611c8b01245af) took 7.78 seconds, mostly from the cache, and gave the same binary. All 916 tests across 59 targets passed, including 355 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 3,147,248-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 966 inputs and the records of all six comparisons and game runs above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 51 parts and ran up to 4 at once. They finished in 2,634.65 seconds. Added together, the parts ran for 10,470.69 seconds. The largest process reached 2,558,284 KiB. Together they rejected all 559 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. The comparison of the two binaries, the use of the cache, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/vex_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Vex's six offers, 2 members (ms) | 40 | 0.4489 | 0.5643 | 0.4686 | 0.5750 |
| Vex's six offers, 8 members (ms) | 160 | 0.3911 | 0.5529 | 0.3984 | 0.5399 |
| Vex's six offers, 32 members (ms) | 640 | 0.3783 | 0.4790 | 0.3846 | 0.4864 |
| Boss pages, 2 members (ms) | 40 | 0.3390 | 0.4140 | 0.3507 | 0.4446 |
| Boss pages, 8 members (ms) | 160 | 0.3429 | 0.4227 | 0.3502 | 0.4310 |
| Boss pages, 32 members (ms) | 640 | 0.3383 | 0.4122 | 0.3399 | 0.4213 |
| Boss Damage ranking, 2 members (ms) | 40 | 0.3488 | 0.4500 | 0.3367 | 0.4182 |
| Boss Damage ranking, 8 members (ms) | 160 | 0.3845 | 0.4587 | 0.3901 | 0.4718 |
| Boss Damage ranking, 32 members (ms) | 640 | 0.6083 | 0.7138 | 0.6072 | 0.7207 |
| Trade, 2 members (ms) | 40 | 3.3258 | 3.9109 | 3.1449 | 3.6189 |
| Trade, 8 members (ms) | 160 | 3.1613 | 3.9293 | 3.0553 | 3.6802 |
| Trade, 32 members (ms) | 640 | 3.0409 | 3.5097 | 3.0039 | 3.4779 |
| Start after the trades, 2 members (ms) | 20 | 2.1723 | 2.3167 | 2.1655 | 2.3423 |
| Start after the trades, 8 members (ms) | 20 | 2.9023 | 3.5601 | 2.9327 | 3.5692 |
| Start after the trades, 32 members (ms) | 20 | 5.7129 | 6.1839 | 5.6655 | 6.3071 |

In each run, each group size starts 20 times. Every member knows both bosses and carries twenty blades that could hold a Fangstone. Each of them opens the three pages and has a stone set in one blade. Then the game starts once more. This is measured from launching the program until it has printed its address and been stopped again. These are local requests, one after another. They say nothing about a public server.
