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

Keep the last 100 records. The oldest goes first. If a save would grow beyond its 65,536 bytes, first give up the sites and places that time has emptied, as before. If that is not enough, the oldest fights go until the save fits. Nothing that a player can still use is ever given up. So the list can never be the reason for refusing an action.

Save the number of salvage orders and of salvaged pieces with the list. A character without a fight and without a salvage since the update keeps the old bytes. The first of either starts the new part of the save. The last fight of an older save stays on its own page and does not enter the list.

A [site chest](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/chestService.ts#L498-L515) can give gear without spending any boss trophies. The [four recipes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/recipes.ts#L299-L303) return either two or three Alpha Wolf Fangs or Spirit Essences per piece. Count those returns even when the piece came from crafting. The game keeps no record of the trophies spent on crafts.

When either total is positive, append `T`, the lifetime fangs returned and the lifetime essences returned after the fights in PR51. Each total must be zero or at least two. Divide each by three and round up. The sum of these minimum piece counts cannot exceed the number salvaged. Keep the totals when the oldest fights give way. In the check for [Vex](../vex/CONTRACT.md), held and spent trophies of each kind can now exceed four per victory by at most the recorded returns of that kind.

A record that no fight could have written makes the save invalid: an unknown opponent, a room that its site does not have, experience or loot without a victory, lost gold with one, more rounds than the mode allows, or times out of order. A fight in the future means that the clock was set back and stops the start with `CLOCK_RANGE`. The counts have to agree with each other and with the number of accepted actions.

## Achievements

Two achievements count salvaged pieces: [Scrapper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/achievementDefinitions.ts#L286-L301) at 50 and Recycler, with the title "The Recycler", at 500. A batch counts every piece that it took. Nothing could be salvaged before this update, so every character starts at zero. No quest, ranking or other statistic of the original counts salvage or repairs. The turns spent on them do not count as spent turns either.

## What a player sees

- **Salvage** lists the spare weapons and armor in the backpack and the stash with rarity, durability, price in turns and what comes back. Choose up to fifty and salvage them together. "Select all" chooses the first fifty. Outside a town the page says where to go. Pieces without a recipe are listed as not salvageable. The original refuses them only after the click.
- **A single piece** also has the order on its own card in a town. It asks for confirmation from the rarity on that the player chose in the settings, like discarding and selling. The rarity of a piece counts, also if nobody has worn it yet.
- **A group of up to fifty** has its own button and shows what all of its pieces cost together. It asks once if one of its pieces has the chosen rarity. The original asks only for a single piece.
- **Repair all** appears on the equipment page when something worn is damaged, with the total price. It lists each piece, its price and whether it is broken, warns that maxima drop and that a piece can be lost, and then asks.
- **Earlier fights** shows the list, the filters and the pages. Each record opens in place.

This edition has no scripts, so the price of a selection appears only after the order. The page shows every single price and the price of the whole group.

## Joined rules, 26 December

Both salvage orders require an active season in seasonal play. Check for an open site fight before a guild expedition, then check the facility and the items. The errors are `ENCOUNTER_SITE_LOCKED` and `EXPEDITION_LOCKED`. Neither lock affects repairs. Exclude all soulbound gear, including rewards brought back from a season. The local edition omits the online request limit.

[Guild tax](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildTaxService.ts#L57-L108) applies once to the entire salvage order. Divide its cost by the fraction left after tax and round up. Charge that many turns and record the guild share in the same save. Zero stays free.

PR51 wraps PR50 and sits inside PR52 when present. Keep the resolution mode in each room record. The [manual fight](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteManualCombat.ts#L541-L629) enters history once on settlement, never on intermediate rounds or if payment fails. The native site rules allow 1,000 rounds by hand. Automatic fights still stop at 100. If space runs out, drop expired places first, then earlier journey hops if present, then the oldest fights.

## Added on 25 December

A comparison of both games found gaps that players notice every day. These rules close five of them. They change no rule above.

### See what changes before you wear something

Next to the button that wears a spare piece, show how it differs from the piece in the same place. Compare [eleven values](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Equipment.tsx#L89-L101) in this order: attack, armor, magic defense, health, dodge, accuracy, magic power, ranged power, luck, critical chance and critical damage. Each value of a piece is the one of its kind plus its own bonuses. An empty place counts as zero. List only the values that differ. Wear makes no difference, so a broken piece counts as if it were repaired. If nothing differs, say so. The original says nothing then. It also shows critical values as fractions of one, and this edition shows whole percent.

### Sell many things at once

An order names one to fifty stacks or pieces from the backpack and works [only in a town](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/inventory.ts#L337-L359). Outside, refuse with `NOT_IN_TOWN`. [Leave out without a message](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sellService.ts#L58-L90) whatever is not there, is worn, lies in the stash, is soulbound or has no price. A stack goes as a whole. Naming it twice counts once. Pieces that are alike in everything share one number, as in a salvage. Each of the others brings what it would bring alone. If nothing is left, say so and save nothing. If the gold would exceed 2,147,483,647, refuse the whole order with `GOLD_LIMIT`. The original does not know this limit.

The original also offers this mode in the stash. But its server leaves out every stashed item, so that order sells nothing for 0 gold. Keep the rule, but do not offer a button that does nothing.

The group on the page shows what all of its goods bring together. It asks once if one of its pieces has the rarity from the settings. Stacks have no rarity and never ask, as before.

### Drink every health potion

Outside a fight, [use](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/consumableService.ts) not only the Minor Health Potion, but also the Health Potion for 150 and the Greater Health Potion for 400. The potion may lie in the backpack or in the stash, and the character may be anywhere. It costs no turns. Health rises by the amount of the potion, but not over the maximum, and the clock of natural recovery starts again. One potion is used up.

Refuse in this order: `NOT_FOUND`, `INVALID_ITEM_TYPE` for anything that is no potion, `COMBAT_ONLY` for all other potions, `IS_RECOVERING` after a knockout and `FULL_HP`. The original also knows `NO_EFFECT`, but every potion here has an effect.

Every potion says [what it does](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Crafting.tsx#L98-L154), in the workshop, in the backpack and in the stash.

### Recent activity, a fight as text and the search in the stash

- **Recent activity** on the first page lists up to one hundred messages of the last actions with their time, the newest first. The original keeps them [in the open browser window](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/hooks/useActivityLog.ts) and loses them when it is loaded again. Here the running program keeps them for each character and loses them when it stops. They are never saved.
- **A fight as text.** The original has a [button](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/common/CopyButton.tsx) that copies a fight. That needs a script. Show the [same text](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/combatShare.ts#L77-L125) in a field that the player can mark and copy, for the last fight against one opponent. The original has another text for rooms of a site. Leave that out.
- **Find something in the stash.** The original has a field for a part of the name. In the group game such a form would put the private form token into the address. Offer the letters of the alphabet as links instead. A letter shows the things in the stash with a word that starts with it. Only what is shown can be marked, as in the original.

### Pictures

Show the pictures of the original behind the equipment, the backpack, the forge and the eight crafts.

### Evidence for these additions

Run the original functions for the eleven differences, the sale of many things, the use of a potion, the texts of the effects and the text of a fight, and compare them with the native ones. Prove the difference, the sum of a sale and the dose of a potion. Plant faults for each of them. Play all of it over HTTP with repeated forms, refusals and a restart.

## Evidence

Run the original salvage routes, the repair service and the list route themselves, with stand-ins for the database and the clock and with supplied random draws. Compare every recipe at every skill level that matters, every refusal and its order, mixed batches, repairs with equal draws, and lists with filters, orders and pages. The expected values must never come from native code. State which database conditions a stand-in replaces. Prove the returns, the price, the order of the refusals, the sums of a batch, the bill and the draws of a repair, what a record may claim, how many records stay, the filters, the order and the pages. Plant one fault for each important rule and require the proof to refuse it for that reason.

In the application, play real campaigns over HTTP: salvage one piece and many from both places, repair worn gear until a piece breaks for good, fight in every way that gets a record, repeat and delay forms, restart, damage the save and fill it to its limit. Play saves of the released game before and after the first new action. All older campaigns have to pass.
