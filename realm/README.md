# Play PocketRealm in Rattle

For the original website see the [online server report](../online/server/REPORT.md), the [database row contract](online/rows/CONTRACT.md)
and the [character action contract](online/parts/hero/CONTRACT.md).

**One Rattle executable now serves a playable part of PocketRealm.** [Create a character at Forest Edge](arrival/README.md) or keep playing your existing campaign. Choose a weapon, gather supplies, fight for loot and [visit Millbrook](field/README.md) to process or sell what you found. Close the program, start it again with the same save directory and continue.

[Migration progress by screen](PROGRESS.md) · [Hunt with a template](tactics/README.md) · [Combat templates](rotations/README.md) · [Talents](talents/README.md) · [New characters](arrival/README.md) · [First steps](tutorial/README.md) · [First-day results](arrival/results/REPORT.md) · [Combat styles](styles/README.md) · [Character](attributes/README.md) · [World map](atlas/README.md) · [Storage and claims](pack/README.md) · [Equipment](outfit/README.md) · [Salvage and combat history](salvage/README.md) · [Site battles](vault/README.md) · [Explore Forest Edge](trail/README.md) · [Hunting](wilds/README.md) · [Bestiary](bestiary/README.md) · [Workshop and potions](artisan/README.md) · [Forest Edge results](field/results/REPORT.md) · [First campaign results](results/REPORT.md) · [Game contract](CONTRACT.md) · [Server](app/src/main.rt) · [Saved state](app/src/state.rt) · [Original application map](../appmap/README.md)

[Chat and townspeople](chat/README.md) covers the four channels of a private group, event notices, dialogue and the new controls in Settings. The [wiki inside the game](wiki/README.md) explains the rules with the numbers that the game uses.

## Build and launch

Use x86-64 Linux and the two pinned checkouts and compiled Rattle toolchain from the [source setup](../README.md#reproduce-from-source). Run from the repository root. Python 3.11 or later stages the original artwork from your game checkout. The game itself needs no TypeScript, Node, npm, Python or database server.

```sh
bash scripts/build-realm.sh
```

The last line gives a new directory under `ordered/realm`. In that directory run the following command and open the printed loopback URL in a browser on the same machine.

```sh
./play
```

The launcher makes a private local save directory under `$XDG_DATA_HOME/pocketrealm-rattle`, defaulting to `$HOME/.local/share/pocketrealm-rattle`. You can also use `./play /path/to/private-save 0`. Zero selects a free port. Choose **Characters** to make another adventurer in the same directory. The application binds only to 127.0.0.1. Stop it with Ctrl+C.

Use a trusted directory on a local Linux filesystem. The program holds an exclusive directory lock and writes `realm.save` for the original game and `character-Name.save` for each new character. Back up the whole directory with the application stopped before moving a campaign. A second owner, invalid save or clock outside the supported range causes a refusal. If the program stops and a second line names the clock of this computer, a save is newer than that clock, or the clock is outside the years 2000 to 2099. Check the clock first. Set it right, or wait until it has passed the newest change, and start again. A start that was refused because of the clock changes nothing. If the same reason comes again with the right clock, the first line names the real problem. This command starts solo mode. Anyone with access to the solo endpoint can play any of its characters. Keep the server local and use no real account data.

### Play with friends

For [separate player sessions and shared friendships](friends/README.md), start **a different private game** from the same build. Use a fresh directory such as `./play --party "$HOME/.local/share/pocketrealm-friends" 0 Alder Briar`. Keep the operator terminal private. It shows the code for [the host's desk](operations/README.md), where you help a member, start an event, answer reports or pause the game. Each person turns an individual invitation into [an account with a password](accounts/README.md) and uses a separate browser profile. The [isolation and restart checks](friends/results/REPORT.md) describe the limits of local accounts. Accepted friends can [write to each other](mail/README.md) for 25 gold a letter. The [recovery checks](mail/results/REPORT.md) reopen saves prepared to look as if the game stopped between the payment and the delivery. Everyone in the group can [compare ranks](standings/README.md) and [fight the same world boss](encounters/README.md). Its rounds start on time even if nobody is online, as long as the game is running. From level 10, members can [attack each other in the Arena](pvp/README.md), also those who are away. In the original [a won attack ends in an error](pvp/results/REPORT.md). From level 20 you can [found a guild](guilds/README.md) that shares a treasury and bonuses, and [send its members on an expedition](raids/README.md). Every Monday the best of the week win crowns, and the host can [open a season](seasons/README.md) in which everybody starts anew.

When an upgrade finishes an interrupted seasonal decision, it checks every affected character against the same result. If the files fit neither version, the game stops with `SAVE_CONFLICT`.

Take the trophies of a boss to [Vex](vex/README.md). He makes a shield from them, tempers a piece of equipment or sets a stone in it, and [a reroll at the Forge wipes that stone for good](vex/results/REPORT.md). In a town the whole group can bet at [one roulette table](casino/README.md), where [no page gives the number away](casino/results/REPORT.md) before the wheel stops.

## First visit

**Characters → Create character** starts you at Forest Edge with the Wayfinder Buckler, five unspent points and a one-mouse encounter. Follow [the guide through your first steps](tutorial/README.md) or skip it to play freely.

**Existing adventurer** keeps the original campaign. On a new installation this is a synthetic adventurer in Millbrook who needs recovery. The original free-account grant of 86,400 displays as 64,800. Recovery costs 125 turns and restores 31 HP. Resting applies the same turn offer to all three pools and charges the largest actual cost. Refresh to see passive regeneration.

At the **Training grounds** in a town you can [fight a creature you’ve beaten in a hunt or ambush](rematches/README.md) for free, with your own equipment and template. The practice fighter further down the page meets a Forest Rat, a Forest Wolf or a Forest Spider. Choose an odd-round action and an even-round action. Expand individual rounds on the battle log page to see each side’s damage, healing and remaining resources. A simulation changes the last battle and cooldown. It leaves the adventurer’s own pools and turns untouched. The same opponent and recorded tape replay identically across a restart.

[Choose a free starter weapon](styles/README.md) on the Equipment page and equip it to train Melee, Ranged or Magic. [See why the same unarmed adventurer can earn different skill XP](styles/results/REPORT.md).

At Forest Edge, [Hunt](wilds/README.md) spends 50 turns and uses your own resources. Fight one of eleven creatures, earn combat XP and loot, or risk losing gold and returning home injured. The [encounter results](wilds/results/REPORT.md) cover victories, defeats, draws and restarts.

Use [Exploration Focus and auto-travel](journeys/README.md) to track a family, prospect for a resource, preview a turn offer or reach a distant site. Browse sites and gathering places across all known zones.

[Exploration](trail/README.md) adds independently decaying gathering spots, encounter sites and hidden caches. Survive ambushes, advance through four tiers and [see what you keep if a journey ends early](trail/results/REPORT.md).

Choose **Map** to see what you have discovered. [Visit the other nine locations](atlas/README.md) when you find their paths. Each wilderness has its own progress, enemies, sites and deposits. Check the [travel results](atlas/results/REPORT.md) for examples of a free return, an interrupted trip and a change of home town.

Open **Sites** in any wilderness to fight one room at a time. Each living opponent costs 50 turns. Start at [Forest Edge](rooms/README.md) or [take on a four-room site](vault/README.md) further afield. The [battle comparison](vault/results/REPORT.md) covers partial defeats, retries, chest rewards and a win at zero HP.

Open **Skills → Talents** to [spend your first five talent points](talents/README.md) and see the requirements for later choices. [The service comparison](talents/results/REPORT.md) covers all 68 talents and the 50,000-turn reset.

Open **Hunt → Preview templates** to [build and rearrange a rotation](rotations/README.md). Check [how conditions, locked choices and exhaustion interact](rotations/results/REPORT.md). The preview is free. [Fight a direct hunt](tactics/README.md) to use that rotation and see [which skills earn XP](tactics/results/REPORT.md). Your rotation also runs in [exploration and travel ambushes](ambushes/README.md). See [why a fractional point can change the next fight](ambushes/results/REPORT.md). [Fight site rooms](siteplay/README.md) with it at once or one round at a time.

Choose **Skills → Character** to [spend earned points](attributes/README.md). See how the [same fight changes with Strength and Evasion](attributes/results/REPORT.md) and why your older logs stay the same.

Choose **Inventory → Equipment** to [manage your gear and browse the catalog](outfit/README.md). The [equipment comparison](outfit/results/REPORT.md) follows a chest drop into combat and checks what survives breakage, a sale and a restart.

Open **Inventory → Storage** to [put items away or claim rewards](pack/README.md). Full and over-capacity backpacks have different rules. [See why a chest can list gear that you do not own](pack/results/REPORT.md).

Choose **Workshop → All 196 recipes** to [refine, brew, tan or weave](artisan/README.md). The two towns can make 59 stackable outputs. Check their [ingredient and skill rules](artisan/results/REPORT.md) or start with [seven basic recipes](workshop/README.md). The other 137 recipes let you [craft gear](smith/README.md). Start with a Copper Helm and see [why the first bonus roll is discarded](smith/results/REPORT.md). Four of them need trophies of a [world boss](encounters/README.md), which only a private group fights.

In either town open **Workshop → Forge** to [upgrade an item or replace its bonuses](forge/README.md). A completed attempt consumes another piece even at zero turns. See [the difference between a refusal and a failed roll](forge/results/REPORT.md).

Enable [achievement tracking](badges/README.md) from character creation or start it later. Six copper and four oak gathers unlock Prospector. The [order of the gathering tiers](badges/results/REPORT.md) follows the original game. You can also choose an earned title and collect the discovery reward. Some achievements pay [attribute points](rewards/README.md) to spend on your character. One of those points once [broke the character screen](rewards/results/REPORT.md). Defeat 5,000 enemies of one family to earn [its legendary item](gifts/README.md). You can [claim it with a full backpack](gifts/results/REPORT.md).

[Open the quest board](quests/README.md) before you begin an adventure. It offers three daily objectives and one weekly. Claim completed rewards before their [UTC deadlines](quests/results/REPORT.md). [Spend quest tokens](shop/README.md) on scrolls, attribute and talent resets, instant travel, a Bestiary Tome or a recipe lesson. Check [when Forge charges are used](tokens/results/REPORT.md).

[World events](worldevents/README.md) change enemies, encounters or gathering in one zone or everywhere for a few hours, also while the game is closed. A private group shares them. Look at them before you spend turns. [Drop events do nothing](worldevents/results/REPORT.md), as in the original.

The **Casino** in either town also has a table for a character who plays alone. It takes turns for gold and never gives them back. Under **Settings → Game** you choose [when the game asks first](accounts/README.md#settings), for example before it discards an item, and how much health a quick rest restores.

The [renderer](app/src/page.rt), [HTTP reader](http/src/lib.rt), [turn and pool code](rest/src/lib.rt), [training simulator](training/src/lib.rt), [revision rule](gate/src/lib.rt) and [storage](save/src/lib.rt) all compile with Rattle. The game serves HTML and CSS with images from the original MIT-licensed PocketRealm checkout. The bundle contains those license terms and the Rattle notices. Five local read endpoints return turn, HP, character, resource and training cooldown data. Writes use local revision-bearing forms. The pinned production routes, accounts, services and database remain unchanged.

## Reproduce the evidence

For saved evidence only, run the [offline reader](results/check.py). Run the optional source comparison at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/d9bdaaac9674d500a106a77526d5f3fca57f0a74) to check all 84 inputs listed in [the build record](results/build.json). Five focused tests challenge the reader.

```sh
python3 -B realm/results/check.py
python3 -B realm/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/results
```

For a full comparison, the test harness also needs Node 24.24.0 to run the unchanged TypeScript reference. The [verification script](../scripts/verify-realm.sh) builds the game, runs the native tests, challenges the proof, starts isolated processes on ephemeral local ports and compares their responses and save files with pinned outcomes. The [timing script](../scripts/benchmark-realm.sh) records two new runs. Set `REALM_CPUS` if the recorded Linux CPUs 14 and 15 are unavailable.

```sh
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```

The [field checks](field/README.md#reproduce) include exact upgrades from the previous save format, a separate four-action benchmark and the earlier service outcomes on the new server.

The test harness supplies a fixed timestamp through an optional command-line argument. It never changes the machine clock. The [contract and mathematical rule](gate/specs/Lib.antt) were committed at [5ebc946](https://github.com/Clar17y/PocketRealm-Rattle/commit/5ebc946c8611097ce174c6ad13cb22e8e0f33261) before the application integration at [43cd3ed](https://github.com/Clar17y/PocketRealm-Rattle/commit/43cd3edcd459696645f51c9cc96adbcb8a3183f4).
