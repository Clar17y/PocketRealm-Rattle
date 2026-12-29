# Compare players in your private game

[Join a party](../friends/README.md) · [Ranks and visibility](CONTRACT.md) · [Results](results/REPORT.md)

Open **Rankings** after signing in. Select **Category** to choose a score. Switch between **Party** and **Friends**. **Top 25** shows the highest scores. **View my rank** centers the list near your position where possible. If you are outside the first 25, your own score and rank are still shown above the list.

- **Character Level** compares levels. **Total XP** compares character experience. Characters at the same level can be in a different order on these two boards.
- **Total Skill Level** adds all fifteen skill levels. Fourteen skills also have their own boards. Jewelcrafting contributes to the total.
- **Total Kills** uses recorded bestiary results across areas. A character without an entry is unranked. Even a lost direct encounter can create an entry with zero kills. Training opponents do not count.
- **Boss Damage** adds up all damage you dealt to world bosses, also in lost fights. You are ranked as soon as you pay for a place in a fight.
- **Casino Profit** and **Total Wagered** add up your finished bets at the [casino](../casino/README.md#goals-quests-and-rankings). A profit can be negative. You are ranked once your first round has been paid.
- **PvP Rating**, **PvP Wins**, **Best Rating** and **Win Streak** come from the [Arena](../pvp/README.md). You are ranked from character level 10.

Every rank belongs to one player. Between equal scores, the player listed later when the game was created ranks higher. Changing a displayed name would not decide the tie. The Friends view includes you and accepted friends only. A pending request is insufficient. A block in either direction hides both players from one another's rankings.

Use an ordinary action such as gathering copper. Return to **Rankings → Category → Total XP** to see the saved change. A refused action cannot move you up the board. The game reads current campaigns, including players who are offline. **Weekly** shows gains for players who had a starting score in that category. The week starts on Mondays at 00:00 UTC. A new party normally gets its first starting scores about five minutes after startup. The top three places for positive gains across the whole realm win [crowns](../seasons/README.md#weekly-crowns). Ties share a place, up to five winners per category. Filters only change who you see. During a [season](../seasons/README.md) you can choose between the boards of both realms.

Do not change or replace saved files while the game runs. If **Rankings** finds a file that does not match the running game, the game stops for everyone. Restore the file that the game saved last, or remove one that it never wrote, and start it again. At startup the game refuses a damaged file, but it cannot always tell when a valid file is an older copy.

## Reproduce the study

Check the recordings with Python 3.11 or later. The option `--verify-sources` works while the program's inputs match the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/9ad27579c0eb39093feb0daea004fbc675754614). Omit it if any have changed.

```sh
python3 -B realm/standings/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/standings/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/rank_replay.mjs --reference-only
python3 -B realm/checks/rank_restart.py --reference-only
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/standings/results/check.py --timings ordered/realm/standings
```
