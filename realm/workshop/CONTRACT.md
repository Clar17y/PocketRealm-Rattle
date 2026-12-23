# Processing and alchemy in Millbrook

Follow the [seeded recipes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/recipes.ts), [crafting service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts), [consumable service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/consumableService.ts) and [sale service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sellService.ts). The [first two zones](../field/CONTRACT.md) supply exactly these seven stackable recipes using the six available Forest Edge materials. Equipment rolls, recipe unlocks, other ingredients, guilds, buffs, achievements and external effects remain outside this step.

| Code | Input | Output | Skill | Raw XP | Sale each |
|---|---|---|---|---:|---:|
| 0 | Copper Ore | Copper Ingot | Refining | 8 | 1 |
| 1 | Oak Log | Oak Plank | Refining | 8 | 1 |
| 2 | Forest Sage | Minor Health Potion | Alchemy | 6 | 2 |
| 3 | Forest Sage | Minor Stamina Potion | Alchemy | 6 | 2 |
| 4 | Rough Ruby | Cut Ruby | Refining | 6 | 1 |
| 5 | Tree Resin | Cut Resin | Refining | 6 | 1 |
| 6 | Raw Amber | Cut Amber | Refining | 6 | 1 |

Each output costs five turns and two units of its ingredient. All require level one. Millbrook has the necessary facilities. Forest Edge has none. Refuse crafting while recovering or outside town. Require a whole batch size from 1 through 99,999. No partial charge or partial order is allowed. Require all ingredients and enough turns for the full batch. All items stack, so at most thirteen occupied slots fit the base 24. Do not roll critical equipment bonuses for these outputs. Award the [XP grant](../../progression/CONTRACT.md) once per batch. Apply refining or alchemy window efficiency before the character award. Keep the other four skill clocks intact. The whole change commits once with the same form revision check as travel.

A Minor Health Potion restores up to 50 HP after passive regeneration. Reject missing inventory, knockout or already-full health. On success, remove one potion and record the new HP and current timestamp together. Do not touch turn or other pool clocks. The stamina potion is combat-only, even when stamina is low. It cannot be drunk from the backpack. The two supported zones permit out-of-combat health potion use. Sales remain restricted to town. Retain the [stack and gold limits](../field/CONTRACT.md) and never consume a stack for a failed sale.

The first accepted craft opens the next save format. Add the seven output counts in code order, then two skill records for refining and alchemy in that order. A previously valid older save must still load and keep its previous bytes on reads and refusals. Unused initial skills have no gains and start their clocks when the workshop opens. Preserve existing turns, resources, zone, random state, other inventory, XP, training history and cooldown. All player-facing actions run in the single Rattle executable.
