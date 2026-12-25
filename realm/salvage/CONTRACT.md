# Take spare gear apart, repair everything you wear and look back at earlier fights

Port three features of the original that have no native counterpart yet: [salvage](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/salvage.ts) with its [helpers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/helpers.ts), the [repair of all worn gear](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/repairService.ts) and the [combat history](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/combat/logs.ts) with its [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/CombatHistory.tsx). A player turns spare weapons and armor back into some of their materials, one piece or up to fifty at once, repairs everything worn with one order and finds earlier fights again after a restart.

## Salvage one piece

Salvage needs a place with [crafting facilities](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed.ts#L96-L103). Only the two towns have them. How good they are does not matter here, although crafting depends on it. The piece may lie in the backpack or in the stash. What comes back goes to the same place.

**What comes back.** Return 60 percent of each material of the recipe that makes the piece, and round each amount down. The original multiplies by 0.6 in binary64. For every amount in use that equals `amount * 3 / 5` in whole numbers. If rounding leaves nothing at all, one unit of one material comes back. The original looks for the largest amount there. But rounding leaves nothing only if every amount is one, so the first material always wins. Rarity, durability, bonus stats and earlier upgrades change nothing. A legendary sword returns as much as a common one. What [Vex](../vex/CONTRACT.md) did to a piece is lost with it. There is no random draw, no experience and no gold.

**The price** is 50 turns. Each level of the crafting skill above the level of the recipe saves ten of them, so a piece five levels below the skill is free. A recipe that a site chest has to teach saves nothing until the character has learned it. A free salvage leaves the turn bank and its clock alone.

**Refuse in this order.** A refused order changes nothing.

| Case | Code |
|---|---|
| The place has no crafting facility | `NO_CRAFTING_FACILITY` |
| There is no such item | `NOT_FOUND` |
| It is no weapon and no armor | `INVALID_ITEM_TYPE` |
| It is worn | `ITEM_EQUIPPED` |
| It is soulbound | `ITEM_SOULBOUND` |
| No recipe makes it | `NOT_SALVAGEABLE` |
| Too few turns | `INSUFFICIENT_TURNS` |

The original also refuses a stack of equipment, but neither game ever stacks any. It has no way to lock an item, so there is no such refusal. A recovering or over-encumbered character may salvage. A full backpack is no obstacle either, because the materials are always added. That can leave the backpack over its limit, as in the original. A stack holds at most 1,000,000 units in this edition. If the materials do not fit into it, refuse the whole order with `STOCK_LIMIT`. The original knows no such limit.

## Salvage many at once

An order names one to fifty pieces from the backpack, the stash or both. Naming a piece twice counts once. Pieces that are alike in everything can share one number in this edition. Each repeat of that number then means one more of them, as far as there are any.

Leave out without a message whatever is not there, is no weapon or armor, is worn, is soulbound or has no recipe. If nothing is left, refuse with `NO_SALVAGEABLE_ITEMS`. Everything that is left costs the sum of its single prices and is salvaged in one step. With too few turns nothing is. Round for each piece before adding, so a batch returns exactly what its pieces would return one by one. Materials of stashed pieces go to the stash, the others to the backpack. The message adds both up in the order in which the materials first appear.

## Repair everything worn

Take every worn weapon and armor whose durability is below its maximum. A backpack has none and is never damaged. The order costs the sum of the prices of the single repairs: 50, 75, 100, 125 or 150 turns from the first tier to the fifth, and half as much again, rounded up, for a broken piece. Charge the whole price before the first repair. With too few turns, refuse with `INSUFFICIENT_TURNS` and repair nothing. If nothing is damaged, say so. That costs nothing and saves nothing.

Every repaired piece takes one random draw and loses part of its maximum, under the same rule as a single repair: one point for legendary, up to two for epic, three for rare, four for uncommon and five for common pieces. The new maximum is also the new durability. A piece whose maximum reaches zero is gone. Undamaged pieces take no draw and stay as they are.

The original sets no order for the pieces, but the order decides which draw belongs to which piece. Use the order in which the original [creates the places](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/types/player.types.ts#L107-L120): head, neck, chest, gloves, belt, legs, boots, main hand, off hand, ring, charm, backpack.

A repair needs no town and works while the character recovers, like a single one. The original lowers the price of a single repair for some guilds, but not the price of this order. Whoever adds guilds has to keep that difference.

## Earlier fights

**What gets a record.** Keep one for every fight that the original lists: a [fight against a chosen opponent](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/startRouteService.ts), an ambush [while exploring](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts) or [on the road](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.ts), and each attempt at a [room of a site](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatService.ts). Training bouts, world bosses and fights between players have their own pages and get none.

**What a record says.** The time, the zone, the outcome, the number of rounds, the experience and the loot. A fight against one opponent adds its name, prefix and rank. A room adds the site, the number of the room, how many rooms the site has and whether the game or the player fought it. Add the gold that a defeat cost. The original shows it only right after the fight. Loot is what went into the backpack, not what had to wait outside, and for a room the content of the chest that opened after it. The experience is what the opponents are worth after a victory, and zero otherwise. As in the original, that can be more than the character gained, because repeated fights earn less. An ambush on the road belongs to the zone that the character was leaving.

**Order and pages.** Show the newest first or the most experience first, then the newest among equals. The fights of one trip have the same time. The original leaves their order open. Here the later one counts as newer. Show eight on a page and at least one page.

**Filters** for the outcome, the source, the zone and the opponent work together. The lists of zones and opponents come from all records and are sorted by name. Keep these surprises of the original:

- "Fled" finds nothing, because no fight ends that way.
- A fight that nobody won after 100 rounds is listed as "Unknown", and no outcome finds it.
- An opponent never finds a room, but a zone does.
- The page offers no filter for chosen fights, although its address accepts one.

The original can also search for a part of a name. Leave that out. The two lists find the same fights, and in the group game a search form would put the private form token into the address.

**What is missing** compared with the original is the round-by-round log of each earlier fight. It would take several kilobytes each time. The latest fight of each kind keeps its full log on its own page, as before.

## What a save keeps

Keep the last 100 records. The oldest goes first. If a save would grow beyond its 65,536 bytes, the list gives way before anything else. First the game does exactly what it did without the list, which is to give up sites and places that time has emptied. Then as many of the newest records stay as fit into the rest. So the list can never be the reason for refusing an action, and it can't displace anything else.

Save the number of salvage orders and of salvaged pieces with the list. A character without a fight and without a salvage since the update keeps the old bytes. The first of either starts the new part of the save. The last fight of an older save stays on its own page and does not enter the list.

A record that no fight could have written makes the save invalid: an unknown opponent, a room that its site does not have, experience or loot without a victory, lost gold with one, more than 100 rounds, or a time in the future or out of order. The counts have to agree with each other and with the number of accepted actions.

## Achievements

Two achievements count salvaged pieces: [Scrapper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/achievementDefinitions.ts#L286-L301) at 50 and Recycler, with the title "The Recycler", at 500. A batch counts every piece that it took. Nothing could be salvaged before this update, so every character starts at zero. No quest, ranking or other statistic of the original counts salvage or repairs. The turns spent on them do not count as spent turns either.

## What a player sees

- **Salvage** lists the spare weapons and armor in the backpack and the stash with rarity, durability, price in turns and what comes back. Choose up to fifty and salvage them together. "Select all" chooses the first fifty. Outside a town the page says where to go. Pieces without a recipe are listed as not salvageable. The original refuses them only after the click.
- **A single piece** also has the order on its own card in a town. It asks for confirmation from the rarity on that the player chose in the settings, like discarding and selling. A batch asks nothing, as in the original.
- **Repair all** appears on the equipment page when something worn is damaged, with the total price. It lists each piece, its price and whether it is broken, warns that maxima drop and that a piece can be lost, and then asks.
- **Earlier fights** shows the list, the filters and the pages. Each record opens in place.

This edition has no scripts, so the total price of a selection appears only after the order. The page shows every single price.

## Outside this increment

A fight that stays open inside a site and an expedition of a guild do not exist here yet. The part of the game that adds one of them must refuse salvage while it lasts, before all other rules, with `ENCOUNTER_SITE_LOCKED` or `EXPEDITION_LOCKED`. Repairs stay possible there, as in the original. So far only the two shields of Vex are soulbound. Expeditions and seasons will add more.

Leave out the guild tax on the price of a salvage, the check for an active season and the limit of twenty requests a minute. They belong to guilds and seasons or need an online service. Leave out the button that copies a fight as text, because it needs a script.

## Evidence

Run the original salvage routes, the repair service and the list route themselves, with stand-ins for the database and the clock and with supplied random draws. Compare every recipe at every skill level that matters, every refusal and its order, mixed batches, repairs with equal draws, and lists with filters, orders and pages. The expected values must never come from native code. State which database conditions a stand-in replaces. Prove the returns, the price, the order of the refusals, the sums of a batch, the bill and the draws of a repair, what a record may claim, how many records stay, the filters, the order and the pages. Plant one fault for each important rule and require the proof to refuse it for that reason.

In the application, play real campaigns over HTTP: salvage one piece and many from both places, repair worn gear until a piece breaks for good, fight in every way that gets a record, repeat and delay forms, restart, damage the save and fill it to its limit. Play saves of the released game before and after the first new action. All older campaigns have to pass.
