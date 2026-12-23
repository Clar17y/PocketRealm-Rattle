# Beyond Forest Edge

Keep the [seeded map and travel rules](../atlas/CONTRACT.md) and use the [world catalog](../roster/src/lib.rt) from the pinned PocketRealm revision. Extend the single-character, default melee profile. Carry earlier discoveries and the active equipment, XP, recovery, health and backpack through journeys. Do not invent a character level requirement to enter a known zone.

## Travel and exploration

A paid wilderness departure rolls every turn for a 4% encounter before resolving any of them. Use the origin's unlocked pool, its weights and the original prefix and role draws. Exploration uses a separate six-event tape and a tier displacement roll. Keep resolution decisions and draw cursors distinct from the pre-rolled tape. Track progress independently for each of the nine wilderness zones. Unlock tiers at 0%, 25%, 50% and 75%. Exploring at a lower tier still produces encounters but pauses progress. Only played turns count. Use departure progress to check exit eligibility and reveal outstanding neighbors at completion. A town has no wilderness track.

## Combat and resources

Apply prefix and role scaling in the original order. Resolve the pinned templates, rotations, spells and short-lived effects, including the order of physical and magical damage, evasion, critical strikes, hit-based wear, healing, stamina, mana and the round limit. Carry exact combat pools between ambushes. Keep gold loss, paid turns, refunds and survival effects separate from simulated training. A failed or stale submit must not reroll or debit the player. Ordinary travel cannot make an inaccessible boss or expedition-only foe an ordinary spawn.

Select resources from the current zone only. Check the required gathering skill on use. Preserve the independent discovery time, capacity, yield, bonus gem, skill progression and remaining quantity for each node. Town and invalid-zone actions cannot harvest those nodes.

## Checks

Compare native code against the [original game engine](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src), [seed](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data) and [services](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services). Check bad inputs, every zone and spawn tier, time and threshold boundaries, fractional pools, role and prefix combinations, death, escape, loss of equipment bonuses and repeated returns. Keep original comparisons for Forest Edge and earlier campaigns. Report separately which calculations, storage transitions and playable routes have actually run.
