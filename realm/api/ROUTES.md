# Request fields

Each row links the operation to the variant returned by routes::check. See [input.rt](src/input.rt) for the types
and [heads](src/heads) for checks in source order. The S, Y and A guards mean sign-in, active season and admin.
Other guard names denote limiters. The global API limiter precedes these. Season and rate guards need state outside this crate.

A question mark means optional, a tilde allows null and an equals sign shows a default.
Address parameters marked text pass through verbatim. Other address checks run before body or query checks.
Unlisted fields are stripped, except that Discord and support schemas reject them.
Template slots include sortOrder, actionId, condition (type, resource, threshold, effectName) and thenActionId.
Attachments include name, url, contentType and sizeBytes. Settings use the individual fields in Input::Settings.

The field column counts recorded refusals checked here, excluding guards. “Not compared” means no recorded field refusal.
See [tests.rt](src/tests.rt) for schema cases and permissive filters. A dash means no fields or no recorded later error.
The last column lists observed state and rule errors, including conflicts and server faults. Other outcomes may be reachable.
Nine routes look at the state before they refuse the fields. The table marks them with state_first, and their variant can be
Refused with that refusal. A boss and its sign-up resolve due rounds first. The guild log checks membership and the
expedition history the guild before the page. The two starts, scouting, challenging and training check first
whether the player is inside an encounter site. Exploration start checks turns after activity, health and zone.

| Route | Guards | Inputs | Variant | Field refusals | Later refusals |
| --- | --- | --- | --- | --- | --- |
| GET /api/v1/achievements | S | — | Empty | — | — |
| GET /api/v1/achievements/title | S | — | Empty | — | — |
| PUT /api/v1/achievements/title | S | body achievementId?~ | Title | Not compared | NOT_UNLOCKED, NO_TITLE_REWARD |
| GET /api/v1/achievements/unclaimed-count | S | — | Empty | — | — |
| POST /api/v1/achievements/:id/claim | S | id text | Id | Not compared | ALREADY_CLAIMED, INVALID_REWARD, NOT_FOUND, NOT_UNLOCKED, TURN_STATE_CHANGED |
| GET /api/v1/admin/analytics/balance | S A | query period?=7d | Period | Not compared | — |
| GET /api/v1/admin/analytics/latency | S A | query period?=1h, action? | Latency | Not compared | — |
| GET /api/v1/admin/analytics/latency/actions | S A | query period?=1h | Period | Not compared | — |
| POST /api/v1/admin/boss/spawn | S A | body mobTemplateId, zoneId | SpawnBoss | 1 | SLOT_CONFLICT |
| POST /api/v1/admin/encounter/spawn | S A | body mobFamilyId, zoneId, size | SpawnEncounter | 1 | NO_ENCOUNTER_MEMBERS, NO_MEMBERS |
| GET /api/v1/admin/events/active | S A | — | Empty | — | — |
| POST /api/v1/admin/events/spawn | S A | body templateIndex, zoneId, durationHours?=2, target? | SpawnEvent | 2 | SLOT_CONFLICT |
| GET /api/v1/admin/events/templates | S A | — | Empty | — | — |
| POST /api/v1/admin/events/:id/cancel | S A | id text | Id | Not compared | NOT_FOUND |
| POST /api/v1/admin/expedition/fill | S A | — | Empty | — | NOT_IN_GUILD, NOT_STACKABLE, NO_EXPEDITION |
| POST /api/v1/admin/expedition/reset-cooldowns | S A | — | Empty | — | NOT_IN_GUILD |
| POST /api/v1/admin/guild/treasury | S A | body amount | Amount | 1 | NOT_IN_GUILD |
| POST /api/v1/admin/items/grant | S A | body templateId, rarity?=common, quantity?=1 | GrantItem | 1 | — |
| GET /api/v1/admin/items/templates | S A | query search?, type? | ItemFilter | Not compared | — |
| GET /api/v1/admin/mob-families | S A | query zoneId? | ZoneFilter | Not compared | — |
| GET /api/v1/admin/mobs | S A | — | Empty | — | — |
| POST /api/v1/admin/player/attributes | S A | body attributePoints?, attributes? | Attributes | Not compared | INTERNAL_ERROR |
| POST /api/v1/admin/player/level | S A | body level | Level | 1 | INTERNAL_ERROR |
| POST /api/v1/admin/player/xp | S A | body amount | Amount | 1 | INTERNAL_ERROR |
| POST /api/v1/admin/premium/grant | S A | body playerId, days, reason? | Premium | 1 | NOT_FOUND |
| GET /api/v1/admin/resource-nodes | S A | query zoneId? | ZoneFilter | Not compared | — |
| POST /api/v1/admin/resource-nodes/spawn | S A | body resourceNodeId, capacity? | SpawnNode | 1 | — |
| GET /api/v1/admin/scheduler-status | S A | — | Empty | — | — |
| GET /api/v1/admin/seasons | S A | — | Empty | — | — |
| POST /api/v1/admin/seasons | S A | body name, startsAt, endsAt, constantOverrides?, features? | Season | 1 | — |
| POST /api/v1/admin/seasons/:id/activate | S A | id text | Id | Not compared | ACTIVE_SEASON_EXISTS, INTERNAL_ERROR, SEASON_NOT_BOOTSTRAPPED, SEASON_NOT_UPCOMING |
| POST /api/v1/admin/seasons/:id/bootstrap | S A | id text | Id | Not compared | BOOTSTRAP_TEMPLATE_MAP_MISSING, BOOTSTRAP_ZONE_MAP_MISSING, INTERNAL_ERROR, SEASON_ALREADY_BOOTSTRAPPED, SEASON_NOT_UPCOMING |
| POST /api/v1/admin/seasons/:id/end | S A | id text | Id | Not compared | INTERNAL_ERROR, SEASON_NOT_ACTIVE |
| POST /api/v1/admin/seasons/:id/evaluate-rewards | S A | id text | Id | Not compared | INTERNAL_ERROR, SEASON_NOT_ENDED |
| POST /api/v1/admin/seasons/:id/merge | S A | id text | Id | Not compared | INTERNAL_ERROR |
| POST /api/v1/admin/set-skill-level | S A | body skillType, level | Skill | 1 | INTERNAL_ERROR |
| POST /api/v1/admin/set-skill-levels | S A | body skillTypes, level | Skills | 1 | INTERNAL_ERROR |
| POST /api/v1/admin/tokens/grant | S A | body amount | Amount | 1 | — |
| POST /api/v1/admin/turns/grant | S A | body amount | Amount | 1 | NOT_FOUND, TURN_STATE_CHANGED |
| GET /api/v1/admin/zones | S A | — | Empty | — | — |
| POST /api/v1/admin/zones/discover-all | S A | — | Empty | — | — |
| POST /api/v1/admin/zones/teleport | S A | body zoneId | Zone | 1 | — |
| POST /api/v1/auth/change-email | S | body email, password | Credentials | 2 | EMAIL_TAKEN, INVALID_CREDENTIALS, NOT_FOUND |
| POST /api/v1/auth/change-password | S | body currentPassword, newPassword | ChangePassword | 3 | INVALID_CREDENTIALS, NOT_FOUND |
| GET /api/v1/auth/characters | S | — | Empty | — | — |
| POST /api/v1/auth/forgot-password | RESET_MAIL | body email | Email | 7 | — |
| POST /api/v1/auth/join-season | S | body username | Username | 2 | MISSING_STARTER_ITEM, NO_ACTIVE_SEASON, NO_STARTER_ZONE, SEASON_CHARACTER_EXISTS, USERNAME_TAKEN |
| POST /api/v1/auth/login | LOGIN | body email, password | Credentials | 12 | ACCOUNT_LOCKED, INVALID_CREDENTIALS |
| POST /api/v1/auth/logout | — | body refreshToken? | Logout | Not compared | — |
| POST /api/v1/auth/refresh | — | body refreshToken | Refresh | 1 | INTERNAL_ERROR, INVALID_TOKEN |
| POST /api/v1/auth/register | REGISTER | body username, email, password | Register | 11 | MISSING_STARTER_ITEM, NO_STARTER_ZONE, USER_EXISTS |
| POST /api/v1/auth/resend-verification | S CONFIRMATION_MAIL | — | Empty | — | ALREADY_VERIFIED, NOT_FOUND |
| POST /api/v1/auth/reset-password | — | body token, password | ResetPassword | 3 | INVALID_TOKEN |
| GET /api/v1/auth/season-archives | S | — | Empty | — | — |
| POST /api/v1/auth/switch-player | S | body playerId | SwitchPlayer | 1 | NOT_FOUND, SEASON_CHARACTER_UNPLAYABLE |
| POST /api/v1/auth/verify-email | — | body token | Token | 1 | INVALID_TOKEN |
| GET /api/v1/bestiary | S | — | Empty | — | — |
| GET /api/v1/bestiary/bosses | S | — | Empty | — | — |
| GET /api/v1/bestiary/expeditions | S | — | Empty | — | — |
| GET /api/v1/boss/active | S | — | Empty | — | — |
| GET /api/v1/boss/history | S | query page?=1, pageSize?=10 | Pagination | Not compared | — |
| GET /api/v1/boss/:id | S | id uuid | Id or Refused | 1 | NOT_FOUND |
| GET /api/v1/boss/:id/round/:num | S | address id, num | BossRound | 1 | NOT_FOUND |
| POST /api/v1/boss/:id/signup | S Y | id uuid / body autoSignUp?=false | Signup or Refused | 1 | ENCOUNTER_ENDED, INSUFFICIENT_TURNS, IS_RECOVERING, NOT_FOUND, TURN_STATE_CHANGED, WRONG_ZONE |
| POST /api/v1/casino/exchange | S Y CASINO | body turns | Turns | 34 | INSUFFICIENT_TURNS, NOT_FOUND, NOT_IN_TOWN, NO_ZONE, TURN_STATE_CHANGED |
| POST /api/v1/casino/roulette/bet | S Y CASINO | body betType, betValue, amount | Bet | 3 | BETTING_CLOSED, BET_LIMIT, INSUFFICIENT_GOLD, INVALID_BET, LOCK_CONTENTION, NOT_IN_TOWN, NO_ZONE |
| GET /api/v1/casino/roulette/history | S | — | Empty | — | — |
| GET /api/v1/casino/roulette/round | S | — | Empty | — | LOCK_CONTENTION |
| GET /api/v1/casino/roulette/stats | S | — | Empty | — | — |
| GET /api/v1/chat/activity/npc-reaction | S | query npcKey | Npc | 2 | — |
| GET /api/v1/chat/history | S | query channelType, channelId, messageType? | Chat | 2 | FORBIDDEN |
| GET /api/v1/combat/logs | S Y | query page?=1, pageSize?=10, outcome?, source?, zoneId?, mobTemplateId?, sort?=recent, search? | Logs | Not compared | — |
| GET /api/v1/combat/logs/:id | S Y | id uuid | Id | 1 | NOT_FOUND |
| GET /api/v1/combat/logs/:id/fights | S Y | id uuid | Id | 1 | INVALID_SOURCE, NOT_FOUND |
| GET /api/v1/combat/sites | S | query zoneId?, mobFamilyId?, sort?=danger, page?=1, pageSize?=10 | Sites | 1 | — |
| POST /api/v1/combat/sites/abandon | S Y | body zoneId? | Abandon | Not compared | — |
| POST /api/v1/combat/sites/:id/abandon | S Y | id uuid | Id | 1 | — |
| POST /api/v1/combat/sites/:id/auto-resolve | S Y | id uuid | Id | 1 | ENCOUNTER_SITE_UNAVAILABLE, INSUFFICIENT_TURNS, INTERNAL_ERROR, IS_RECOVERING, NOT_FOUND, NO_HP, OVER_ENCUMBERED, SITE_DECAYED, TURN_STATE_CHANGED, WRONG_ZONE |
| POST /api/v1/combat/sites/:id/round | S Y | id uuid / body action?, targetMobSlot? | SiteRound | 1 | COMBAT_SESSION_UNAVAILABLE, ENCOUNTER_SITE_UNAVAILABLE, INSUFFICIENT_TURNS, NOT_FOUND, NO_COMBAT_SESSION, TURN_STATE_CHANGED |
| POST /api/v1/combat/sites/:id/start-room | S Y | id uuid | Id | 1 | COMBAT_SESSION_UNAVAILABLE, IS_RECOVERING, NOT_FOUND, NO_HP, OVER_ENCUMBERED, SITE_DECAYED, WRONG_ZONE |
| POST /api/v1/combat/start | S Y COMBAT | body zoneId, mobTemplateId?, attackSkill? | Fight or Refused | 33 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, INSUFFICIENT_TURNS, INVALID_MOB, IS_RECOVERING, NOT_FOUND, NO_HP, NO_MOBS, OVER_ENCUMBERED, TURN_STATE_CHANGED, WRONG_ZONE |
| POST /api/v1/crafting/craft | S CRAFTING Y | body recipeId, quantity?=1 | Craft | 21 | BACKPACK_FULL, ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, FORGE_LEVEL_TOO_LOW, INSUFFICIENT_ITEMS, INSUFFICIENT_LEVEL, INSUFFICIENT_TURNS, INVALID_RECIPE, IS_RECOVERING, NOT_FOUND, NO_CRAFTING_FACILITY, NO_ZONE, OVER_ENCUMBERED, RECIPE_NOT_UNLOCKED, TURN_STATE_CHANGED |
| POST /api/v1/crafting/forge/reroll | S CRAFTING Y | body itemId, sacrificialItemId | Forge | 1 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, FORGE_INVALID_SACRIFICE, FORGE_SACRIFICE_UNAVAILABLE, INSUFFICIENT_TURNS, INVALID_ITEM_TYPE, INVALID_STACK, IS_RECOVERING, ITEM_EQUIPPED, MIN_RARITY_REQUIRED, NOT_FOUND, NO_CRAFTING_FACILITY, NO_ZONE, TURN_STATE_CHANGED |
| POST /api/v1/crafting/forge/upgrade | S CRAFTING Y | body itemId, sacrificialItemId | Forge | 1 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, FORGE_INVALID_SACRIFICE, FORGE_SACRIFICE_UNAVAILABLE, INSUFFICIENT_TURNS, INVALID_ITEM_TYPE, INVALID_STACK, IS_RECOVERING, ITEM_EQUIPPED, MAX_RARITY, NOT_FOUND, NO_CRAFTING_FACILITY, NO_ZONE, TURN_STATE_CHANGED |
| GET /api/v1/crafting/recipes | S | — | Empty | — | — |
| POST /api/v1/crafting/salvage | S CRAFTING Y | body itemId | Item | 1 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, INSUFFICIENT_TURNS, INVALID_ITEM_TYPE, INVALID_RECIPE, INVALID_STACK, ITEM_EQUIPPED, ITEM_SOULBOUND, NOT_FOUND, NOT_SALVAGEABLE, NO_CRAFTING_FACILITY, NO_ZONE, SALVAGE_ITEM_UNAVAILABLE, TURN_STATE_CHANGED |
| POST /api/v1/crafting/salvage/batch | S CRAFTING Y | body itemIds | Items | 1 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, INSUFFICIENT_TURNS, INVALID_RECIPE, NOT_FOUND, NO_CRAFTING_FACILITY, NO_SALVAGEABLE_ITEMS, NO_ZONE, SALVAGE_ITEMS_UNAVAILABLE, TURN_STATE_CHANGED |
| POST /api/v1/equipment/equip | S | body itemId, slot | Equip | 1 | INSUFFICIENT_LEVEL, INVALID_ITEM_TYPE, INVALID_SLOT, INVALID_STACK, INVALID_TEMPLATE, IS_RECOVERING, NOT_EQUIPABLE, NOT_FOUND |
| POST /api/v1/equipment/init | S | — | Empty | — | — |
| POST /api/v1/equipment/unequip | S | body slot | Unequip | 1 | IS_RECOVERING |
| GET /api/v1/events | S | — | Empty | — | — |
| GET /api/v1/events/zone/:zoneId | S | zoneId uuid | Zone | 1 | — |
| GET /api/v1/events/:id | S | id uuid | Id | 1 | NOT_FOUND |
| GET /api/v1/expedition/active | S | — | Empty | — | NO_THEMES |
| GET /api/v1/expedition/cooldowns | S | — | Empty | — | — |
| GET /api/v1/expedition/history | S | query page?=1, pageSize?=10 | Pagination or Refused | Not compared | — |
| POST /api/v1/expedition/launch | S Y | body tier | Launch | 1 | ACTIVE_EXPEDITION_EXISTS, BETWEEN_COOLDOWN, INSUFFICIENT_ROLE, INSUFFICIENT_TREASURY, NOT_IN_GUILD, WEEKLY_COOLDOWN |
| GET /api/v1/expedition/shop | S | — | Empty | — | NOT_FOUND |
| POST /api/v1/expedition/shop/purchase | S Y | body itemId | Item | 2 | INSUFFICIENT_TOKENS, INVENTORY_FULL, NOT_FOUND, NOT_IN_TOWN, TEMPLATE_NOT_FOUND |
| GET /api/v1/expedition/:id | S | id uuid | Id | 1 | NOT_FOUND, NO_THEMES |
| POST /api/v1/expedition/:id/abandon | S Y | id uuid | Id | 1 | INSUFFICIENT_ROLE, NOT_ACTIVE, NOT_FOUND, NOT_IN_GUILD |
| POST /api/v1/expedition/:id/auto-resolve | S Y | id uuid | Id | 1 | CONCURRENT_MODIFICATION, INSUFFICIENT_ROLE, NOT_ACTIVE, NOT_FOUND, NOT_IN_GUILD, NO_ROOM, NO_THEMES, ROUND_IN_PROGRESS |
| POST /api/v1/expedition/:id/force-round | S Y | id uuid | Id | 1 | INSUFFICIENT_ROLE, NOT_ACTIVE, NOT_FOUND, NOT_IN_GUILD, NO_THEMES |
| POST /api/v1/expedition/:id/force-start | S Y | id uuid | Id | 1 | INSUFFICIENT_ROLE, NOT_IN_GUILD, NOT_RECRUITING, NO_PARTICIPANTS |
| PATCH /api/v1/expedition/:id/heal-target | S Y | id uuid / body healTargetPlayerId~ | Heal | 2 | INVALID_HEAL_TARGET, KNOCKED_OUT, NOT_A_MEMBER, NOT_FOUND, NOT_IN_PROGRESS, TARGET_KNOCKED_OUT |
| POST /api/v1/expedition/:id/recover | S Y | id uuid | Id | 1 | INSUFFICIENT_TURNS, NOT_A_MEMBER, NOT_FOUND, NOT_IN_PROGRESS, NOT_KNOCKED_OUT, ROOM_IN_PROGRESS, TURN_STATE_CHANGED |
| POST /api/v1/expedition/:id/signup | S Y | id uuid | Id | 1 | ALREADY_SIGNED_UP, INSUFFICIENT_TURNS, IS_RECOVERING, LEVEL_TOO_LOW, NOT_FOUND, NOT_RECRUITING, TURN_STATE_CHANGED, WRONG_GUILD |
| PATCH /api/v1/expedition/:id/target | S Y | id uuid / body targetMobId~ | TargetMob | 2 | INVALID_TARGET, KNOCKED_OUT, NOT_A_MEMBER, NOT_FOUND, NOT_IN_PROGRESS, NO_ROOM |
| GET /api/v1/exploration/estimate | S EXPLORATION | query turns, zoneId? | Estimate | 2 | ZONE_NOT_DISCOVERED |
| POST /api/v1/exploration/start | S EXPLORATION Y | body zoneId, turns, tier?, trackingFamilyId?, prospectingResourceNodeId? | Explore or Refused | 32 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, INSUFFICIENT_TURNS, INVALID_PROSPECTING_RESOURCE, INVALID_TIER, INVALID_TRACKING_FAMILY, INVALID_TURNS, IS_RECOVERING, NOT_FOUND, NO_HP, OVER_ENCUMBERED, TOWN_ZONE, TURN_STATE_CHANGED, WRONG_ZONE |
| GET /api/v1/friends | S | — | Empty | — | NOT_FOUND |
| GET /api/v1/friends/block | S | — | Empty | — | NOT_FOUND |
| POST /api/v1/friends/block | S | body targetId | Target | 1 | NOT_FOUND, SELF_BLOCK |
| DELETE /api/v1/friends/block/:id | S | id text | Id | Not compared | NOT_FOUND |
| POST /api/v1/friends/mail | S | body recipientId, subject, body | Mail | 1 | BLOCKED, INSUFFICIENT_GOLD, NOT_FOUND, NOT_FRIENDS, SELF_MAIL |
| GET /api/v1/friends/mail/inbox | S | query page?=1 | Page | Not compared | NOT_FOUND |
| GET /api/v1/friends/mail/sent | S | query page?=1 | Page | Not compared | NOT_FOUND |
| GET /api/v1/friends/mail/unread-count | S | — | Empty | — | NOT_FOUND |
| DELETE /api/v1/friends/mail/:id | S | id text | Id | Not compared | NOT_FOUND |
| GET /api/v1/friends/mail/:id | S | id text | Id | Not compared | NOT_FOUND |
| POST /api/v1/friends/request | S | body targetId | Target | 1 | ALREADY_FRIENDS, ALREADY_PENDING, BLOCKED, MAX_FRIENDS, MAX_PENDING, NOT_FOUND, SELF_REQUEST, TARGET_MAX_FRIENDS |
| POST /api/v1/friends/request/search | S | body username | Username | 1 | NOT_FOUND |
| GET /api/v1/friends/requests/incoming | S | — | Empty | — | NOT_FOUND |
| GET /api/v1/friends/requests/outgoing | S | — | Empty | — | NOT_FOUND |
| POST /api/v1/friends/requests/:id/accept | S | id text | Id | Not compared | MAX_FRIENDS, NOT_FOUND, TARGET_MAX_FRIENDS |
| POST /api/v1/friends/requests/:id/decline | S | id text | Id | Not compared | NOT_FOUND |
| DELETE /api/v1/friends/:id | S | id text | Id | Not compared | NOT_FOUND |
| GET /api/v1/friends/:id/profile | S | id text | Id | Not compared | NOT_FOUND |
| POST /api/v1/friends/:id/spar | S | id text | Id | Not compared | BLOCKED, INSUFFICIENT_TURNS, IS_RECOVERING, NOT_FOUND, TURN_STATE_CHANGED |
| GET /api/v1/game/bootstrap | S | — | Empty | — | NOT_FOUND, NO_ZONES_CONFIGURED |
| POST /api/v1/gathering/mine | S Y | body playerNodeId, turns | Mine | 1 | BACKPACK_FULL, ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, INSUFFICIENT_LEVEL, INSUFFICIENT_TURNS, INVALID_TURNS, IS_RECOVERING, MISSING_TEMPLATE, NODE_DEPLETED, NODE_STATE_CHANGED, NOT_FOUND, NOT_STACKABLE, OVER_ENCUMBERED, TURN_STATE_CHANGED, WRONG_ZONE |
| GET /api/v1/gathering/nodes | S | query zoneId?, resourceType?, skillRequired?, page?=1, pageSize?=10 | Nodes | Not compared | — |
| GET /api/v1/guild | S | — | Empty | — | — |
| POST /api/v1/guild | S | body name, tag, description?~ | FoundGuild | 6 | ALREADY_IN_GUILD, INSUFFICIENT_TURNS, LEVEL_TOO_LOW, NAME_TAKEN, NOT_FOUND, TURN_STATE_CHANGED |
| GET /api/v1/guild/search | S | query query?, page?=1 | GuildSearch | Not compared | — |
| DELETE /api/v1/guild/:id | S | id text | Id | Not compared | NOT_IN_GUILD, NOT_LEADER, WRONG_GUILD |
| GET /api/v1/guild/:id | S | id text | Id | Not compared | NOT_FOUND |
| PATCH /api/v1/guild/:id | S | id text / body recruitmentMode?, minLevelRequirement?, taxRate?, description?~ | ChangeGuild | 5 | INSUFFICIENT_ROLE, NOT_IN_GUILD, WRONG_GUILD |
| GET /api/v1/guild/:id/contracts | S | id text | Id | Not compared | NOT_IN_GUILD |
| POST /api/v1/guild/:id/demote | S | id text / body targetId | GuildTarget | 2 | NOT_IN_GUILD, NOT_LEADER, NOT_OFFICER |
| POST /api/v1/guild/:id/join | S | id text | Id | Not compared | ALREADY_IN_GUILD, GUILD_FULL, LEVEL_TOO_LOW, NOT_FOUND, RECRUITMENT_CLOSED |
| POST /api/v1/guild/:id/kick | S | id text / body targetId | GuildTarget | 2 | CANNOT_KICK_LEADER, INSUFFICIENT_ROLE, NOT_IN_GUILD, SELF_KICK |
| POST /api/v1/guild/:id/leave | S | id text | Id | Not compared | LEADER_CANNOT_LEAVE, NOT_IN_GUILD |
| GET /api/v1/guild/:id/log | S | id text / query page?=1 | GuildLog or Refused | Not compared | NOT_IN_GUILD |
| GET /api/v1/guild/:id/projects | S | id text | Id | Not compared | NOT_IN_GUILD |
| POST /api/v1/guild/:id/projects/start | S | id text / body projectKey | Project | 4 | INSUFFICIENT_ROLE, NOT_IN_GUILD, PREREQUISITES_NOT_MET, PROJECT_ALREADY_ACTIVE, PROJECT_ALREADY_COMPLETED |
| POST /api/v1/guild/:id/projects/:projectId/contribute/materials | S | id text / projectId text / body templateId, quantity | ContributeMaterials | 4 | CATEGORY_COMPLETE, CONTRIBUTION_CAP_EXCEEDED, INSUFFICIENT_ITEMS, INTERNAL_ERROR, INVALID_MATERIAL, NOT_FOUND, NOT_IN_GUILD, PROJECT_NOT_ACTIVE |
| POST /api/v1/guild/:id/projects/:projectId/contribute/turns | S | id text / projectId text / body amount, source?=player | ContributeTurns | 5 | CONTRIBUTION_CAP_EXCEEDED, INSUFFICIENT_GUILD_TURNS, INSUFFICIENT_TURNS, INVALID_TURN_SOURCE, NOT_FOUND, NOT_IN_GUILD, PROJECT_NOT_ACTIVE, TURN_GOAL_COMPLETE, TURN_STATE_CHANGED |
| POST /api/v1/guild/:id/promote | S | id text / body targetId | GuildTarget | 2 | ALREADY_OFFICER, NOT_IN_GUILD, NOT_LEADER |
| POST /api/v1/guild/:id/request | S | id text | Id | Not compared | ALREADY_IN_GUILD, GUILD_FULL, LEVEL_TOO_LOW, NOT_FOUND, NOT_INVITE_ONLY, REQUEST_ALREADY_SENT |
| GET /api/v1/guild/:id/requests | S | id text | Id | Not compared | INSUFFICIENT_ROLE, NOT_IN_GUILD |
| POST /api/v1/guild/:id/requests/:requestId/accept | S | id text / requestId text | GuildRequest | Not compared | ALREADY_IN_GUILD, GUILD_FULL, INSUFFICIENT_ROLE, NOT_FOUND, NOT_IN_GUILD |
| POST /api/v1/guild/:id/requests/:requestId/reject | S | id text / requestId text | GuildRequest | Not compared | INSUFFICIENT_ROLE, NOT_FOUND, NOT_IN_GUILD |
| GET /api/v1/guild/:id/specialization | S | id text | Id | Not compared | NOT_IN_GUILD |
| POST /api/v1/guild/:id/specialization/respec | S | id text / body path | Path | 3 | INSUFFICIENT_TREASURY, INTERNAL_ERROR, NOT_IN_GUILD, NOT_LEADER, NO_SPECIALIZATION, SAME_SPECIALIZATION |
| POST /api/v1/guild/:id/specialization/select | S | id text / body path | Path | 3 | GUILD_LEVEL_TOO_LOW, INTERNAL_ERROR, NOT_IN_GUILD, NOT_LEADER, SPECIALIZATION_EXISTS |
| POST /api/v1/guild/:id/transfer | S | id text / body targetId | GuildTarget | 2 | NOT_IN_GUILD, NOT_LEADER |
| GET /api/v1/guild/:id/upgrades | S | id text | Id | Not compared | NOT_IN_GUILD |
| POST /api/v1/guild/:id/upgrades/activate | S | id text / body upgradeKey, tier | Upgrade | 4 | GUILD_LEVEL_TOO_LOW, INSUFFICIENT_ROLE, INSUFFICIENT_TREASURY, NOT_IN_GUILD, UPGRADE_ALREADY_ACTIVE |
| GET /api/v1/hp | S | — | Empty | — | NOT_FOUND |
| POST /api/v1/hp/recover | S Y | — | Empty | — | INSUFFICIENT_TURNS, NOT_FOUND, NOT_RECOVERING, RECOVERY_STATE_CHANGED, TURN_STATE_CHANGED |
| POST /api/v1/hp/rest | S Y | body turns | Turns | 1 | FULLY_RESTED, HP_STATE_CHANGED, INSUFFICIENT_TURNS, IS_RECOVERING, NOT_FOUND, TURN_STATE_CHANGED |
| GET /api/v1/hp/rest/estimate | S | query turns | Turns | 1 | NOT_FOUND |
| GET /api/v1/inventory | S | — | Empty | — | — |
| POST /api/v1/inventory/loot/claim | S | body sessionId, selectedIndices | Loot | 1 | LOOT_EXPIRED, LOOT_PARSE_ERROR |
| GET /api/v1/inventory/loot/:sessionId | S | sessionId uuid | Session | 1 | — |
| POST /api/v1/inventory/repair | S | body itemId | Item | 1 | INSUFFICIENT_TURNS, INVALID_ITEM_TYPE, ITEM_STATE_CHANGED, NOT_FOUND, TURN_STATE_CHANGED |
| POST /api/v1/inventory/repair-equipped | S | — | Empty | — | INSUFFICIENT_TURNS, ITEM_STATE_CHANGED, NOT_FOUND, TURN_STATE_CHANGED |
| POST /api/v1/inventory/sell | S | body itemId, quantity? | Stack | 1 | INVALID_QUANTITY, ITEM_EQUIPPED, ITEM_SOULBOUND, ITEM_STASHED, NOT_FOUND, NOT_IN_TOWN, NOT_SELLABLE, NO_ZONE |
| POST /api/v1/inventory/sell/bulk | S | body itemIds | Items | 1 | NOT_IN_TOWN, NO_ZONE |
| GET /api/v1/inventory/stash | S | — | Empty | — | — |
| POST /api/v1/inventory/stash/deposit | S | body itemId, quantity? | Stack | 1 | ALREADY_STASHED, INVALID_QUANTITY, ITEM_EQUIPPED, NOT_FOUND, NOT_IN_TOWN, NO_ZONE |
| POST /api/v1/inventory/stash/deposit/batch | S | body itemIds | Items | 1 | NOT_IN_TOWN, NO_ZONE |
| POST /api/v1/inventory/stash/withdraw | S | body itemId, quantity? | Stack | 1 | BACKPACK_FULL, INVALID_QUANTITY, NOT_FOUND, NOT_IN_STASH, NOT_IN_TOWN, NO_ZONE |
| POST /api/v1/inventory/stash/withdraw/batch | S | body itemIds | Items | 1 | NOT_IN_TOWN, NO_ZONE |
| POST /api/v1/inventory/use | S | body itemId | Item | 1 | COMBAT_ONLY, FULL_HP, HP_STATE_CHANGED, INVALID_ITEM_TYPE, IS_RECOVERING, NOT_FOUND, NO_EFFECT |
| DELETE /api/v1/inventory/:id | S | id uuid / query quantity? | Discard | 1 | ITEM_EQUIPPED, NOT_FOUND |
| GET /api/v1/leaderboard/categories | — | — | Empty | — | — |
| GET /api/v1/leaderboard/crowns | — | query around_me?=false, limit? | Crowns | Not compared | — |
| GET /api/v1/leaderboard/public-summary | — | — | Empty | — | — |
| GET /api/v1/leaderboard/:category | — | category slug / query around_me?=false, period?=alltime, seasonId? | Ranking | 3 | — |
| GET /api/v1/player | S | — | Empty | — | INTERNAL_ERROR, NOT_FOUND |
| GET /api/v1/player/attributes | S | — | Empty | — | NOT_FOUND |
| POST /api/v1/player/attributes | S | body attribute, points?=1 | Spend | 5 | INSUFFICIENT_ATTRIBUTE_POINTS, NOT_FOUND |
| GET /api/v1/player/buffs | S | — | Empty | — | — |
| GET /api/v1/player/equipment | S | — | Empty | — | — |
| PATCH /api/v1/player/settings | S | body settings (at least one) | Settings | 12 | INTERNAL_ERROR, NOT_A_TOWN, NOT_IN_ZONE |
| GET /api/v1/player/skills | S | — | Empty | — | — |
| POST /api/v1/player/starter-weapon | S | body weaponType | Weapon | 3 | ALREADY_CLAIMED, MISSING_TEMPLATE |
| PATCH /api/v1/player/tutorial | S | body step | Tutorial | 3 | INVALID_STEP, NOT_FOUND, TUTORIAL_COMPLETE |
| GET /api/v1/notifications/status | S | — | Empty | — | — |
| POST /api/v1/notifications/subscribe | S | endpoint URL, keys { p256dh and auth nonempty } | Subscribe | Not compared | — |
| DELETE /api/v1/notifications/unsubscribe | S | endpoint URL | Unsubscribe | Not compared | — |
| GET /api/v1/premium/purchases | S | — | Empty | — | — |
| POST /api/v1/premium/checkout | S | — | Empty | — | NOT_FOUND, STRIPE_NOT_CONFIGURED |
| POST /api/v1/premium/confirm | S | sessionId nonempty | Confirm | Not compared | STRIPE_NOT_CONFIGURED |
| GET /api/v1/discord/link | S | — | Empty | — | — |
| POST /api/v1/discord/link | S | code trimmed, uppercased, 8 ASCII letters or digits | Discord | Not compared | DISCORD_LINK_CODE_INVALID |
| GET /api/v1/premium/status | S | — | Empty | — | NOT_FOUND |
| POST /api/v1/pvp/challenge | S PVP Y | body targetId | Target or Refused | 11 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, INSUFFICIENT_LEVEL, INSUFFICIENT_TURNS, INTERNAL_ERROR, IS_RECOVERING, NOT_FOUND, NOT_IN_TOWN, NO_HP, ON_COOLDOWN, OUT_OF_BRACKET, SELF_CHALLENGE, TARGET_INSUFFICIENT_LEVEL, TURN_STATE_CHANGED |
| GET /api/v1/pvp/history | S PVP | query page?=1, pageSize?=10 | Pagination | Not compared | — |
| GET /api/v1/pvp/history/:matchId | S PVP | matchId uuid | Match | 1 | FORBIDDEN, NOT_FOUND |
| GET /api/v1/pvp/ladder | S PVP | — | Empty | — | — |
| GET /api/v1/pvp/notifications | S PVP | — | Empty | — | — |
| GET /api/v1/pvp/notifications/count | S PVP | — | Empty | — | — |
| POST /api/v1/pvp/notifications/read | S PVP | body matchIds? | Matches | Not compared | — |
| GET /api/v1/pvp/notifications/scouts | S PVP | — | Empty | — | — |
| GET /api/v1/pvp/notifications/scouts/count | S PVP | — | Empty | — | — |
| POST /api/v1/pvp/notifications/scouts/read | S PVP | body ids? | Scouts | Not compared | — |
| GET /api/v1/pvp/rating | S PVP | — | Empty | — | INTERNAL_ERROR |
| POST /api/v1/pvp/scout | S PVP Y | body targetId | Target or Refused | 1 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, INSUFFICIENT_TURNS, IS_RECOVERING, NOT_FOUND, NOT_IN_TOWN, TURN_STATE_CHANGED |
| GET /api/v1/quests | S | — | Empty | — | — |
| POST /api/v1/quests/bonus | S Y | — | Empty | — | ALREADY_CLAIMED, INCOMPLETE_DAILIES, NO_DAILIES |
| POST /api/v1/quests/:id/claim | S Y | id uuid | Id | 1 | QUEST_NOT_CLAIMABLE |
| POST /api/v1/quests/:id/reroll | S Y | id uuid | Id | 1 | NO_ALTERNATIVES, NO_REROLLS, QUEST_NOT_ACTIVE |
| GET /api/v1/resources | S | — | Empty | — | NOT_FOUND |
| GET /api/v1/resources/estimate | S | query type, turns | Rest | 1 | NOT_FOUND |
| POST /api/v1/resources/rest | S Y | body type, turns | Rest | 1 | INSUFFICIENT_TURNS, NOT_FOUND, RESOURCE_FULL, TURN_STATE_CHANGED |
| GET /api/v1/seasons/active | — | — | Empty | — | — |
| GET /api/v1/seasons/archives | — | — | Empty | — | — |
| GET /api/v1/seasons/:id/hall-of-fame | — | id text | Id | Not compared | — |
| GET /api/v1/shop | S | — | Empty | — | — |
| POST /api/v1/shop/purchase/:itemId | S Y | itemId uuid / body targetZoneId?, targetMobTemplateId?, targetContractId? | Purchase | 1 | BUFF_ALREADY_ACTIVE, EXPEDITION_LOCKED, INSUFFICIENT_GUILD_ROLE, INSUFFICIENT_TOKENS, INVALID_CONTRACT, IS_RECOVERING, LIFETIME_LIMIT_REACHED, MISSING_TARGET_CONTRACT, MISSING_TARGET_MOB, MISSING_TARGET_ZONE, MOB_NOT_FOUND, NO_CONTRACTS_AVAILABLE, NO_ELIGIBLE_RECIPES, NO_HOME_TOWN, OVER_ENCUMBERED, SHOP_ITEM_NOT_FOUND, WEEKLY_LIMIT_REACHED, WINDOW_NOT_EXPIRED, ZONE_NOT_DISCOVERED, ZONE_NOT_FOUND |
| GET /api/v1/skillpoints | S | — | Empty | — | — |
| POST /api/v1/skillpoints/allocate | S | body nodeId | Allocate | 1 | ALREADY_ALLOCATED, INSUFFICIENT_POINTS, NODE_NOT_FOUND, PREREQUISITE_NOT_MET, SKILL_GATE_NOT_MET |
| POST /api/v1/skillpoints/respec | S | — | Empty | — | INSUFFICIENT_TURNS, INTERNAL_ERROR, NOTHING_TO_RESPEC, NOT_FOUND, TURN_STATE_CHANGED |
| GET /api/v1/support/tickets | S A | query status?, limit?, createdAfter? | Tickets | 4 | — |
| POST /api/v1/support/tickets | S | body privacy, category, area, title, description, expectedBehavior?, actualBehavior?, reproductionSteps?, screen?, appVersion?, apiVersion?, browser?, device?, requestId?, sentryEventId?, attachments? | Ticket | 4 | — |
| GET /api/v1/support/tickets/export | S A | query status?, limit?, createdAfter? | Tickets | 2 | — |
| PATCH /api/v1/support/tickets/:publicId | S A | publicId ticket / body status?, note?, githubIssueUrl?~, duplicateTicketIds?, sensitivityFlags? | UpdateTicket | 7 | SUPPORT_TICKET_NOT_FOUND |
| GET /api/v1/templates | S | — | Empty | — | — |
| POST /api/v1/templates | S | body name, slots | CreateTemplate | 8 | ACTION_UNAVAILABLE, TEMPLATE_LIMIT, UNKNOWN_ACTION |
| GET /api/v1/templates/active | S | — | Empty | — | — |
| DELETE /api/v1/templates/:id | S | id text | Id | Not compared | ACTIVE_TEMPLATE, NOT_FOUND |
| PATCH /api/v1/templates/:id | S | id text / body name?, slots? | EditTemplate | 1 | ACTION_UNAVAILABLE, NOT_FOUND, UNKNOWN_ACTION |
| POST /api/v1/templates/:id/activate | S | id text | Id | Not compared | NOT_FOUND |
| GET /api/v1/training/cooldown | S | — | Empty | — | — |
| POST /api/v1/training/fight | S Y | body mobTemplateId, prefix?~=null | Training or Refused | 1 | ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, MOB_NOT_IN_BESTIARY, NOT_IN_TOWN, NO_ZONE, PREFIX_NOT_IN_BESTIARY, TRAINING_COOLDOWN |
| GET /api/v1/turns | S | — | Empty | — | NOT_FOUND |
| GET /api/v1/vex/exchanges | S | — | Empty | — | CONFIG_ERROR, NOT_FOUND |
| POST /api/v1/vex/exchanges/:exchangeKey/purchase | S Y | exchangeKey nonempty / body targetItemId? | Vex | 3 | AUGMENT_ALREADY_APPLIED, BACKPACK_FULL, CONFIG_ERROR, INSUFFICIENT_GOLD, INSUFFICIENT_ITEMS, INVALID_TARGET, ITEM_STASHED, NOT_FOUND, TARGET_REQUIRED |
| GET /api/v1/zones | S | — | Empty | — | NO_ZONES_CONFIGURED |
| POST /api/v1/zones/travel | S Y | body zoneId | Zone | 1 | ALREADY_IN_ZONE, ENCOUNTER_SITE_LOCKED, EXPEDITION_LOCKED, INSUFFICIENT_TURNS, IS_RECOVERING, NOT_FOUND, NO_CONNECTION, NO_CURRENT_ZONE, OVER_ENCUMBERED, TURN_STATE_CHANGED, ZONE_NOT_DISCOVERED |
| GET /health | — | — | Empty | — | — |
| GET /health/live | — | — | Empty | — | — |
| GET /health/ready | — | — | Empty | — | — |

## Optional routes

Bot means a verified internal key. The server checks the webhook limit before the body,
and checks the signature before reading JSON. These additions have separate recordings.

| Operation | Guards | Fields | Input |
|---|---|---|---|
| DELETE /api/v1/discord/link | S | - | Empty |
| GET /api/v1/admin/premium/purchases/:playerId | S A | playerId nonempty | Id |
| GET /api/v1/discord/duels/:duelId/replay | Bot | duelId / query page?=1 | DiscordReplay |
| GET /api/v1/discord/items/lookup | Bot | query q | DiscordSearch |
| GET /api/v1/discord/links/unsynced | Bot | query guildId | DiscordGuild |
| GET /api/v1/discord/mobs/lookup | Bot | query q | DiscordSearch |
| GET /api/v1/discord/notifications/pending | Bot | query limit? | DiscordLimit |
| GET /api/v1/discord/notifications/preferences | Bot | query guildId, discordUserId | DiscordUser |
| GET /api/v1/discord/resources/lookup | Bot | query q | DiscordSearch |
| GET /api/v1/discord/support/tickets/:publicId/action-context | Bot | publicId | Id |
| GET /api/v1/discord/support/tickets/unposted | Bot | query limit? | DiscordLimit |
| GET /api/v1/discord/users/:discordUserId/profile | Bot | discordUserId / query guildId | DiscordUser |
| GET /api/v1/discord/users/:discordUserId/rank/:category | Bot | discordUserId, category / query guildId | DiscordRank |
| GET /api/v1/discord/users/:discordUserId/skills | Bot | discordUserId / query guildId | DiscordUser |
| GET /api/v1/discord/users/:discordUserId/turns | Bot | discordUserId / query guildId | DiscordUser |
| GET /api/v1/discord/wiki/search | Bot | query q | DiscordSearch |
| POST /api/v1/discord/duels | Bot | body guildId, channelId, challengerDiscordUserId, targetDiscordUserId | DiscordDuel |
| POST /api/v1/discord/duels/:duelId/message | Bot | duelId / body messageId | DiscordMessage |
| POST /api/v1/discord/duels/:duelId/resolve | Bot | duelId / body acceptedByDiscordUserId | DiscordResolve |
| POST /api/v1/discord/link-codes | Bot | body discordUserId, discordGuildId | DiscordLink |
| POST /api/v1/discord/links/:id/synced | Bot | id | Id |
| POST /api/v1/discord/notifications/ack | Bot | body deliveredIds, failedIds | DiscordAck |
| POST /api/v1/discord/notifications/preferences | Bot | body discordGuildId, discordUserId, type, enabled | DiscordPreference |
| POST /api/v1/discord/reports | Bot | body ticket fields, discordGuildId, discordUserId | DiscordReport |
| POST /api/v1/discord/support/tickets/:publicId/archive-thread | Bot | publicId / body actorDiscordUserId | DiscordArchive |
| POST /api/v1/discord/support/tickets/:publicId/status | Bot | publicId / body status, actorDiscordUserId | DiscordStatus |
| POST /api/v1/discord/support/tickets/:publicId/thread | Bot | publicId / body threadId, createdByDiscordUserId | DiscordThread |
| POST /api/v1/discord/support/tickets/:publicId/triage-message | Bot | publicId / body guildId, triageChannelId, triageMessageId | DiscordTriage |
| POST /api/v1/discord/xp/adjustments | Bot | body discordGuildId, actorDiscordUserId, targetDiscordUserId, amount, reason | DiscordAdjustment |
| POST /api/v1/discord/xp/messages | Bot | body discordGuildId, discordUserId, channelId, messageId, messageFingerprint | DiscordXp |
| POST /api/v1/discord/xp/role-sync | Bot | body profileId, discordGuildId, discordUserId, roleId, level, syncedAt? | DiscordRole |
| POST /api/v1/premium/webhook/stripe | 60 per address per minute | raw body and Stripe-Signature | Empty |
