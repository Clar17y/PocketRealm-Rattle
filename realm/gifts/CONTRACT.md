# Collect one legendary item for each family

The [original achievement service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/achievementService.ts) creates the item in the claim transaction. The [family definitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/achievementDefinitions.ts) connect each of nineteen achievements for 5,000 kills to a distinct [piece of equipment](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/items.ts). Extend the local game so the owner can collect and use each reward.

## Delivery and retirement

Only an earned and unclaimed family award grants a piece. A claim must use the actual definition, the actual player and the next free serial. One successful command persists the claim, the issued identity and precisely one carried, unequipped, unbound, legendary copy. No bonus roll, random draw, automatic sale, diversion to storage or charge is allowed. The original creates the item even when the inventory is full. Ordinary restrictions on later actions still apply.

The family's zero-based index i is 0 through 18. Its award number is 54 + 3i and its kind is 144 + i. Check this against the pinned tables. For the one-based serial s from 1 through 3,000,000 the item number is 1,000,000,000 + 1,000(s − 1) + 5(144 + i). Refuse unrelated awards, mismatched definitions, invalid serials, exhausted revision or save space, duplicate claims, unearned claims and stale commands. Preserve all earlier bytes on refusal. A lost reply or restart must never create a second piece.

Keep the issue record, including original serial, revision and time, after retirement. Reject a live gift with the wrong identity, slot, rarity, bonuses, condition or source. No other copy can reuse that serial. Retirement of a gift cannot stand in for a vanished craft, drop, starter or Forge sacrifice. A battle may retain a discarded piece in its recorded departure, but never a reward issued after the recorded departure time. Preserve existing time precision and report any limits when instants tie.

## Wear and combat

Each reward begins at the effective maximum of 200 durability. The Bandit Lord's Blade requires Melee 30 to equip. Carrying it requires no training. Apply ordinary equip, swap, working stats, wear, breakage, repair, removal, storage, discard and refusal rules. The blade still selects melee when broken. The original sale price is zero and attempts to sell must fail. A legendary piece cannot be upgraded. A reroll needs a second copy of the same kind and rarity. No such second gift can be made here.

Exercise all equipment positions represented in the awards. Independently establish numeric bounds when combined with earlier gear, crafted items, the Forge and earned attributes. Include a health bonus over 32, health after removal, a broken hand, direct fights, active templates, ambushes and site battles. Preserve skill and attack selection, ordered stats and earlier save formats.

## Evidence

Compare all nineteen awards and their original effective defaults. Test the 4,999 to 5,000 transition, competing claims, lost replies, restart, corruptions, retirement and continued play. Identify any supplied history, inaccessible producer or untested combination. Separate native proof obligations from tested application behavior. Bind measured inputs, repeated timings and build attempts to the verified program. Keep the original game and real characters untouched.
