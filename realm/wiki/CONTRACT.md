# Read the rules of the game you are playing

Port the [rule wiki](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/wiki) of the original to the private local game: the index and its 34 pages in the [order and grouping of the original navigation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/wiki/wikiNavigation.ts). A player can read every page in solo and in party mode, before and after signing in, on a phone and on a desktop screen, without JavaScript.

The wiki describes the native game. The original builds its tables from its own [constants](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts) but types its formulas and explanations by hand. Some of those no longer match its own code. A native page states what the native game does.

## What a reader can do

- Open `/wiki` and choose one of 34 pages at the addresses of the original, `/wiki/<section>/<page>`. Every other address below `/wiki` gives the normal 404 page. There is no other form of the same address: no trailing slash, no capitals, no query.
- Move between pages with a list of all sections, a breadcrumb and the related pages of the original. The list is a closed `details` element above the article on a narrow screen and in place on a wide one. The section of the current page is marked.
- Go back to the game from every page. The front page, the character list, the invitation page and the game itself lead to the wiki.

The pages are the same for everybody. They need no character, session or cookie, read no save and write nothing. In party mode a visitor without a session can open them like the pages for signing in, registering and recovering a password. They name no character and hold no form, so they need no form token.

## Where every number comes from

A number that the native game also uses is computed for the page by the native constant or proved function that the game calls. A page never holds a second typed copy. Where a kernel offers a decision and no constant, the page asks the decision: it finds the level at which a tier opens or the chance of a rarity by calling the function. Numbers of parts that this branch does not have yet are typed once, in one module, next to the name of the kernel that must replace them.

| Page | Native source | Kind |
|---|---|---|
| combat/damage | `damage::player`, `damage::strike`, `curves::chance`, `tactics::rule` | play |
| combat/hit-chance | `curves::chance`, `accuracy::prepare`, `damage::player`, `wilds::guarded`, `tactics::effect` | play, expeditions later |
| combat/critical-hits | `damage::compute_critical`, `damage::strike`, `bonuses::amount` | play |
| combat/actions | `rotations::action`, `tactics::rule`, `tactics::effect`, `actions::interact`, `talents::node` | play |
| combat/buffs-debuffs | `tactics::effect`, `BUFF_LIMIT`, `SICKNESS`, `IMMUNITY` | play |
| combat/defensive-mechanics | `wilds::guarded`, `actions::interact` | play |
| combat/mob-prefixes | `prefixes::roll`, `prefixes::apply`, `prefixes::schedule` | play |
| bosses/encounters | `encounters`, `places::boss`, `places::boss_roll`, `bossfight::pattern`, `bossloot::lesson`, `vex::action` | play in party mode |
| bosses/threat | `threat::transition`, `bossloot::score`, `bossloot::multiplier`, `bossloot::base` | play in party mode |
| bosses/expeditions | `expedition`, otherwise the stand-ins `raids`, `raidfight` | not playable yet |
| pvp/combat | `pvp`, `wilds::draw` | play in party mode |
| pvp/elo | `pvp` | play in party mode |
| progression/xp-leveling | `progression::threshold`, `gap`, `level_from_xp`, `compute_character`, `resources::read_at_level` | play |
| progression/efficiency | `windows::limit`, `windows::per_day`, `progression::compute_efficiency`, `compute_gain`, `shares::split` | play |
| progression/skill-points | `talents::node`, `talents::earned`, `rotations::limit`, `progression::level_from_xp` | play |
| resources/turns | `camp`, `regen`, `arrival::first_day` | play |
| resources/health | `resources::read_at_level`, `accounts::hurt` | play |
| resources/stamina, mana | `resources::read_at_level` | play |
| resources/flee | `escape::encounter`, `escape::defeat` | play |
| items/rarity | `bonuses::count`, `bonuses::pool`, `smith::category` | play |
| items/drops | `roster::mob`, `roster::loot`, `roster::item`, `encounters::trophies`, `fortune::rewarded` | play |
| items/forge | `forge::quote`, `rarity::discounted`, `tokens::product`, `vex::temper`, `wardrobe::piece` | play |
| items/durability | `upkeep::wear`, `upkeep::cost`, `upkeep::repair`, `upkeep::price`, `wardrobe::piece` | play |
| items/inventory | `inventory::capacity`, `pack::active` | play |
| crafting/crits | `craft::crit`, `smith::roll`, `smith::factor`, `artisan::recipe` | play |
| crafting/gathering | `harvest::gather_with_luck`, `harvest::gather_under`, `rolls::gem`, `roster::resource` | play |
| crafting/salvage | the stand-in `salvage` | not in the native game |
| exploration/encounter-sites | `sitegate::fresh`, `roles::layout`, `chests::lookup`, `chests::rewards`, `roster::mob`, `siteplay` | play |
| exploration/mob-roles | `roles::elite`, `roles::plan`, `arena::opponent`, `roster::mob`, `siteplay` | play |
| exploration/probability | `exploration::rates`, `exploration::preview`, `worldevents::effect`, `worldevents::lifetime`, the stand-in `journeys` | play |
| exploration/rooms | `roles::layout`, `roles::plan`, `chests::lookup` | play |
| exploration/mob-tiers | `land::unlocked`, `atlas::turns_to_explore`, `spawns::weight`, `spawns::displace` | play |
| exploration/zones | `atlas`, `exploration::rates`, `harvest::available`, `sitegate::fresh` | play |

A number in a formula is shown with all its digits, up to five decimals. The original's `formatNumber` stops after two and prints a rate of 0.015 as 0.02, so a reader cannot check the formula. Computed examples and chances are rounded where the table says so.

## Changes and their reasons

1. **Corrections.** Where the page of the original contradicts the pinned code, the native page says what the code and the native game do. Every such statement is listed in the report with its source line. No rule of the game changes for the sake of a page.
2. **Parts that are missing.** A page about a part that cannot be played yet says so in its first lines and describes the original's rule. This holds for expeditions, salvage and looking for a mob family or a resource while exploring. The rule of a missing part stands in one module of stand-ins with the name and signature of its later kernel. The comparison fails as soon as the tree holds both.
3. **Champion status.** The local game sells nothing. The pages name the Champion values only where the native rules use them and say that a local character cannot buy the status.
4. **Constant names.** A player does not need `ACCURACY_PER_STRENGTH`. The tables of constants at the end of most pages repeat the text above them. A native page keeps each number once, in the table where it is explained.
5. **Navigation.** The sidebar, its folding sections and the button of the phone layout need JavaScript. They become one list of links in a `details` element.
6. **Front page.** The original's [front page](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/page.tsx) invites strangers to register, compares public rankings and sells support. Its rankings and its text for visitors belong to the port of the seasons. This part adds the link to the wiki on the character list and on the pages for signing in and registering.
7. **Additions.** The health page says what the warning at low health does and where to turn it off. The exploration pages explain what looking for a resource does, which the original's wiki does not mention.
8. **Descriptions.** The texts about single items, creatures and places are no pages of the wiki. They stand beside the thing that they describe, see [below](#descriptions-of-items-creatures-and-places).

The [search for the Discord bot](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/wiki/wikiSearch.ts) stays out, because no page of the original uses it.

## Descriptions of items, creatures and places

The original has written descriptions for [300 items](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/flavorText.ts), [105 creatures](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/mobFlavorText.ts) and [11 places](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/zoneFlavorText.ts). Show them word for word, folded, where the player already looks at the thing:

| Text | Where | When |
|---|---|---|
| An item | On its card on the equipment page and on each stack of the inventory page | Always, unless the player turned off [Item Flavour Text](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/renderers/characterScreenRenderers.tsx#L51) |
| Appearance, behaviour and lore of a creature | Below the creature on the Hunt page | After [1, 10 and 25 victories](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1684-L1686). A hidden part shows "???" and the number of victories it needs. Without Bestiary Lore only the [appearance](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Bestiary.tsx#L608-L642) remains |
| Arrival and mood of a place | Below each known place on the world map | [Always](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/ZoneMap.tsx#L369-L386) |

A creature that nobody has beaten shows no text at all, and an unknown place is not in the list. Offer the creature's texts as one function, so that the page of the [Bestiary](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Bestiary.tsx) can show them as well.

**One file beside the pictures.** The texts would make the program about 183 KB larger. The build reads them from the pinned sources, as it does with the pictures, and refuses any change in them. The program reads this file once when it starts and does not start without it. It never serves the file, because it holds what a player has not unlocked yet.

**The mood of a place.** The original draws one of four moods each time the player selects a place. Here every change of the save moves on to the next one, because looking at a page neither draws nor writes.

**Texts without a reader.** The original also stores descriptions of 57 spots inside the places and of 19 families. None of its screens shows them, so leave them out. Two shields from Vex have no description, and their cards stay as they are.

The settings page gets its two switches together with the other new ones. The save format has held both settings since the [accounts](../accounts/CONTRACT.md).

## Evidence

- Unit tests check that every page exists, every link leads to a page and no text of a page can break its markup. They run the native fights and chests for the statements that no single constant holds.
- A comparison evaluates the constants, formulas and functions of the pinned TypeScript, and runs its fights and services, for all 34 pages. Every table is compared cell by cell and every line of text that holds a number is compared number by number, number words included. A number without an expectation fails, and so does a changed number at any place of a page. The expected values never come from native code.
- A driver opens all pages over loopback HTTP in solo and in party mode without a session, follows every link, asks for wrong addresses, looks for names, tokens and codes of the members, and shows that no file in the save folder changed.
- The pages fit a screen of 360 pixels without sideways scrolling of the page. A wide table scrolls inside its own frame.
- The file of descriptions holds exactly the texts that the pinned TypeScript has when Node runs it. Every item, creature and place of the native game is looked up in it. A driver opens the pages before the first and after 1, 10 and 25 victories, each time with a real fight for the last one, and with both settings off. It also shows that the file cannot be requested, that the game does not start without it, and that reading changes no save.
- The report gives the size of the pages. The size of the program and the time of its build follow with the release.
