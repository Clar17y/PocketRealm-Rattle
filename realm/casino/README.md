# Play at the casino

[Start a private party](../friends/README.md) · [Casino rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Go to a town and choose **Casino** on the town page. The casino uses only gold inside the game. It has no other value and cannot be bought or cashed.

1. Under **Gold Exchange**, trade turns for gold. One turn is one gold. There is no way back.
2. Under **Roulette**, choose a place on the board, enter 1 to 1,000 gold and select **Place bet**. The buttons **Bet 10**, **Bet 50** and **Bet 100** bet their own amount at once. Red, black, odd, even, the dozens and the columns light up their numbers. Corners of four numbers and pairs of neighbours are in two lists below the board. Each list has its own amount and its own buttons.
3. The first bet starts a round for everybody at the table. You have 50 seconds to bet, up to twelve times. The page counts them down and then takes the buttons away. The wheel stops after 60 seconds, and the next round can start five seconds later. Your bets lie on the table as gold chips, those of others as silver ones. From four chips on a place, a number says how many there are.
4. The page loads itself again when the wheel stops and when the next round can start. It remembers the amount of your last bet.

A win returns 36 times the stake for a number, 18 times for a pair, 9 times for a corner, 3 times for a column or dozen, and twice the stake for red, black, odd or even. The stake is part of that sum. Zero wins only for bets that name it.

**Live Bets** shows the bets of the whole group with names, also those of a player you blocked. **My Bets** keeps your last fifty finished bets, and the figure beside the title is what you won or lost with them. **Spin History** has the last twenty numbers. **Hot / Cold** counts the last 200. No number is ever due. The next one does not depend on them.

In a private group all members share one table. While no round is running, an open page does not notice that somebody else has started one. If you want to bet together, select **Wait for the next round**. That page looks at the table every five seconds and shows the round as soon as somebody starts it. While it is open, your sign-in counts as used, so close it when you leave. A solo character plays alone at its own table.

## Goals, quests and rankings

- **Achievements.** Ten goals belong to the casino. They ask for your first bet, for the gold you bet, for the turns you exchange and for the gold you hold at once. Start tracking on the achievements page, or nothing unlocks. Your earlier bets and exchanges still count. A goal that you have already met unlocks with the next exchange, bet or win that checks it. For the last kind, only the gold you hold right after an exchange or a win counts.
- **Daily quests.** High Roller asks for 100, 500 or 2,000 gold in bets and Gambler for 5, 12 or 25 bets, depending on your level. You can also get them outside a town. A bet counts as soon as the game accepts it. If you do not want to bet, replace the quest like any other.
- **Rankings.** Casino Profit and Total Wagered show how you compare with your group. They count a bet once its round has been paid. A profit can be negative, and the other members can see it.

## If something gets in the way

You can close the page or stop the game after a bet. A finished round is always paid. A group is paid as soon as its game runs, a solo character with its next action. The page shows the new balance at once in both cases.

If the browser loses a reply, open the casino again and look at **My Bets** before you repeat the bet. An old page cannot place the same bet twice. The game says that the page is out of date.

You can hold at most 2,147,483,647 gold. If your winnings do not fit, they wait until you spend enough, and you cannot bet before that. If your save file is full, the game first drops sites that every opponent has left and gathering spots that are used up. If that is not enough, your winnings wait as well. The casino page then says so. Selling or discarding something makes room, and so does abandoning some sites.

Leave the computer's clock alone while you play. After it has been set back, the running game keeps its latest time, and the next round waits until the clock has caught up. Don't stop the game before then. After a restart with an earlier clock a finished round stays closed, and an open payment waits until the clock reaches the end of that round again. If the clock is even behind the start of the last round, the casino is closed, a character with a bet in that round cannot play at all, and a group cannot start again. The world bosses and events of a group keep times of their own, and a group cannot start while the clock is behind one of them. Correct the clock and start the game again.

## Backups and privacy

Use the same trusted local operator and Linux directory as the [private group](../friends/README.md). The save files contain the word that decides the current round, so whoever can read them during a round knows its number. The game itself shows nothing about it before the wheel stops.

After the first bet, back up the entire stopped party directory, including `casino.save`. Never remove that file to get past a refusal at startup. Older versions of the game cannot open a character who has used the casino. A character who used it in an earlier test build cannot be opened by this version.

## Check the rules

For the comparisons with the original game and the played rounds, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/casino_replay.mjs --reference-only
node realm/checks/casino_goals_replay.mjs --reference-only
python3 -B -m unittest discover -s realm/casino/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/casino/results/check.py --timings ordered/realm/casino
```
