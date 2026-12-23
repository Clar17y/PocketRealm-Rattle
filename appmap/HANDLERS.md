# HTTP handlers in the pinned game

These 278 method and path pairs link to the original declarations. A declaration does not establish that a request is reachable, authorized or ported. See the [application map](README.md) for the limits of this inventory.

## / (3)

| Method | Source |
|---|---|
| GET | [`/health`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/health.ts#L40) |
| GET | [`/health/live`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/health.ts#L14) |
| GET | [`/health/ready`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/health.ts#L22) |

## /api/v1/achievements (5)

| Method | Source |
|---|---|
| GET | [`/api/v1/achievements`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/achievements.ts#L21) |
| GET | [`/api/v1/achievements/title`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/achievements.ts#L43) |
| GET | [`/api/v1/achievements/unclaimed-count`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/achievements.ts#L28) |
| POST | [`/api/v1/achievements/:id/claim`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/achievements.ts#L35) |
| PUT | [`/api/v1/achievements/title`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/achievements.ts#L53) |

## /api/v1/admin (38)

| Method | Source |
|---|---|
| GET | [`/api/v1/admin/analytics/balance`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/diagnostics.ts#L30) |
| GET | [`/api/v1/admin/analytics/latency`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/diagnostics.ts#L36) |
| GET | [`/api/v1/admin/analytics/latency/actions`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/diagnostics.ts#L42) |
| GET | [`/api/v1/admin/events/active`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/events.ts#L30) |
| GET | [`/api/v1/admin/events/templates`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/events.ts#L26) |
| GET | [`/api/v1/admin/items/templates`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/items.ts#L13) |
| GET | [`/api/v1/admin/mob-families`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/world.ts#L46) |
| GET | [`/api/v1/admin/mobs`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/events.ts#L57) |
| GET | [`/api/v1/admin/premium/purchases/:playerId`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L80) |
| GET | [`/api/v1/admin/resource-nodes`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/world.ts#L64) |
| GET | [`/api/v1/admin/scheduler-status`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/diagnostics.ts#L25) |
| GET | [`/api/v1/admin/seasons`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/seasons.ts#L23) |
| GET | [`/api/v1/admin/zones`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/world.ts#L30) |
| POST | [`/api/v1/admin/boss/spawn`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/events.ts#L62) |
| POST | [`/api/v1/admin/encounter/spawn`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/world.ts#L52) |
| POST | [`/api/v1/admin/events/:id/cancel`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/events.ts#L47) |
| POST | [`/api/v1/admin/events/spawn`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/events.ts#L35) |
| POST | [`/api/v1/admin/expedition/fill`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/guild.ts#L26) |
| POST | [`/api/v1/admin/expedition/reset-cooldowns`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/guild.ts#L21) |
| POST | [`/api/v1/admin/guild/treasury`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/guild.ts#L15) |
| POST | [`/api/v1/admin/items/grant`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/items.ts#L20) |
| POST | [`/api/v1/admin/player/attributes`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L127) |
| POST | [`/api/v1/admin/player/level`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L95) |
| POST | [`/api/v1/admin/player/xp`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L121) |
| POST | [`/api/v1/admin/premium/grant`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L86) |
| POST | [`/api/v1/admin/resource-nodes/spawn`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/world.ts#L70) |
| POST | [`/api/v1/admin/seasons`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/seasons.ts#L28) |
| POST | [`/api/v1/admin/seasons/:id/activate`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/seasons.ts#L39) |
| POST | [`/api/v1/admin/seasons/:id/bootstrap`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/seasons.ts#L34) |
| POST | [`/api/v1/admin/seasons/:id/end`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/seasons.ts#L44) |
| POST | [`/api/v1/admin/seasons/:id/evaluate-rewards`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/seasons.ts#L49) |
| POST | [`/api/v1/admin/seasons/:id/merge`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/seasons.ts#L54) |
| POST | [`/api/v1/admin/set-skill-level`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L101) |
| POST | [`/api/v1/admin/set-skill-levels`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L111) |
| POST | [`/api/v1/admin/tokens/grant`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L133) |
| POST | [`/api/v1/admin/turns/grant`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/player.ts#L74) |
| POST | [`/api/v1/admin/zones/discover-all`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/world.ts#L35) |
| POST | [`/api/v1/admin/zones/teleport`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin/world.ts#L40) |

## /api/v1/auth (14)

| Method | Source |
|---|---|
| GET | [`/api/v1/auth/characters`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L43) |
| GET | [`/api/v1/auth/season-archives`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L47) |
| POST | [`/api/v1/auth/change-email`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L79) |
| POST | [`/api/v1/auth/change-password`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L83) |
| POST | [`/api/v1/auth/forgot-password`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L71) |
| POST | [`/api/v1/auth/join-season`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L55) |
| POST | [`/api/v1/auth/login`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L35) |
| POST | [`/api/v1/auth/logout`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L59) |
| POST | [`/api/v1/auth/refresh`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L39) |
| POST | [`/api/v1/auth/register`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L31) |
| POST | [`/api/v1/auth/resend-verification`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L67) |
| POST | [`/api/v1/auth/reset-password`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L75) |
| POST | [`/api/v1/auth/switch-player`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L51) |
| POST | [`/api/v1/auth/verify-email`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.ts#L63) |

## /api/v1/bestiary (3)

| Method | Source |
|---|---|
| GET | [`/api/v1/bestiary`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L29) |
| GET | [`/api/v1/bestiary/bosses`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L164) |
| GET | [`/api/v1/bestiary/expeditions`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L158) |

## /api/v1/boss (5)

| Method | Source |
|---|---|
| GET | [`/api/v1/boss/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/boss.ts#L153) |
| GET | [`/api/v1/boss/:id/round/:num`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/boss.ts#L259) |
| GET | [`/api/v1/boss/active`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/boss.ts#L91) |
| GET | [`/api/v1/boss/history`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/boss.ts#L133) |
| POST | [`/api/v1/boss/:id/signup`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/boss.ts#L206) |

## /api/v1/casino (5)

| Method | Source |
|---|---|
| GET | [`/api/v1/casino/roulette/history`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L77) |
| GET | [`/api/v1/casino/roulette/round`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L54) |
| GET | [`/api/v1/casino/roulette/stats`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L82) |
| POST | [`/api/v1/casino/exchange`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L35) |
| POST | [`/api/v1/casino/roulette/bet`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L59) |

## /api/v1/chat (2)

| Method | Source |
|---|---|
| GET | [`/api/v1/chat/activity/npc-reaction`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/chat.ts#L40) |
| GET | [`/api/v1/chat/history`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/chat.ts#L23) |

## /api/v1/combat (10)

| Method | Source |
|---|---|
| GET | [`/api/v1/combat/logs`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/logs.ts#L61) |
| GET | [`/api/v1/combat/logs/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/logs.ts#L303) |
| GET | [`/api/v1/combat/logs/:id/fights`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/logs.ts#L236) |
| GET | [`/api/v1/combat/sites`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/sites.ts#L78) |
| POST | [`/api/v1/combat/sites/:id/abandon`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/sites.ts#L347) |
| POST | [`/api/v1/combat/sites/:id/auto-resolve`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/sites.ts#L371) |
| POST | [`/api/v1/combat/sites/:id/round`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/sites.ts#L476) |
| POST | [`/api/v1/combat/sites/:id/start-room`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/sites.ts#L419) |
| POST | [`/api/v1/combat/sites/abandon`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/sites.ts#L329) |
| POST | [`/api/v1/combat/start`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/start.ts#L12) |

## /api/v1/crafting (6)

| Method | Source |
|---|---|
| GET | [`/api/v1/crafting/recipes`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/recipes.ts#L14) |
| POST | [`/api/v1/crafting/craft`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/craft.ts#L13) |
| POST | [`/api/v1/crafting/forge/reroll`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts#L310) |
| POST | [`/api/v1/crafting/forge/upgrade`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts#L45) |
| POST | [`/api/v1/crafting/salvage`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/salvage.ts#L32) |
| POST | [`/api/v1/crafting/salvage/batch`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/salvage.ts#L204) |

## /api/v1/discord (32)

| Method | Source |
|---|---|
| DELETE | [`/api/v1/discord/link`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L174) |
| GET | [`/api/v1/discord/duels/:duelId/replay`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L217) |
| GET | [`/api/v1/discord/items/lookup`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L277) |
| GET | [`/api/v1/discord/link`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L168) |
| GET | [`/api/v1/discord/links/unsynced`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L180) |
| GET | [`/api/v1/discord/mobs/lookup`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L284) |
| GET | [`/api/v1/discord/notifications/pending`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L409) |
| GET | [`/api/v1/discord/notifications/preferences`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L395) |
| GET | [`/api/v1/discord/resources/lookup`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L291) |
| GET | [`/api/v1/discord/support/tickets/:publicId/action-context`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L366) |
| GET | [`/api/v1/discord/support/tickets/unposted`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L337) |
| GET | [`/api/v1/discord/users/:discordUserId/profile`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L225) |
| GET | [`/api/v1/discord/users/:discordUserId/rank/:category`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L258) |
| GET | [`/api/v1/discord/users/:discordUserId/skills`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L247) |
| GET | [`/api/v1/discord/users/:discordUserId/turns`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L236) |
| GET | [`/api/v1/discord/wiki/search`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L270) |
| POST | [`/api/v1/discord/duels`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L194) |
| POST | [`/api/v1/discord/duels/:duelId/message`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L201) |
| POST | [`/api/v1/discord/duels/:duelId/resolve`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L209) |
| POST | [`/api/v1/discord/link`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L150) |
| POST | [`/api/v1/discord/link-codes`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L143) |
| POST | [`/api/v1/discord/links/:id/synced`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L187) |
| POST | [`/api/v1/discord/notifications/ack`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L416) |
| POST | [`/api/v1/discord/notifications/preferences`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L402) |
| POST | [`/api/v1/discord/reports`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L319) |
| POST | [`/api/v1/discord/support/tickets/:publicId/archive-thread`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L384) |
| POST | [`/api/v1/discord/support/tickets/:publicId/status`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L373) |
| POST | [`/api/v1/discord/support/tickets/:publicId/thread`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L355) |
| POST | [`/api/v1/discord/support/tickets/:publicId/triage-message`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L344) |
| POST | [`/api/v1/discord/xp/adjustments`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L305) |
| POST | [`/api/v1/discord/xp/messages`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L298) |
| POST | [`/api/v1/discord/xp/role-sync`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/discord.ts#L312) |

## /api/v1/equipment (3)

| Method | Source |
|---|---|
| POST | [`/api/v1/equipment/equip`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/equipment.ts#L37) |
| POST | [`/api/v1/equipment/init`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/equipment.ts#L126) |
| POST | [`/api/v1/equipment/unequip`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/equipment.ts#L87) |

## /api/v1/events (3)

| Method | Source |
|---|---|
| GET | [`/api/v1/events`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/worldEvents.ts#L23) |
| GET | [`/api/v1/events/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/worldEvents.ts#L49) |
| GET | [`/api/v1/events/zone/:zoneId`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/worldEvents.ts#L37) |

## /api/v1/expedition (15)

| Method | Source |
|---|---|
| GET | [`/api/v1/expedition/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L152) |
| GET | [`/api/v1/expedition/active`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L51) |
| GET | [`/api/v1/expedition/cooldowns`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L37) |
| GET | [`/api/v1/expedition/history`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L74) |
| GET | [`/api/v1/expedition/shop`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L134) |
| PATCH | [`/api/v1/expedition/:id/heal-target`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L314) |
| PATCH | [`/api/v1/expedition/:id/target`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L304) |
| POST | [`/api/v1/expedition/:id/abandon`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L295) |
| POST | [`/api/v1/expedition/:id/auto-resolve`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L260) |
| POST | [`/api/v1/expedition/:id/force-round`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L216) |
| POST | [`/api/v1/expedition/:id/force-start`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L209) |
| POST | [`/api/v1/expedition/:id/recover`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L322) |
| POST | [`/api/v1/expedition/:id/signup`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L200) |
| POST | [`/api/v1/expedition/launch`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L193) |
| POST | [`/api/v1/expedition/shop/purchase`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/expedition.ts#L143) |

## /api/v1/exploration (2)

| Method | Source |
|---|---|
| GET | [`/api/v1/exploration/estimate`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/exploration/estimate.ts#L18) |
| POST | [`/api/v1/exploration/start`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/exploration/start.ts#L11) |

## /api/v1/friends (19)

| Method | Source |
|---|---|
| DELETE | [`/api/v1/friends/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L98) |
| DELETE | [`/api/v1/friends/block/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L129) |
| DELETE | [`/api/v1/friends/mail/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L176) |
| GET | [`/api/v1/friends`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L92) |
| GET | [`/api/v1/friends/:id/profile`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L104) |
| GET | [`/api/v1/friends/block`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L135) |
| GET | [`/api/v1/friends/mail/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L170) |
| GET | [`/api/v1/friends/mail/inbox`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L150) |
| GET | [`/api/v1/friends/mail/sent`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L157) |
| GET | [`/api/v1/friends/mail/unread-count`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L164) |
| GET | [`/api/v1/friends/requests/incoming`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L66) |
| GET | [`/api/v1/friends/requests/outgoing`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L72) |
| POST | [`/api/v1/friends/:id/spar`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L112) |
| POST | [`/api/v1/friends/block`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L122) |
| POST | [`/api/v1/friends/mail`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L143) |
| POST | [`/api/v1/friends/request`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L52) |
| POST | [`/api/v1/friends/request/search`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L59) |
| POST | [`/api/v1/friends/requests/:id/accept`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L78) |
| POST | [`/api/v1/friends/requests/:id/decline`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts#L84) |

## /api/v1/game (1)

| Method | Source |
|---|---|
| GET | [`/api/v1/game/bootstrap`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/game.ts#L10) |

## /api/v1/gathering (2)

| Method | Source |
|---|---|
| GET | [`/api/v1/gathering/nodes`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/gathering.ts#L12) |
| POST | [`/api/v1/gathering/mine`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/gathering.ts#L18) |

## /api/v1/guild (27)

| Method | Source |
|---|---|
| DELETE | [`/api/v1/guild/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L95) |
| GET | [`/api/v1/guild`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L69) |
| GET | [`/api/v1/guild/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L82) |
| GET | [`/api/v1/guild/:id/contracts`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L202) |
| GET | [`/api/v1/guild/:id/log`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L165) |
| GET | [`/api/v1/guild/:id/projects`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L225) |
| GET | [`/api/v1/guild/:id/requests`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L119) |
| GET | [`/api/v1/guild/:id/specialization`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L271) |
| GET | [`/api/v1/guild/:id/upgrades`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L183) |
| GET | [`/api/v1/guild/search`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L75) |
| PATCH | [`/api/v1/guild/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L88) |
| POST | [`/api/v1/guild`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L62) |
| POST | [`/api/v1/guild/:id/demote`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L151) |
| POST | [`/api/v1/guild/:id/join`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L101) |
| POST | [`/api/v1/guild/:id/kick`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L137) |
| POST | [`/api/v1/guild/:id/leave`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L107) |
| POST | [`/api/v1/guild/:id/projects/:projectId/contribute/materials`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L256) |
| POST | [`/api/v1/guild/:id/projects/:projectId/contribute/turns`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L240) |
| POST | [`/api/v1/guild/:id/projects/start`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L233) |
| POST | [`/api/v1/guild/:id/promote`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L144) |
| POST | [`/api/v1/guild/:id/request`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L113) |
| POST | [`/api/v1/guild/:id/requests/:requestId/accept`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L125) |
| POST | [`/api/v1/guild/:id/requests/:requestId/reject`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L131) |
| POST | [`/api/v1/guild/:id/specialization/respec`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L285) |
| POST | [`/api/v1/guild/:id/specialization/select`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L278) |
| POST | [`/api/v1/guild/:id/transfer`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L158) |
| POST | [`/api/v1/guild/:id/upgrades/activate`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts#L193) |

## /api/v1/hp (4)

| Method | Source |
|---|---|
| GET | [`/api/v1/hp`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/hp.ts#L22) |
| GET | [`/api/v1/hp/rest/estimate`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/hp.ts#L107) |
| POST | [`/api/v1/hp/recover`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/hp.ts#L71) |
| POST | [`/api/v1/hp/rest`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/hp.ts#L36) |

## /api/v1/inventory (14)

| Method | Source |
|---|---|
| DELETE | [`/api/v1/inventory/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L84) |
| GET | [`/api/v1/inventory`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L28) |
| GET | [`/api/v1/inventory/loot/:sessionId`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L489) |
| GET | [`/api/v1/inventory/stash`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L363) |
| POST | [`/api/v1/inventory/loot/claim`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L505) |
| POST | [`/api/v1/inventory/repair`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L140) |
| POST | [`/api/v1/inventory/repair-equipped`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L235) |
| POST | [`/api/v1/inventory/sell`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L313) |
| POST | [`/api/v1/inventory/sell/bulk`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L341) |
| POST | [`/api/v1/inventory/stash/deposit`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L374) |
| POST | [`/api/v1/inventory/stash/deposit/batch`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L407) |
| POST | [`/api/v1/inventory/stash/withdraw`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L426) |
| POST | [`/api/v1/inventory/stash/withdraw/batch`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L465) |
| POST | [`/api/v1/inventory/use`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L279) |

## /api/v1/leaderboard (4)

| Method | Source |
|---|---|
| GET | [`/api/v1/leaderboard/:category`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/leaderboard.ts#L72) |
| GET | [`/api/v1/leaderboard/categories`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/leaderboard.ts#L17) |
| GET | [`/api/v1/leaderboard/crowns`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/leaderboard.ts#L58) |
| GET | [`/api/v1/leaderboard/public-summary`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/leaderboard.ts#L11) |

## /api/v1/notifications (3)

| Method | Source |
|---|---|
| DELETE | [`/api/v1/notifications/unsubscribe`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/notifications.ts#L26) |
| GET | [`/api/v1/notifications/status`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/notifications.ts#L33) |
| POST | [`/api/v1/notifications/subscribe`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/notifications.ts#L19) |

## /api/v1/player (9)

| Method | Source |
|---|---|
| GET | [`/api/v1/player`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L28) |
| GET | [`/api/v1/player/attributes`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L145) |
| GET | [`/api/v1/player/buffs`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L334) |
| GET | [`/api/v1/player/equipment`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L344) |
| GET | [`/api/v1/player/skills`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L111) |
| PATCH | [`/api/v1/player/settings`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L209) |
| PATCH | [`/api/v1/player/tutorial`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L247) |
| POST | [`/api/v1/player/attributes`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L162) |
| POST | [`/api/v1/player/starter-weapon`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L292) |

## /api/v1/premium (4)

| Method | Source |
|---|---|
| GET | [`/api/v1/premium/purchases`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/premium.ts#L43) |
| GET | [`/api/v1/premium/status`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/premium.ts#L38) |
| POST | [`/api/v1/premium/checkout`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/premium.ts#L16) |
| POST | [`/api/v1/premium/confirm`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/premium.ts#L28) |

## /api/v1/premium/webhook (1)

| Method | Source |
|---|---|
| POST | [`/api/v1/premium/webhook/stripe`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/premiumWebhook.ts#L72) |

## /api/v1/pvp (12)

| Method | Source |
|---|---|
| GET | [`/api/v1/pvp/history`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L154) |
| GET | [`/api/v1/pvp/history/:matchId`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L168) |
| GET | [`/api/v1/pvp/ladder`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L57) |
| GET | [`/api/v1/pvp/notifications`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L189) |
| GET | [`/api/v1/pvp/notifications/count`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L179) |
| GET | [`/api/v1/pvp/notifications/scouts`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L225) |
| GET | [`/api/v1/pvp/notifications/scouts/count`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L219) |
| GET | [`/api/v1/pvp/rating`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L67) |
| POST | [`/api/v1/pvp/challenge`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L106) |
| POST | [`/api/v1/pvp/notifications/read`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L208) |
| POST | [`/api/v1/pvp/notifications/scouts/read`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L235) |
| POST | [`/api/v1/pvp/scout`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L84) |

## /api/v1/quests (4)

| Method | Source |
|---|---|
| GET | [`/api/v1/quests`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/quests.ts#L12) |
| POST | [`/api/v1/quests/:id/claim`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/quests.ts#L40) |
| POST | [`/api/v1/quests/:id/reroll`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/quests.ts#L32) |
| POST | [`/api/v1/quests/bonus`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/quests.ts#L22) |

## /api/v1/resources (3)

| Method | Source |
|---|---|
| GET | [`/api/v1/resources`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/resources.ts#L19) |
| GET | [`/api/v1/resources/estimate`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/resources.ts#L76) |
| POST | [`/api/v1/resources/rest`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/resources.ts#L34) |

## /api/v1/seasons (3)

| Method | Source |
|---|---|
| GET | [`/api/v1/seasons/:id/hall-of-fame`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/seasons.ts#L23) |
| GET | [`/api/v1/seasons/active`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/seasons.ts#L12) |
| GET | [`/api/v1/seasons/archives`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/seasons.ts#L17) |

## /api/v1/shop (2)

| Method | Source |
|---|---|
| GET | [`/api/v1/shop`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/shop.ts#L13) |
| POST | [`/api/v1/shop/purchase/:itemId`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/shop.ts#L30) |

## /api/v1/skillpoints (3)

| Method | Source |
|---|---|
| GET | [`/api/v1/skillpoints`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/skillpoints.ts#L12) |
| POST | [`/api/v1/skillpoints/allocate`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/skillpoints.ts#L26) |
| POST | [`/api/v1/skillpoints/respec`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/skillpoints.ts#L34) |

## /api/v1/support (4)

| Method | Source |
|---|---|
| GET | [`/api/v1/support/tickets`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/support.ts#L76) |
| GET | [`/api/v1/support/tickets/export`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/support.ts#L85) |
| PATCH | [`/api/v1/support/tickets/:publicId`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/support.ts#L63) |
| POST | [`/api/v1/support/tickets`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/support.ts#L42) |

## /api/v1/templates (6)

| Method | Source |
|---|---|
| DELETE | [`/api/v1/templates/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/templates.ts#L91) |
| GET | [`/api/v1/templates`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/templates.ts#L58) |
| GET | [`/api/v1/templates/active`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/templates.ts#L74) |
| PATCH | [`/api/v1/templates/:id`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/templates.ts#L81) |
| POST | [`/api/v1/templates`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/templates.ts#L65) |
| POST | [`/api/v1/templates/:id/activate`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/templates.ts#L99) |

## /api/v1/training (2)

| Method | Source |
|---|---|
| GET | [`/api/v1/training/cooldown`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/training.ts#L28) |
| POST | [`/api/v1/training/fight`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/training.ts#L18) |

## /api/v1/turns (1)

| Method | Source |
|---|---|
| GET | [`/api/v1/turns`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/turns.ts#L15) |

## /api/v1/vex (2)

| Method | Source |
|---|---|
| GET | [`/api/v1/vex/exchanges`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/vex.ts#L21) |
| POST | [`/api/v1/vex/exchanges/:exchangeKey/purchase`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/vex.ts#L26) |

## /api/v1/zones (2)

| Method | Source |
|---|---|
| GET | [`/api/v1/zones`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/zones.ts#L13) |
| POST | [`/api/v1/zones/travel`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/zones.ts#L19) |
