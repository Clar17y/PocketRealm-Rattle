# Sell the remaining scrolls of the token shop

A player with quest tokens can buy every scroll of the original shop that does not need a guild, choose a zone or a monster where one is needed, see all active effects in one list and feel each effect in later play. Follow the original [catalogue](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed.ts#L384-L408), [purchase service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L81-L158), [effect service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/buffService.ts) and [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Quests.tsx#L168-L444). This extends the [first three scrolls](../tokens/CONTRACT.md) and the two titles. Their rules and saved bytes stay as they are.

## Twelve products

| Product | Tokens | Per week | Effect |
|---|---|---|---|
| Attribute Reset Scroll | 40 | 1 | All spent attribute points become free again |
| Efficiency Reset Scroll | 35 | 2 | Clears the experience windows, once all have expired |
| XP Boost Scroll | 25 | 2 | +10% experience for 100 grants |
| Gathering Yield Scroll | 25 | 2 | +15% yield for 50 gathers |
| Crafting Fortune Scroll | 30 | 2 | +10% crafting crit for 30 crafts |
| Combat Power Scroll | 30 | 2 | +10% damage for 50 combats |
| Iron Skin Scroll | 30 | 2 | +10% defence for 50 combats |
| Durability Shield Scroll | 20 | 2 | No wear for 50 combats |
| Teleport Scroll | 15 | 3 | Moves to any discovered zone |
| Hearthstone | 10 | 5 | Moves to the home town |
| Bestiary Tome | 35 | 1 | Completes the entry of one monster |
| Recipe Scroll | 30 | 1 | Teaches one random advanced recipe |

None has a lifetime limit. Check in the order of the service: known product, tokens, weekly limit, lifetime limit, an active effect of the same kind, then the conditions of the effect itself. The first failure decides the message. A refused purchase changes nothing, because the original [rolls the payment back](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L95-L155) with the effect. Weeks start on Monday at 00:00 UTC. A purchase costs no turns, needs no town and is allowed while recovering, except for the two that move the player.

Every form names the product, its target and the revision it was made for. Reading a page never writes. A repeated or stale form, a lost reply or a restart must never pay twice or grant an effect twice.

## Active effects

Effects in the original end by use, never by time. There is no end date to show. List the [active ones](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/buffService.ts#L10-L25) with their remaining uses, the oldest purchase first, including Forge Luck and Forge Protection. Different kinds work together. The same kind cannot be bought again before its last use.

- **XP Boost.** Every [experience grant](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/xpService.ts#L26-L148) uses one charge, also one that pays nothing because the window is full. A fight won with several skills makes [one grant for each](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combatOrchestrationService.ts#L289-L339). Add the scroll and guild percentages together up to 50%. Apply that bonus after efficiency and round down once. Skill level, skill points and character experience come from the raised value, the window counts the unraised one. This holds for hunts, ambushes on journeys and roads, rooms, boss victories, gathering and crafting.
- **Gathering Yield.** One gather uses one charge. Add the guild and scroll percentages before multiplying the yield after the [level bonus and before the champion bonus](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts#L295-L320). The whole batch is rounded once.
- **Crafting Fortune.** One craft order uses one charge, whatever its quantity. Add the guild and scroll crit bonuses before dividing by 0.002 and rounding down. Without a guild, equipment is rolled as if the player had [50 more luck](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts#L142-L155). A material or potion gains nothing but [uses the charge](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts#L268-L271) as well. Keep that and say so.
- **Iron Skin.** Raises physical defence after any guild bonus by 10%, rounded down, never magic defence.
- **Durability Shield.** The player's equipment loses nothing.
- **Combat Power.** The original raises two damage values and then [replaces both](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateActions/offensive.ts#L55-L63) with those of the chosen action. The scroll is used up and named in the report, but no hit changes. Keep that, prove it with the original engine and tell the player before the purchase.

The three combat scrolls count [direct hunts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/startRouteService.ts#L164-L283) and [ambushes while exploring](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts#L208-L268), won or lost, one charge each per fight. On a journey the first fights are covered until the charges end. The report identifies that range separately for each combat scroll. Fights on the road, in rooms, against world bosses and between players neither use nor feel them.

## Resets and knowledge

Attribute Reset adds up all six attributes, sets them to zero and [returns the sum](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L220-L244). Stored health stays, so the shown value only falls to the new maximum. An empty allocation is accepted and paid. Older reports keep the attributes they were fought with.

Efficiency Reset is refused while the youngest experience window is less than twelve hours old. When it is allowed, [every window has expired](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L255-L271) and would start anew with the next grant anyway. The product therefore never changes a result. Keep it, and say so before the purchase.

A Bestiary Tome raises the [kills of one monster](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L347-L393) to at least one and its kills of each of the ten variants to at least ten. It never lowers a count. The screen offers monsters with a kill. The service accepts any, so a direct request does too. The raised counts appear wherever the original reads them: the monster's page, quests for variants, [achievement totals](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/statsService.ts#L130-L243) and the kill ranking. The purchase itself unlocks no achievement. The next victory does.

A Recipe Scroll chooses evenly among the [advanced recipes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L395-L422) that are unknown and whose crafting level is reached, in the order of the original seed. Without one it is refused. Draw outside the adventure and quest streams.

## Two ways to move

[Teleport](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L273-L312) needs a target, then a player who is neither recovering nor without health nor overloaded, then a known zone. Check recovery and stored health before the expedition lock and that lock before the backpack. Passive regeneration alone cannot lift a stored zero. The [Hearthstone](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L314-L345) checks the same without a target. Both cost no turns, meet no enemy, count as no journey and also accept the present zone. A teleport into a town neither makes it the home town nor reveals its neighbors. Only [walking there](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.ts#L175-L300) does. The zone left behind becomes the way back, which is free only if the two are neighbors.

So a player can now stand in a town that is not the home town. Allow that on the map and in the save only after such a purchase.

## Native controls and older characters

The catalogue ships with the game. The server renders it and the active effects together, so the [separate loading, error and empty states](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Quests.tsx#L335-L527) for a downloaded catalogue cannot occur. The shop keeps the category order, product names, descriptions and target prompts. It explains refusals on the card and asks for confirmation with the remaining balance because a purchase cannot be undone. After payment the receipt names the effect. A failed submission shows the reason and a way back. The quest board shows the same active effects. Purchases in the same millisecond appear in revision order.

Every native character has a home, so the Hearthstone always has a destination. On early saves both travel products wait for the first hunt and exploration in Forest Edge. The wider map needs those two records to store a position. New characters already have them. The older two-zone record continues to describe town or wilderness for the original calculators. Only the wider map decides whether a return is free.

The monster chooser follows the [discovery test](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L108). When it has no entries, explain that the player can defeat a monster first. A direct request still follows the purchase service. For a recipe lesson the native game uses one word from the adventure seed mixed with the purchase time, leaving both saved random streams unchanged. The original query has no explicit sort order, so the seed order fixes the draw for replay.

## The save

PR52 sits inside PR53 (journeys) and PR55 (training), outside PR51 (salvage), PR50 (first steps), PR39 (host), PR38 (seasons) and older records. It appears with the first of these purchases, when a season brings home knowledge from a tome, or when Forge Protection was bought before a Forge Luck that is still active. Every other save keeps its bytes. It holds the week, the purchases of this week and in total, the remaining uses, the order of all active effects, the time of the last attribute reset, the recipes and monster entries from scrolls, a mark for a position reached by scroll, and for each kept report how many of its first fights or grants every effect covered. A report is replayed from the save, so nothing else may decide later what covered it.

- Tokens earned equal the balance plus the spending on scrolls, titles and these products. Purchases of earlier weeks were payable from the awards of earlier weeks.
- Spending is the sum of price times purchases. Counts of this week stay within the limit, older ones within the limit times the weeks since the board opened.
- Remaining uses and covered fights together never exceed the uses that were bought.
- Each active effect stands in the order exactly once.
- The scrolls taught exactly as many recipes as were bought, and none that was also found.
- Attribute points, spent and free together, are the same before and after a reset.
- Every purchase is one accepted revision.

Refuse a record that breaks one of these, as well as any other form of the same content. The reports, positions, levels and payments of a character without PR52 are checked exactly as before. With it, only the check that the purchase explains is relaxed.

## Outside this increment

The guild page handles Guild Contract Reroll. The host can set a new home separately. Journeys over several zones, live updates, tracking and training belong to other areas.

The season guard covers purchases. Only Teleport Scroll and Hearthstone are locked on an expedition. Each realm has its own purse and effects. A [season merge](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonMergeService.ts#L246-L342) adds base and variant counts separately and brings home recipes. PR38 keeps actual victories and learned recipes. PR52 keeps the extra knowledge from seasonal tomes, separate from local purchases so the extra variant counts never inflate the kill ranking. The last room fought by hand or template has its own count of boosted grants in PR52 alongside the seven older reports. After the last shield charge, the original still names the shield for a later ambush that happened to cause no wear. Name it only for fights it covered.

## Evidence

Run the pinned purchase, effect, experience, gathering, crafting and combat code with stand-ins for its database and clock, and compare every product, refusal, order of failures, charge, bonus, position and count with the native rules. Expected values never come from native code. Show that Combat Power leaves whole fights unchanged and Iron Skin does not. Prove payment, weekly history, charges, the raised experience and its inverse, defence, positions, the raised counts and the refund. Plant a fault in each and require the proof to refuse it.

In the application, buy and use everything over HTTP. Include stale and repeated forms, every refusal, the last charge inside a journey, the change of the week, damaged records, restarts and kills at a write, and old saves. Then run all earlier campaigns with the same program.

## What a scroll does not ask, 27 December 2026

The text above stays as it was agreed. This section adds to "Two ways to move".

The [original's two functions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L273-L345) look at recovery, the expedition, the load and the zone, and at nothing else. So neither does a scroll here.

- **Waiting loot.** Walking asks about it first. A scroll does not. The loot stays and can still be claimed.
- **A room fought by hand.** Walking is refused in the middle of one. A scroll is not. The lock ends with the zone and the fight keeps its round, as after every [forced move](../siteplay/CONTRACT.md#starting-and-leaving). It goes on when the player is back and resumes it. A scroll to the present zone leaves the room as it is.

## The amount before the scroll, 27 December 2026

The text above stays as it was agreed. This section adds to "Evidence".

A saved report holds what was paid, and the game also needs the amount before the scroll. A guild can add a bonus of its own now. So the game [searches](../app/src/guild_log.rt) for the amount that both together raise to the payment, raises it once more and refuses the save if the result differs. This search is tested, not proved.

The proved inverse covers the scroll alone, and the game does not ask it. The proof says that its answer is always right, and that it finds every amount to which the scroll adds exactly a tenth, rounded down. The [comparison](../checks/shop_replay.mjs) shows that the original adds just that to each amount up to ten million.
