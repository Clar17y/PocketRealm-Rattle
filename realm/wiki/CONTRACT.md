# Read the rules of the game you are playing

Port the [rule wiki](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/wiki) of the original to the private local game: the index and its 34 pages in the [order and grouping of the original navigation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/wiki/wikiNavigation.ts). A player can read every page in solo and in party mode, before and after signing in, on a phone and on a desktop screen, without JavaScript.

The wiki describes the native game. The original builds its tables from its own [constants](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts) but types its formulas and explanations by hand. Some of those no longer match its own code. A native page states what the native game does.

## What a reader can do

- Open `/wiki` and choose one of 34 pages at the addresses of the original, `/wiki/<section>/<page>`. Every other address below `/wiki` gives the normal 404 page. There is no other form of the same address: no trailing slash, no capitals, no query.
- Move between pages with a list of all sections, a breadcrumb and the related pages of the original. The list is a closed `details` element above the article on a narrow screen and in place on a wide one. The section of the current page is marked.
- Go back to the game from every page. The front page, the character list, the invitation page and the game itself lead to the wiki.

The pages are the same for everybody. They need no character, session or cookie, read no save and write nothing. In party mode they are the only pages besides the front page and the pictures that a visitor without a session can open. They name no character and hold no form, so they need no form token.

## Where every number comes from

A number that the native game also uses is computed for the page by the native constant or proved function that the game calls. A page never holds a second typed copy. Where a kernel offers a decision and no constant, the page asks the decision: it finds the level at which a tier opens or the chance of a rarity by calling the function. Numbers of parts that this branch does not have yet are typed once, in one module, next to the name of the kernel that must replace them.

| Page | Native source | Kind |
|---|---|---|
| combat/damage | `damage::player`, `damage::strike`, `wilds::resistance`, `rotations::action` | play |
| combat/hit-chance | `curves::chance`, `damage::player` | play, PvP and guild curves from the kernel |
| combat/critical-hits | `damage::strike`, `damage::compute_critical`, `smith` and `bonuses` | play |
| combat/actions | `rotations::action`, `tactics::rule`, `tactics::effect`, `talents::node` | play |
| combat/buffs-debuffs | `tactics::effect`, `BUFF_LIMIT`, `SICKNESS`, `IMMUNITY` | play |
| combat/defensive-mechanics | `wilds::guarded`, `actions::interact`, `rotations::action` | play |
| combat/mob-prefixes | `prefixes::roll`, `prefixes::apply`, `prefixes::schedule`, `prefixes::spell` | play |
| bosses/encounters | `encounters`, `bossfight`, `places` | play in party mode |
| bosses/threat | `threat`, `bossfight`, `bossloot`, `escape::score` | play in party mode |
| bosses/expeditions | `expedition` | not playable yet |
| pvp/combat, pvp/elo | `curves::chance`, `rotations::limit`, otherwise typed once | not playable yet |
| progression/xp-leveling | `progression::threshold`, `level_from_xp`, `compute_character` | play |
| progression/efficiency | `windows::limit`, `windows::per_day`, `progression::compute_efficiency`, `compute_gain` | play |
| progression/skill-points | `talents`, `arrival::budget`, `rotations::limit` | play |
| resources/turns | `camp`, `regen`, `arrival::first_day` | play |
| resources/health, stamina, mana | `resources`, `tactics`, `camp` | play |
| resources/flee | `escape::encounter`, `escape::defeat` | play |
| items/rarity | `bonuses`, `smith`, `rarity` | play |
| items/drops | `fortune::rarity`, `rarity::select`, `roster` | play |
| items/forge | `forge::quote`, `rarity` | play |
| items/durability | `kit`, `upkeep` | play |
| items/inventory | `inventory::capacity`, `pack` | play |
| crafting/crits | `craft::crit`, `smith` | play |
| crafting/gathering | `rolls::gem`, `roster`, `harvest`, `field` | play |
| crafting/salvage | none, typed once | not in the native game |
| exploration/encounter-sites | `dens`, `places`, `sitegate`, `vault` | play |
| exploration/mob-roles | `roles`, `frontier`, `kit` | play |
| exploration/probability | `exploration::rates`, `curves::cumulative` | play |
| exploration/rooms | `roles::layout`, `vault` | play |
| exploration/mob-tiers | `land`, `spawns` | play |
| exploration/zones | `atlas`, `land`, `field`, `sitegate` | play |

A number is shown with at most two decimals, like the original's `formatNumber`, unless two decimals would hide it. The original prints a rate of 0.015 as 0.02. Such a number gets the digits it needs, because a reader cannot check a formula with a rounded factor.

## Changes and their reasons

1. **Corrections.** Where the page of the original contradicts the pinned code, the native page says what the code and the native game do. Every such statement is listed in the report with its source line. No rule of the game changes for the sake of a page.
2. **Parts that are missing.** A page about a part that cannot be played yet says so in its first lines and describes the original's rule. This holds for expeditions, the arena and its rating, salvage, tracked mob families and manual combat in sites.
3. **Champion status.** The local game sells nothing. The pages name the Champion values only where the native rules use them and say that a local character cannot buy the status.
4. **Constant names.** A player does not need `ACCURACY_PER_STRENGTH`. The tables of constants at the end of most pages repeat the text above them. A native page keeps each number once, in the table where it is explained.
5. **Navigation.** The sidebar, its folding sections and the button of the phone layout need JavaScript. They become one list of links in a `details` element.
6. **Front page.** The original's [front page](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/page.tsx) invites strangers to register, compares public rankings and sells support. Only the short description of the game and the link to the wiki make sense for a private local game.

The [search for the Discord bot](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/wiki/wikiSearch.ts) stays out, because no page of the original uses it.

## Evidence

- Unit tests compare the numbers in the finished pages with the native functions, and check that every page exists, every link leads to a page and no text of a page can break its markup.
- A comparison evaluates the constants, formulas and tables of the pinned TypeScript for the same rows and finds them in the native pages. The expected values never come from native code. Every intended difference is named, with its reason, and an unnamed one fails.
- A driver opens all pages over loopback HTTP in solo and in party mode without a session, follows every link, asks for wrong addresses, looks for names, tokens and codes of the members, and shows that no file in the save folder changed.
- The pages fit a screen of 360 pixels without sideways scrolling of the page. A wide table scrolls inside its own frame.
- The size of the program and the time of a page before and after are measured and reported.
