# Take an active template on a journey

A player can take the same rotation from a [direct hunt](../tactics/CONTRACT.md) into Forest Edge exploration, exploration in the wider world and travel between zones. Follow the [original exploration service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts), [travel service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.ts) and [template engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateCombatEngine.ts). The local game has no guild, shop buffs or active world events.

## Each fight starts again at step one

Keep the journey's departure statistics, working equipment, physical hand, unlocked actions and ordered slots. Use the actual preparation even if a later fight takes place after a skill increase or a piece breaks. Begin every encounter with a new opponent. Apply the prefix before promoting an elite, with the same intermediate rounding and chances. Preserve selection of the mob's rotation, initiative, the exact random cursor, lethal interruption costs, damage, effects, condition semantics and hit counts.

Carry HP and unrounded binary64 stamina and mana to the next encounter. Reset the slot counter, effects, sickness and contribution counters. Start with the carried potion supply, across all fourteen types. Use the remaining stock from one ambush to the next. A stashed potion and an item the player found along the way are outside that initial pool. Apply the true costs to the bag without double consumption. Use the earlier automatic path where the local campaign has no custom template and preserve all legacy histories.

## Charge and settle a whole trip

Preserve the existing upfront turn charge, event sampling order, loot, discoveries, bestiary and refund on an interrupted trip. For each victory award Melee, Ranged and Magic according to that fight's actual damage and costs, including the zero-weight fallback and original remainder order. Apply efficiency and character XP floors separately on every individual grant. Keep rewards already earned and potion costs already paid on defeat or draw. Both kinds of non-victory lead to flee or knockout. Retain surviving enemy health for exploration, with travel following its own rule. Use the original resource write time and integer conversion at journey end.

Retain independently inspectable records of what the template did on each of the three journey paths. Show the actions used, potions, gains and outcome. For each replayable ambush show both fighters' maximum HP at the time. An older summary may lack these fields. Preserve direct hunt replays and room histories. Editing templates, resetting talents, changing equipment or starting another activity must not rewrite a finished trip. Validate every newly stored identifier, count and payment. Keep the 64 KiB campaign bound, directory lock and single revision per accepted proposal. A refusal leaves all rows and the cursor intact.

## Evidence

Compare native and original combat using identical choices and draws. Include every eligible action and opponent represented by the fixture, all prefixes, elite scaling, fractional exhaustion, repeated fights with limited stock, unavailable actions and terminal effects. Check mixed awards including character rounding across several wins. Exercise all three controllers on saved games and through HTTP, including restart, competing forms, ignored replies, stale requests, missing stock, subsequent actions and corrupt histories. Include old and named profiles and working, broken and crafted equipment. Label synthetic encounter setups and distinguish formally checked numerical rules from integration checks. Measure actual requests and publish the limitations.

Sites, dedicated training, guild expeditions, player battles and shared boss fights have their own preparations and engines. This contract covers solo exploration and travel.

## Later areas, 27 December 2026

The text above stays as it was agreed. The game has [guilds](../guilds/CONTRACT.md), scrolls from the [quest shop](../shop/CONTRACT.md) and [world events](../worldevents/CONTRACT.md) now. All three can change these fights, and their contracts say how.
