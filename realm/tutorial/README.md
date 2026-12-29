# Take your first steps

[Rules](CONTRACT.md) · [Results](results/REPORT.md) · [Create a character](../arrival/README.md) · [World map](../atlas/README.md) · [Achievements](../badges/README.md)

A new character starts with a guide. It names one thing to do, marks the menu entry that leads there and moves on when you have done it. It takes you once around the game: arm yourself, explore, fight, gather, travel, craft.

Follow it on **Location**. Once you finish a step, choose **Continue** if offered. Shared pages link back to the guide.

| Step | Do this | It counts when |
| --- | --- | --- |
| Welcome | Choose **Start guide** | At once |
| Weapon | Take a free sword, bow or staff from Kessa | You choose **Continue** |
| Equip | Put that weapon on | You choose **Continue** |
| Talent | Learn a talent. One is enough | You choose **Continue** |
| Template | Save a combat template | You choose **Continue** |
| Attributes | Spend your remaining points on **Character** | You choose **Continue** |
| Explore | Offer 100 turns | The journey ends, even if you lose |
| Combat | Clear every room of one site | The last enemy falls |
| Gather | Work any deposit | You did it |
| Travel | Go to a town | Your journey ends in a town |
| Refine | Craft anything | It is made |
| Craft | Craft anything again | It is made |
| Done | Choose **Finish guide** | At once |

Gather four Oak Logs or four Copper Ore at Forest Edge. In Millbrook, make one Oak Plank or Copper Ingot. Make another in a separate order. One batch counts only once.

## Your first exploration

Choose **Spend 100 turns exploring**. You can choose the amount on later trips. At turn 50 you face one enemy. At Forest Edge it is a Field Mouse. In a zone without Field Mice it is the first creature on that zone’s list. You find no site, deposit or hidden cache. Beat it and you keep its loot and experience. If you flee or fall, 50 turns come back and the guide still goes on.

Every later exploration is an ordinary one with its own luck.

## If something goes wrong

The guide tells you what is in the way and links to the page that helps.

- **Still in a site fight?** Return to it and finish it, or abandon the site. Until then you cannot explore, gather, craft or travel.
- **Knocked out?** Recover at camp, then leave town.
- **Site gone?** Explore until you find another one.
- **No logs left?** Return to Forest Edge and gather more. Two make a plank.
- **Already in a town at the travel step?** Step outside and come back. The step counts a journey that ends in a town.

A lost room and a site that you give up do not count, so you can try again. [An automatic fight](../siteplay/README.md) follows the template that you saved. Fight by hand if you want to choose each target yourself.

## Finish or skip

The last step unlocks the achievement **The Graduate** and its title. It brings no turns, points or items. Achievements have to be tracked first, and you can finish only once. If your character does not track them yet, the last step offers to start that.

**Skip** ends the guide for good. You keep everything you have, but this character can never become The Graduate.

A character from an earlier version keeps its place in the guide. If it has already played on, the guide stays out of the way: no line on other pages and no marked menu entry. Exploring stays ordinary until you continue the guide yourself after spending your attribute points. The first adventurer without a name has no guide.

## Explanations that appear once

After the guide, some pages explain themselves the first time you open them, such as the Forge, the stash, talents, templates, sites, quests and the casino. Choose **Got it** to put an explanation away. Your browser remembers that for all characters of every PocketRealm game at this address. Another browser shows them again.

Two of them depend on what happens. **Loot Overflow** stands in Storage while loot waits for your choice. **XP Rate** names the skill with the lowest rate. Each skill’s XP rate can fall to zero and resets to 100% at the end of its 12-hour period.

## Numbers to plan with

- **Skills** shows your total level, the experience still missing for the next level of each skill and its XP rate.
- **A combat template** estimates the cost of one pass in one fight. It uses the listed costs of all saved steps, including locked actions. Locked actions use Defend in hunts, ambushes, training and the Arena. They still work in site rooms, boss fights and expeditions. You may run out of stamina or mana sooner than the estimate suggests.
- **Achievements** and **Quest board** show in brackets how many rewards wait for you.
- **What's New** on Location lists what changed. The newest entry appears once.

## Install it as an app

Open the game in a browser that can install websites, such as Chrome or Edge, and choose its install command. The game then opens in its own window with its own icon. It still needs the running server, and it has no page for the time without one.

## Saves

The guide changes your save only when you continue, skip or play. Older saves open unchanged. After you continue from the attribute points, an older version of the game can't open that character any more. Stop the game and back up the whole save directory before you upgrade.

## Reproduce the study

Follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/tutorial-plans.mjs --game game
node realm/checks/guide-pages.mjs --game game
bash scripts/verify-realm.sh
```

The first command plays 13 guided explorations with the original's own code. The second prints the original's texts, rates and template costs. `tutorial_restart.py` then plays the whole guide over HTTP, restarts the game after every step and compares each save and page.
