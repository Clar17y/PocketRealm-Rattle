# Play at the casino

[Start a private party](../friends/README.md) · [Casino rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Go to a town and choose **Casino** on the town page. The casino uses only gold inside the game. It has no other value and cannot be bought or cashed.

1. Under **Gold Exchange**, trade turns for gold. One turn is one gold. There is no way back.
2. Under **Roulette**, choose a place on the board, enter 1 to 1,000 gold and select **Place bet**. The corners of four numbers and the pairs of neighbours are in the two lists below the board.
3. The first bet starts a round for everybody at the table. You have 50 seconds to bet, up to twelve times. The wheel stops after 60 seconds.
4. The page loads itself again when betting closes, when the wheel stops and when the next round can start. To see new bets of other players sooner, select **Look at the table again**.

A win returns 36 times the stake for a number, 18 times for a pair, 9 times for a corner, 3 times for a column or dozen, and twice the stake for red, black, odd or even. The stake is part of that sum. Zero wins only for bets that name it.

**Live Bets** shows the bets of the whole group with names, also those of a player you blocked. **My Bets** keeps your last fifty finished bets, and the figure beside the title is what you won or lost with them. **Spin History** has the last twenty numbers. **Hot / Cold** counts the last 200. No number is ever due. The next one does not depend on them.

In a private group all members share one table. A solo character plays alone at its own table.

## If something gets in the way

You can close the page or stop the game after a bet. A finished round is always paid. A group is paid as soon as its game runs, a solo character with its next action. The page shows the new balance at once in both cases.

If the browser loses a reply, open the casino again and look at **My Bets** before you repeat the bet. An old page cannot place the same bet twice. The game says that the page is out of date.

You can hold at most 2,147,483,647 gold. If your winnings do not fit, they wait until you spend enough, and you cannot bet before that. If your save file is full, the game first drops sites that every opponent has left. If that is not enough, your winnings wait as well. The casino page then says so, and abandoning some sites makes room.

Betting, the exchange and the wheel do not count toward achievements, quests or rankings yet.

## Backups and privacy

Use the same trusted local operator and Linux directory as the [private group](../friends/README.md). The save files contain the word that decides the current round, so whoever can read them during a round knows its number. The game itself shows nothing about it before the wheel stops.

After the first bet, back up the entire stopped party directory, including `casino.save`. Never remove that file to get past a refusal at startup. Older versions of the game cannot open a character who has used the casino.

## Check the rules

For the comparison with the original game and the played rounds, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/casino_replay.mjs --reference-only
python3 -B -m unittest discover -s realm/casino/results
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/casino/results/check.py --timings ordered/realm/casino
```
