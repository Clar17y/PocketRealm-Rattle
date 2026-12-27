# Collect daily and weekly quest rewards

[Launch the game](../README.md#build-and-launch) · [Travel](../atlas/README.md) · [Craft](../artisan/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

1. Choose your character and visit **Quest board**. Select **Open quest board** to receive three dailies and a weekly. Earlier adventures earn no progress on the new assignments.
2. Read the objective and the number of tokens it offers. For **Wanderer**, complete two trips between locations. Both the free return to the previous location and the next outward trip count. Check the board after each trip.
3. Select **Claim reward** before the timer expires. When you collect all three daily rewards, select **Claim bonus** to receive five more tokens plus half your current character level, rounded down. A level 11 character gets ten extra tokens.
4. Check **Quest tokens** after reopening the character. Collected tokens carry over. The [Token shop](../tokens/README.md) offers talent and Forge scrolls. The board and the shop both show the amount still available.

## Choosing a replacement

An unfinished quest has **Replace for free**. Review which progress you will lose, then select **Replace quest**. The replacement can change the task and reward. It keeps the old reset time. You have **one replacement per day across the entire board**. Using it on the weekly takes today's free replacement too.

Daily assignments expire at **00:00 UTC**. The weekly expires at **00:00 UTC on Monday**. Completed but unclaimed rewards expire with their assignments. A page left open across the boundary cannot claim a new quest by submitting an old form.

## What counts

The page after an action names each quest that it moved, with the new count or as complete. A victory can advance more than one assignment. A prefix objective needs the named variant. Merely spotting an enemy does not count as killing it. A room gives kill credit only for enemies defeated on the attempt that clears it. Earlier kills from an unfinished attempt do not carry over. Exploration credits the turns actually spent, gathering counts completed actions, and crafting counts actual output. Training, repairs and Forge upgrades do not count as crafts. High Roller and Gambler ask for bets at the [casino](../casino/README.md#goals-quests-and-rankings). The two arena objectives can appear after your first scouting, attack or defense in the [Arena](../pvp/README.md).

## Saves and reproduction

Stop the game before backing up the entire save directory. Opening the board adds a `PR22` record to that character. The previous release cannot read the new record. Loading an older campaign or viewing a board preview leaves the file alone.

At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/3f8203f7200f26589bec9fa050de2130e1ac9115), check the recordings with Python 3.11 or later. Omit `--verify-sources` on a later revision.

```sh
python3 -B realm/quests/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/quests/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source). The [times in the report](results/REPORT.md#opening-and-claiming-a-board) belong to the measured revision. Later games have more kinds of daily quests, so the timing script leaves the quest board out.

```sh
node realm/checks/quest_replay.mjs --reference-only
node realm/checks/quest_calendar.mjs --reference-only
python3 -B realm/checks/quest_restart.py --reference-only --game game
bash scripts/verify-realm.sh
```
