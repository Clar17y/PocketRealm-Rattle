# An original first day in a separate campaign

Implement the character created by the [registration and season services](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts), with the [starter discoveries](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneDiscoveryService.ts) and [database defaults](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma). Existing players can start another local character without overwriting the current one. The original local campaign remains at its old URLs. Keep the old save formats intact and the original online service untouched.

## Creation and discovery

Accept a free character name of 3 to 32 ASCII letters, digits or underscores in the local realm. Reject a duplicate. Initialize a distinct player with the following original state in one durable write. A read, refusal, interrupted write or repeated request cannot create an incomplete campaign, duplicate a reward or overwrite an existing name.

* Level one, no character XP or gold, all six attributes at zero, five attribute points to allocate. Keep these separate from talent points. All fifteen original skills begin at level one with no XP. The initial skill windows and resource clocks start at creation.
* Store 86,400 turns and zero fractional progress. Show the free 64,800 cap and use the existing service rules on spending. Begin with 100 HP, 100 stamina, 50 mana, no recovery and no activity history.
* Equip the common Wayfinder Buckler in the off hand with 40 durability, +7 accuracy and +4 maximum HP. Health reads as 100 of 104 on creation. No weapon or other possession is granted. Kessa's choice remains separate.
* Start at Forest Edge. Millbrook is home and the previous location. Discover the original town and adjacent region. Seed a Copper Ore deposit and an Oak Log deposit with six capacity each and one small site containing a single ordinary, unprefixed Field Mouse. No other deposits, site, prior journey or hunt. Do not recreate the gifts on return.

## Actions and continuity

The adventurer can allocate any of the five points, even the last, while keeping Vitality at zero. Use the character's actual health, recovery and equipment effects, including when unequipping, breaking, replacing or discarding the buckler. Preserve historical results after a change. Test unarmed, melee, ranged and magic. Keep single-mouse discoveries distinct from randomly generated sites. Support the real tutorial welcome and skip behavior, and disclose which later tutorial activities are playable. Do not claim completion of an unavailable step.

Keep prior characters and their five preassigned Vitality. Opening an absent named character for a read or action identifies the missing player with HTTP 404 and creates nothing. Opening a named character must not redirect a second tab or change the recipient of an old form. An action addressed to one player cannot consume a different player's turn, item or revision. Names are local identifiers, never credentials. This stage remains on the private loopback listener. It introduces no online login, credentials, account isolation from other local users or multiplayer.

## Evidence

Compare the initial state against pinned service calls with a fixed clock and isolated data. Exercise restart, valid and invalid names, same-name submissions, distinct campaigns at the same revision, copied forms, malformed save files, old games, first spend, initial skill windows, empty logs, item loss, travel and clearing the starter site. Check both displayed state and persisted bytes. Keep the proof boundaries, operational costs and deployment limits visible.
