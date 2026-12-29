# How much of PocketRealm runs in Rattle?

**You can start a character, play and resume a local campaign.** One native Rattle process serves the pages, applies the rules and writes the saves. The long-term goal includes the whole game, player accounts, shared world, multiplayer and operations. The original online game still uses TypeScript.

[Salvage, repairs, inventory and combat history](salvage/README.md) · [Play from source](README.md#build-and-launch) · [Original game inventory](../appmap/README.md) · [All 278 original HTTP handlers](../appmap/HANDLERS.md) · [Server entry point](app/src/main.rt)

## What you can play

[Chat](chat/README.md) runs alongside the game screens. A private group shares World and Casino across seasons. Zone and Guild follow the active character. Townspeople also speak in solo play. [Results](chat/results/REPORT.md).

Try [creating a character](arrival/README.md), taking a starter weapon and learning a talent. Hunt a Field Mouse, check the battle log and reopen the same character after restarting the server. Each character has a separate save. In solo mode anyone who can reach the server can open those saves. The [private group mode](friends/README.md) uses separate accounts and campaigns.

There are features in **all 27 areas** of the [original screen switch](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/GameScreenRenderer.tsx). One original screen can cover several local pages. A row here means a player can do the listed actions. It makes no claim of complete parity. The links lead to the evidence from the release that introduced or extended each action.

| Original area | What the local player can do | Evidence |
|---|---|---|
| `home` | Choose a named character, follow a guide from the first weapon to the first crafted item, read what is new, inspect resources and continue a saved game. Join a season of a local group with a second character and switch between both. | [Creation and recovery](arrival/results/REPORT.md) · [First steps](tutorial/results/REPORT.md) · [Seasons](seasons/results/REPORT.md) |
| `explore` | Unlock paths, uncover deposits and caches, survive ambushes and enter sites. | [Exploration](trail/results/REPORT.md) · [Ambushes](ambushes/results/REPORT.md) · [Rooms](vault/results/REPORT.md) |
| `inventory` | Move goods to storage, claim rewards, sell supplies and use health potions. | [Storage](pack/results/REPORT.md) |
| `equipment` | Browse 162 gear templates, equip available items, repair them and see their effects. | [Gear](outfit/results/REPORT.md) · [Crafted pieces](smith/results/REPORT.md) · [Starter weapons](styles/results/REPORT.md) · [Family rewards](gifts/results/REPORT.md) · [Shields and boss stones](vex/results/REPORT.md) |
| `skills` | Train combat, gathering and production skills, see XP, the next level and the current XP rate, and spend character points from levels and achievements. | [Rates](tutorial/results/REPORT.md) · [Combat skills](styles/results/REPORT.md) · [Attributes](attributes/results/REPORT.md) · [Earned points](rewards/results/REPORT.md) |
| `zones` | Discover two towns and nine wilderness regions. Follow a route across several zones, track a family or prospect for resources. | [Map and travel](atlas/results/REPORT.md) · [Journeys](journeys/results/REPORT.md) |
| `bestiary` | Open entries with victories in all nine wild zones. See drops, stats, descriptions, variants and world boss moves. | [Bestiary](bestiary/README.md) · [Checks](bestiary/results/REPORT.md) · [Boss pages](vex/results/REPORT.md) |
| `crafting` | Make supplies or individual gear in nine trades. All 196 recipes have production rules. Four of them need trophies of a world boss, which only a private group fights. | [137 gear recipes](smith/results/REPORT.md) · [59 stackable outputs](artisan/results/REPORT.md) · [First workshop](workshop/results/REPORT.md) |
| `achievements` | Track progress, uncover lore, claim attribute points, legendary family gear and the discovery turn award, and equip or clear a title. | [Awards and titles](badges/results/REPORT.md) · [Attribute points](rewards/results/REPORT.md) · [Family gear](gifts/results/REPORT.md) |
| `friends` | Join a local group, search for a player, accept or cancel requests and manage friends and blocks. See what a friend wears. | [Private accounts](friends/results/REPORT.md) · [Profile](pvp/results/REPORT.md) |
| `mail` | Send paid letters to accepted friends in a local group, read and answer them and delete your own copies. | [Letters and recovery](mail/results/REPORT.md) |
| `leaderboard` | Compare levels, experience, skills, kills, boss damage, Arena records and casino results with the players of a local group or only with friends. See the gains of the week, win crowns and look up past winners. | [Ranks and visibility](standings/results/REPORT.md) · [Boss damage](vex/results/REPORT.md) · [Casino](casino/results/REPORT.md) · [Arena](pvp/results/REPORT.md) · [Crowns](seasons/results/REPORT.md) |
| `arena` | Scout and attack another member of a local group, also while that player is away. Both ratings change. Read alerts, watch the replay, take revenge, or fight a friend for practice. | [Fights between players](pvp/results/REPORT.md) |
| `guild` | Found or join a guild in a local group. Members pay a tax into its treasury, work on contracts and projects, and go on expeditions of five rooms in timed rounds. The leader and the officers buy upgrades. The shop for the tokens they earn there has no goods yet, as in the original. | [Guilds](guilds/results/REPORT.md) · [Expeditions](raids/results/REPORT.md) |
| `worldEvents` | See which events change enemies, encounters or gathering and how long they last, and find one while exploring. Fight one of two world bosses with a local group in timed rounds, collect the rewards and look back at your fights. | [Events](worldevents/results/REPORT.md) · [World bosses](encounters/results/REPORT.md) |
| `vex` | Trade the trophies of a world boss and gold for a shield, more durability or a stone with four bonuses. | [Trades and their effects](vex/results/REPORT.md) |
| `casino` | Trade turns for gold in a town and bet on one roulette wheel, alone or with a local group. See your last bets and the last numbers. | [Bets and payments](casino/results/REPORT.md) |
| `quests` | Open three daily quests and one weekly, replace an objective, collect tokens and buy scrolls, resets, travel, bestiary entries, recipes or two titles. | [Assignments and resets](quests/results/REPORT.md) · [Forge scrolls](tokens/results/REPORT.md) · [Token shop](shop/results/REPORT.md) |
| `forge` | Review a sacrifice, upgrade rarity or replace bonuses and use the surviving piece. | [Upgrades and rerolls](forge/results/REPORT.md) |
| `gathering` | Browse deposits across zones, estimate yield, earn skill XP and bring resources back to town. | [Gathering](field/results/REPORT.md) · [Travel](atlas/results/REPORT.md) |
| `combat` | Use a saved rotation in hunts, ambushes and site rooms, share XP and replay rounds. Fight a room at once or one round at a time and pick your target. | [Hunt outcomes](tactics/results/REPORT.md) · [Journeys](ambushes/results/REPORT.md) · [Sites](vault/results/REPORT.md) · [Rooms by hand](siteplay/results/REPORT.md) |
| `rest` | Spend turns to restore HP, stamina and mana or recover after a defeat. | [Rest and recovery](results/REPORT.md) |
| `templates` | Save, edit, switch and preview conditional actions, and see how long a rotation lasts. Use the active template on hunts, exploration, travel, site rooms and in the Arena. | [Template editor](rotations/results/REPORT.md) · [Ambush behavior](ambushes/results/REPORT.md) |
| `talentTree` | Buy from 68 talents across four trees and reset the allocation for 50,000 turns. | [Talents](talents/results/REPORT.md) |
| `settings` | Sign in to a private game with a name and password, end other sessions, recover access through the host and choose when the game asks for confirmation. The page also controls dialogue, descriptions and the seven kinds of private notices. | [Accounts and settings](accounts/results/REPORT.md) |
| `training` | Fight a creature you’ve beaten in a hunt or ambush, in every variant you have met, with your own equipment, talents and template and without costs. Or practise with a borrowed fighter against three enemies. | [Known creatures](rematches/results/REPORT.md) · [Practice](results/REPORT.md) |
| `admin` | Run a local group from the host's desk: help a member, start or end events, call a boss, answer reports, pause the game, ban a member and read the figures. Plan, start and end seasons from the command line while the game is stopped. | [Host desk](operations/results/REPORT.md) · [Seasons](seasons/results/REPORT.md) |

## Played by automated players

A test only checks what its author thought of. So AI agents also played private copies of the local game, like people at a browser. They read the pages as text, followed links and pressed buttons, and wrote down everything that was wrong or unclear.

| Round | Players | Commands | What they did |
|---|---:|---:|---|
| 1 | 9 | 7,550 | Played alone, in groups and as hosts, and used 26 of the 27 areas |
| 2 | 6 | 6,338 | Played 35 games. One of them updated 14 older games in the middle of fights, sign-ups and bets, seven of them after a forced stop |
| 3 | 2 | 3,295 | Hosted eight groups through seasons, from the plan to crowns, prizes and the merge |
| 4 | 2 | 2,281 | Began as a newcomer, alone and in a party of three, and led six groups through seven seasons with an update in the middle |

In these 19,464 commands nobody saw a crash, and nothing was lost or paid twice. Most of their remarks were about pages that left them guessing. The pages answer these questions now. The players' logs are not published, and gifts from the host shortened many games. So this says little about the pace of ordinary play.

A script then signed in through the forms and opened 1,200 pages of 14 of these games in a real browser, each at the width of a desktop (1,280 points) and of a telephone (360 points). Nothing hangs over the edge, and every link, button and field can be brought to the screen and pressed.

## What is still missing on these screens

| Original area | Outstanding work |
|---|---|
| `admin` | Forms at the desk for guild treasuries, for the waiting times of expeditions, for pinning a chat message and for seasons. The desk changes permanent characters, not those of a season. |

## Work beyond the screen list

The local game listens on loopback and holds a lock on a private save directory. A private group has one permanent character per invited account and a separate character in each season they join. The host controls enrollment. Keep it local.

For online play, the [online server](../online/server/REPORT.md) takes the place of the original's backend. It keeps accounts, characters and the shared world in the original's PostgreSQL tables and serves the original website. The [application map](../appmap/README.md#real-time-worker-and-job-boundaries) also tracks external services and pages outside the game switch.

The [engine studies](../migration/README.md) test individual rules. The [application inventory](../appmap/appmap.json) counts original registrations. Neither number tracks how many complete player journeys work in Rattle. The local game shows nothing about many connected players. The online server has [measurements](../online/reference/measurements/README.md) of its own. For each release, the linked reports distinguish the properties covered by formal proofs from those checked by playing, comparing recorded inputs and restarting the server.
