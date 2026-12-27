# Playable achievement chains and titles

Bring the original [achievement catalogue](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/achievementDefinitions.ts), [chain ordering](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/utils/achievementChains.ts), [player service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/achievementService.ts) and [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Achievements.tsx) to the native game. Use the original text, thresholds, tiers, rewards, secrets and title styles. Preserve original IDs and type distinctions. A locked secret hides its name and description. Only an unlocked title can be equipped. Clearing it is free. The chosen title must follow that player across pages and restarts.

## Progress

Track the original distinction between incrementing a counter and checking a milestone. Use the actual [stat sources](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/statsService.ts) and [event subscriptions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/routeHelpers.ts) for direct hunts, voyages, site battles, gathering, crafting and Forge operations. Do not treat a quest signal as an achievement event. In particular, distinguish a resource recipe from a potion or individual item. Do not convert a successful legendary upgrade into a legendary craft. Handle exact and multiple threshold crossings, partial exploration, paid failures, level changes, discoveries, all nineteen monster families, bestiary visibility and knockout versus escape.

Derive what can be supported by old save data. Old files lack historical totals for some actions, and their prefix sightings do not distinguish every failed ambush from a direct fight. Never recreate missing counts, dates or unlocks. New player setup must make tracking available from the beginning. An existing player must be able to start tracking without losing earlier effects or rewriting the file on a GET. Keep achievements independent of opening the quest board. Report the exact starting point, conservative migration choices and remaining limitations. Unsupported guilds, world events, bosses, player duels, premium purchases, external identities, casino and crown signals cannot issue local awards.

## Presentation and claims

Group exactly as the original, including sorting by tier when supplied and threshold otherwise. Prioritize unclaimed rewards, then incomplete tiers, then the final tier. Show category and global totals, the unclaimed count, progress, the recorded unlock instant on earned cards, the active title and an explanation of unavailable sources. Bound every entry, claim and title to the right player and current revision. Identify an unknown achievement when refusing its claim. An ordinary action and all resulting unlocks are one durable change. Reading, replaying and retrying cannot duplicate an award.

Allow players to claim the discovery turn reward once using the original effective balance, cap and fractional-progress rules. Connect the two lifetime-limited prestige titles to the quest shop without granting free titles or automatically equipping them. Keep the support title reserved. Establish original claim behavior and all reward descriptors in the comparison. Attribute points and the nineteen legendary family items require wider verified character and equipment bounds. Keep those rewards visibly pending until the corresponding integrations deliver usable points and items. Never label an undelivered reward as collected. Preserve earlier records and the 64 KiB limit.

## Evidence

Compare every definition, relevant threshold, selection, eligibility and title with the pinned services and helpers. Exercise several events in one change, duplicate unlocks, earlier characters, ordinary play, revision conflicts, lost replies, restart, corrupted records, mixed profiles, stale title and purchase forms, and exact and capped refunds. Challenge the verified decisions with negative controls. Record build cost and local performance. Keep the counts of original definitions, implemented signals, supplied profiles and actual playable paths separate. No production player, service or credential may be used.

## Sources added later, 27 December 2026

The text above stays as it was agreed. This section replaces the last sentence of "Progress".

Guilds, world bosses, the Arena, the casino, salvage, the guide for new players and the weekly crowns are part of the game now, and players can earn their achievements. World bosses, the Arena, guilds and crowns exist only in a private group. Three achievements have no source. Two ask for a legendary item made by hand, but an epic item is the best that a craft can give, in the original too. One asks for a linked account, and this game links none.

The title Champion comes with the Champion time that the host of a private group gives. Questmaster and Token Hoarder come from the quest shop.
