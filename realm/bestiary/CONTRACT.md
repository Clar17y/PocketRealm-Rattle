# A bestiary of every zone

A player can open the Bestiary from the Hunt page and see all 107 creatures of the nine wild zones: which ones they have beaten, how often, and what these victories have revealed. Two more tabs show the world bosses and the ten variants. Follow the original [route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts) and [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Bestiary.tsx). Looking costs nothing and changes nothing.

## What counts

Use the victories that the campaigns already hold for each creature and variant. The original [adds one](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/routeHelpers.ts#L98-L115) for each victory in a hunt or an ambush, and none in the rooms of a site. A [hunt](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/startRouteService.ts#L295-L309) also notes the creature and its variant when it is lost. A lost ambush notes nothing.

The local campaigns mark a variant after a lost ambush too. Only their achievements keep the exact marks. Read those where a character tracks achievements, so that "Mastered" on this screen agrees with the achievement for it. A character that began tracking later may lack a lost hunt from before. The other campaigns cannot tell the two cases apart and count the lost ambush as a meeting.

The victories over a creature and those over its variants are [separate numbers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma#L586-L611). A Bestiary Tome can raise them so that they no longer add up.

Offer this knowledge in one function. Pages and rules that ask which creatures and variants a character knows, and how often it has beaten them, read it there: this screen, the achievements, the rankings and the quests.

## The list

Read all creatures [by zone and name](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L32-L44). The original's zones have [random identifiers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/ids.ts#L1-L20), so its order of zones differs with each installation. Use the order of the world map. Then put the [beaten creatures first](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Bestiary.tsx#L429-L435) and keep the order otherwise. The heading counts the beaten creatures and all of them.

The original also counts the 32 creatures of the guild expeditions, which its seed [files under Forest Edge](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/mobs.ts#L193-L231). Their weight of zero keeps them out of the [draws](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/pickWeighted.ts#L5-L18), and no screen offers a fight with them. Count them all the same. The heading therefore ends at 139, and nobody completes it.

A beaten creature shows its picture, name and victories and opens its page. An unbeaten one shows only "???", or "Locked" with the name of its tier while that tier is [closed](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L89-L98). A tier opens at 0, 25, 50 and 75 percent of the [explored turns](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneExplorationService.ts#L3-L6) of its zone. The four tiers are called [Outskirts, Interior, Depths and Apex](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L845-L856).

An unbeaten creature has no page. Its address answers like one that does not exist. The original hides its name and values only in the browser as soon as the tier is open. Here the server does not send them.

## The page of a creature

| Victories | What the page shows |
|---|---|
| 1 | Picture, name, level, tier, number of victories, health, zone, variants met, moves of a boss, appearance |
| 3 | Everything it can drop |
| 5 | Accuracy |
| 10 | Defence, behaviour |
| 25 | Lore |

The limits come from the [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Bestiary.tsx#L437-L442) and the [constants](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1680-L1687). A hidden value shows "???" and the number of victories it needs. Below ten victories the values are marked as partial.

- **Level.** The original shows [five times the difficulty of the zone](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L107), at least one. None of the 107 creatures has that level in a fight. Keep the number and call it the level of the zone, because the Hunt page shows the creature's own level.
- **Drops.** Show each row in the order of the seed with its picture, name and [chance in percent](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L122-L128), rounded to two decimals. The frame shows the tier of the item, from common for one to legendary for five. Add the quantity, which the original sends and its screen leaves out.
- **Variants.** Show the ten variants in a fixed order, a met one by name and any other as "???", with their number. All ten make the creature "Mastered".
- **Moves of a boss.** Alpha Wolf and Ancient Spirit also live as ordinary creatures. Their pages show [each move](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L130-L146) up to the highest round that the player has survived against the boss. The number of that round can exceed the number of moves. An earlier increment had put this list on the page of the world bosses, because the page of the creature did not exist.

## The variants

Add the victories over a variant among all creatures. [One victory](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Bestiary.tsx#L107-L180) shows its name, number and description, three show its factors and ten its spell. Before that, say how many are missing. Show the factors for health, accuracy, defence, evasion and damage where they [differ from one](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/mobPrefixes.ts#L5-L126), and those for experience and loot always.

The loot factor has no effect in the original. It only decides the [rarity of equipment](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/lootService.ts#L115-L129), and no creature drops any. Keep it and say so on the page.

## Local adaptations

Each creature has a page of its own instead of a window above the list. The world bosses keep their address and rules from the [exchange with Vex](../vex/CONTRACT.md) and become one of the tabs.

Pages always show the present numbers. The original lets the browser [keep an answer for five minutes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L83).

One sentence below the list stands for the 32 expedition creatures. The original shows 32 more tiles with "???" among those of Forest Edge.

The Hunt page still lists the creatures of the present zone with level and base health before the first victory. There the player chooses an opponent, which no screen of the original offers.

Read the descriptions from the [shared texts](../wiki/CONTRACT.md). With Bestiary Lore on, show Appearance, Behaviour and Lore separately, with the victory requirement for each locked section. With it off, show only the appearance. The original [falls back](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/bestiary.ts#L118) to the zone when no description exists.

In a season use that character's own knowledge. When it comes home, include the [returned victories and marks](../seasons/CONTRACT.md) alongside the permanent character's. A victory also establishes a meeting. Keep the counts wide enough to add both sources. This page adds no record or action. Test interruptions between hunts, since no page read writes a file.

## Outside this increment

The tab for expeditions. The original [stores](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionRoundService.ts#L75-L90) those victories under a random database identifier and [looks for them](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionBestiaryService.ts#L83-L84) under a short name, so every creature there stays unknown for ever. Also outside are the Bestiary Tome, training against known creatures and the choice of a creature family for a journey. They read the shared function.

## Evidence

Run the pinned route on the pinned creatures, items and drops with supplied victories, marks and exploration, and the pinned screen on its answer. Compare every creature on both sides of every limit, every tier around its opening, every variant and its texts, the order of the list and the number in its heading. Compare the served pages with the same screen.

Win real hunts over HTTP and see the entry grow. Check all zones, a group and a single campaign, restarts, phones, and that reading leaves every file as it was. Check that no page names an unbeaten creature or a hidden value. Prove the limits, sums and counts, and refuse one deliberate fault per rule. Say which behaviour only tests establish.
