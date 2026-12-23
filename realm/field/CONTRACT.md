# Millbrook and Forest Edge

This local save continues a character with the first neighboring zone and three known resources. Retain the original [travel service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.ts), [gathering service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts), [skill awards](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/xpService.ts) and [selling](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sellService.ts) as independent references. Keep the prior revision and compare-before-save rule for every write. The original service can write XP and gems separately. The local application can stage all results in its one private save before replacing it.

## Location and time

Millbrook is location 0. Forest Edge is 1. Begin at 0 with previous location 0. Both zones are discovered and connected. Only a different destination is allowed. Refuse travel during recovery. On departure from town the destination cost is 50 turns. Check the game's free return path first. A move to the previous location costs no turns. On any move, the old location becomes the previous one. Consequently even a second outward journey can be free. There are no other wild destinations in this slice and the return to Millbrook always follows the free path. Training and sales require town. Gathering requires the forest. Use an active season with no expedition, guild, shop buffs, equipment bonuses, event modifiers or other items.

On first entering the forest the fixture gives the player one known node of each of the three [seeded kinds](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/resources.ts). Each starts with 80 units, the top of the original initial range. Finding these nodes is fixture setup. Do not grant them again on a page load, return or restart. Subtract previously unaccounted decay. Target decay is floor of elapsed milliseconds divided by 3,600,000 and then multiplied by 0.65, preserving binary64 operations before taking the floor. Subtract the nonnegative increase since the last accepted gather and saturate at zero. A vanished node cannot be used. An unsuccessful local action never rewrites the save, even if the original service would clean up a depleted row.

## Resources, stacks and awards

| Node | Material | Skill | Additional item |
|---|---|---|---|
| 0 | Copper Ore | Mining | Rough Ruby |
| 1 | Oak Log | Woodcutting | Tree Resin |
| 2 | Forest Sage | Foraging | Raw Amber |

All require level one. Each 30 turns buys one action. An offer of 30 through 95,040 turns is a ceiling on spend. Use the [gathering calculation](../../events/CONTRACT.md) with an event multiplier of one. Effective yield per action is one plus the surplus skill levels times 0.1, then multiplied by 1.1 for an active Champion. Keep the exact order and floor once per batch. Do not charge for extra actions after exhausting a node. Spend through the [bank rule](../../bank/CONTRACT.md) including progress. Use one draw per action for the checked [gem chance](../../rolls/CONTRACT.md), using skill level before this grant and zero luck. A reproducible unsigned 32-bit generator starts at 12345. For each draw, multiply by 1,664,525 and add 1,013,904,223 with wraparound, then divide the new word by 4,294,967,296. Preserve the final word only on success.

Award five raw XP per action through the [gathering XP rules](../../progression/CONTRACT.md) with zero guild and shop boosts. Keep a 12-hour window for each skill, one point per skill level gained, the character's 30% share per batch and its earned attribute points. The displayed level is derived from total XP. Use UTC and handle timestamps as elapsed milliseconds from the previous reset. Reject backward clocks and intervals outside the checked range.

The six available stack types fit the starter backpack. Start with none and zero gold. Each material or gem is an owned, common, unbound, unequipped tier-one stack. A positive sale no larger than the stock consumes the selected quantity and adds the [original price](../../sales/CONTRACT.md) of one gold per unit. Refuse a write that would exceed the signed storage limit. No real economy or external account is used.

The new fields extend the initial local snapshot. A valid PR1 snapshot opens with empty field progress. It is upgraded on the first successful change. Preserve its adventurer, training log, cooldown and revision, and refuse malformed or stale input without overwriting a previous save. Independent observations cover these game paths. They do not prove all routes, discovery, live services or multiplayer locking.
