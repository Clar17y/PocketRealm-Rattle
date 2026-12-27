# Earn achievements and wear a title

[Launch the game](../README.md#build-and-launch) · [Explore the world](../atlas/README.md) · [Quest tokens](../tokens/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Keep **Track achievements from the start** checked when you create a character. With an earlier character, open **Achievements** and select **Start tracking achievements**. Viewing the catalogue alone changes nothing. You do not need an open quest board.

Characters in a [private group](../friends/README.md) begin with tracking off. Start it before your first action to count everything you do.

## Earn your first achievement

1. At Forest Edge, spend 180 turns gathering Copper Ore. That completes six actions.
2. Gather Oak Logs for 90 turns. Open **Achievements → Gathering → View all tiers**. Prospector shows 9 / 10.
3. Return to **Location** and gather another Oak Log for 30 turns. A **Prospector** notice appears above the saved result.
4. Follow the notice to see the new total. The first card in Gathering may still be Harvester. Choose **View all tiers** to find the ten-gather achievement and its lore.

A category groups several achievements into a chain. The overview first shows an unclaimed reward, then an unfinished tier. The listed order follows the original game's tier and threshold rules. The lowest target does not always come first.

## Titles and rewards

Expand **Unlocked titles** and choose **Equip title**. You can change it or use **Clear title** without spending turns. With tracking active, the Token shop also sells Questmaster for 500 tokens and Token Hoarder for 1,000. Each is a one-time purchase. You decide whether to wear it.

Discovering three zones can unlock a 1,000-turn award. Select **Claim turns** once you have room. **Any amount above your bank cap is lost when you claim.** The page warns you if there is insufficient space.

Claim [attribute points](../rewards/README.md) and [legendary family gear](../gifts/README.md) from the same page. Some goals need something that this edition does not have, such as a linked account. A locked secret hides its name and description.

## Older saves

Known kills, levels, exploration progress and what you exchanged and bet at the [casino](../casino/README.md#goals-quests-and-rankings) can contribute at the next relevant action. The game has no earlier count of gathers, crafts, rare or epic crafts, Forge upgrades, knockouts or turns spent. Those start at zero when you activate tracking.

Some goals are checked only when something changes, even if your total already meets them. The Achievements page explains this too.

- **Explored zones.** Thorough, Surveyor and World Walker are checked when an expedition completes a zone. If every wild zone was already complete when you started tracking, they stay locked.
- **Character levels.** Rising Star, Veteran and Legend are checked when a direct hunt win, gathering or crafting raises your level. A level gained on an expedition, while travelling or inside a site is not checked until one of those raises your level again. If you were already level 100 when you started tracking, or reach 100 any other way, the ones still locked stay locked.
- **Crowns.** The 21 goals for [weekly crowns](../seasons/README.md#weekly-crowns) count the crowns that this game gave.
- **Arena wins and streaks.** Every win in the [Arena](../pvp/README.md) counts, but these goals unlock only when you win a fight that somebody else started.

An earlier executable cannot open the new `PR24` record. Stop the game and copy the entire save directory before switching versions.

## Reproduce the study

At the measured revision, check the recordings with Python 3.11 or later. Omit `--verify-sources` on a later revision.

```sh
python3 -B realm/badges/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/badges/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/badge_data.mjs
node realm/checks/badge_replay.mjs --reference-only
python3 -B realm/checks/badge_restart.py --reference-only --game game
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/badges/results/check.py --timings ordered/realm/badges
```

To repeat the [private-group check](results/group.py) on Linux, pass it the path of a game built from the merged release and its `assets` folder.
