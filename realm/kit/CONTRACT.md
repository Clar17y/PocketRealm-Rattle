# Usable Forest Edge equipment

The adventurer can wear the four pieces of equipment found in caches and site chests. Preserve the [seeded templates](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/items.ts) and [equipment service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/equipmentService.ts). Keep the active season, no guild or world effects, unallocated attributes except five vitality and the default Light Attack template. Equipment is local to this adventurer.

| Item and slot | Requirement | Base stats | Initial durability |
|---|---|---|---:|
| Rat Hide Gloves, gloves | Character 1 | +2 attack, +1 dodge | 60 |
| Spider Silk Belt, belt | Character 1 | +3 health, +2 dodge | 60 |
| Boar Hide Boots, boots | Character 1 | +2 armor, +2 health | 60 |
| Boar Tusk Mace, main hand | Melee 8 | +10 attack, +1 armor | 90 |

## Ownership and use

Each grant is a separate instance of the original rarity and full template durability. Do not invent random bonuses. Existing saves have aggregate counts by template and rarity. Migrate them without dropping duplicates. Keep a stable local identity for each touched item. The first item in a slot is displaced back into the backpack on replacement. Equipping and removing are forbidden while recovering. A broken item can occupy a slot but contributes no stats. The fully functioning set gives +12 attack, +3 physical defense, +5 health and +3 dodge. Magic defense, accuracy bonus and maximum stamina and mana are unchanged.

Use the active bonuses in health reads, rest and potions, direct hunts, exploration and one-room combat. Preserve the original's snapshots and rounding. Equipping health gear is not itself a heal. Unequipping can reduce the displayed HP below an untouched stored value. Use the current cap for the next relevant write. Recovery costs the amount saved at knockout. Capture the combat inputs needed to reopen a log after changing or losing gear. Keep the original light attack selection, including when unarmed. Freeze the combat preparation for a journey and apply the original order of wear and settlement.

## Wear, repair and sales

Use [hit-based degradation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/durabilityService.ts). Each attacking weapon takes wear based on player hits. Each equipped armor piece takes wear based on enemy hits. Start at 0.03 per hit, apply the original encounter multiplier and binary64 rounding to two decimal places. Regular direct opponents have multiplier one, prefixed or elite encounters 1.5. Site wear uses the original raid hit counts and site multiplier. Charge wear even on losses. Warn on crossing 10% while functional, and remove bonuses on breakage.

A [repair](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/repairService.ts) at full durability spends no turns or draws. Otherwise one armor piece costs 50 turns, or 75 when broken. The mace costs 75, or 113 when broken. Use one draw to lower maximum durability by at least one and at most five, four, three, two or one points from common through legendary. Refill to the new maximum. Zero maximum destroys the instance and clears its slot. Roll back an unpaid repair. Follow the actual [sale service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sellService.ts), including the item-level binding flag and zero-price checks. The three armor templates have zero base price. An unbound, unequipped mace has base price 20 before rarity and wear.

## Compatibility and evidence

Keep all earlier campaign versions readable, with unchanged bytes on reads, failures and stale actions. Persist each accepted operation once. Verify earlier room, hunt, ambush, workshop and recovery behavior without gear. Compare against pinned helpers with real item stats and test duplicate grants, swap, skill threshold, damage, wear, break, repair, sale, save migration, stale forms and retained replay inputs. Document the local projection of capacity, unclaimed rewards and deferred features. No production database or real account is involved.
