# Play a season and win weekly crowns

[Start a private party](../friends/README.md) · [Season rules](CONTRACT.md) · [What was checked](results/REPORT.md)

A season is a second realm inside your private party. Everybody who joins starts there with a fresh character and competes on boards of its own. Your first character stays as it is and waits in the **Preseason**. When the season ends, what you earned in it comes home. A solo game has no seasons.

## Join and switch

1. The host stops the game and uses `--season` to start or end a season. When the season opens, your first page says it is live. Open **Seasons**.
2. Enter a name for your seasonal character and choose **Join season**. It may be a new name or your old one, but nobody else in this season can have it. You play the new character at once.
3. To go back, open **Seasons** and choose **Switch** beside the other character. Each keeps its own bank, travel, fights and level. Joining and switching sign you out in every other browser.
4. You still sign in with your first name. The game continues with the character that you played last.

Friends, blocks and letters belong to you and not to a character. Others see the name that you play now, and a search finds both. A letter always costs your first character 25 gold. World bosses, events, the casino table and the [Arena](../pvp/README.md) exist once in each realm. A [friendly fight](../pvp/README.md) is only for first characters. Your Champion benefits follow you into a season and end when your time runs out or the host takes the grant back.

## Weekly crowns

Every Monday at 00:00 UTC, each of the 25 rankings gives gold, silver and bronze crowns for the three best gains of the week. Both realms have their own. Equal gains share a place, and no ranking gives more than five crowns.

- Open **Rankings → Weekly** to see the gains so far. **Crowns** ranks everybody by the crowns won, and **Hall of Fame** keeps the winners of past seasons.
- A crown needs a starting value. Preseason takes its first values after five minutes of play, so later gains count on the next Monday. A new season takes its first values on its first Monday.
- Crowns count for 21 achievements, three in each group of rankings.
- If the game was off on Monday, it awards the crowns when it next runs. After fourteen days without a run the gains are lost, as in the original.

Rankings, crowns and past winners can be read without signing in. Anyone who can open the address of your party sees names, levels, titles and scores there, but no gold, items, letters or friends.

## When the season ends

XP brought home by a merge counts toward your Preseason weekly gains.

The host ends a season. **Notices** tells everyone which character they now play. It lists your reward achievements after evaluation and your weekly crowns while the season still holds them. The planned date is only shown. From that moment the boards are final and your seasonal character is frozen: it can sort, sell and use what it owns, but it can't travel, gather, fight or craft. You can switch home at any time, but not back. Existing expedition timers keep running until the first merge. At a recruitment deadline, five or more sign-ups start the fight. With fewer it ends.

Then the host merges the season. Your first character gets

- all gold, character experience and skill experience, with the levels and attribute points that follow from the new totals
- achievements, crowns, bestiary kills and recipes
- the off-hand that you started with, in storage, if the seasonal character still owns it.

Everything else that you found or made stays behind, with the talents, templates and statistics of the season. **Seasons** keeps name, level and experience of the old character.

If your gold would exceed 2,147,483,647, or if your save has no room, your merge waits until the host tries again. Nothing is lost, and nobody else has to wait.

## Host a season

Stop the game first. The list shows newest seasons first, with their original numbers and preparation status. For activate, end, evaluate and merge, check the number, name and action before typing `yes`. Any other answer or end of input cancels the command. Merge transfers progress to the permanent realm. If a member has an unsettled bet, wait for payment and repeat merge for that member. Then run one step at a time in the directory with the built game. The first word after `--season` is the clock, and `live` is the time of your computer. All dates are UTC.

```sh
party="$HOME/.local/share/pocketrealm-friends"
./pocketrealm "$party" --season live create "Frost" 2026-01-05 2026-02-02T18:00
./pocketrealm "$party" --season live reward 1 character_xp 1 1 "Frost Crown" 32
./pocketrealm "$party" --season live prepare 1
./pocketrealm "$party" --season live activate 1
```

`create` only plans a season and prints its number. `reward` names a ranking, the first and the last place, a title for the season's page and up to eight [achievements](../badges/README.md) by number. You can add up to 50 rewards until the season starts and take one back with `unreward 1 NUMBER`. `prepare` makes the new realm, and `activate` opens it. Only one season can run at a time. `list` shows all seasons and rewards. Every command, `list` too, opens the whole party for a moment. Unless you have paused the game, whatever is due happens then, such as a boss round, a casino payment or the crowns of a new week.

When the season is over, stop the game again.

```sh
./pocketrealm "$party" --season live end 1
./pocketrealm "$party" --season live evaluate 1
./pocketrealm "$party" --season live merge 1
```

`evaluate` fills the Hall of Fame and gives the achievements. Each winner still claims what an achievement pays. Run it before `merge`: once everybody has come home, the season is archived and can give no more rewards. If the season has rewards, `end` reminds you of it, and `merge` warns you before you type `yes`. `merge` names those who could not come. Run it again when they have room.

A refused step says why and changes nothing. If the computer stops during a step, start the game or run the same step again. It goes on where it stopped and gives nothing twice.

## Differences from the original

- The host can add rewards to a planned season. The original has rewards in its database, but no screen or request that creates one. A reward can't give an item here, because the original has no list of such items.
- The original awards crowns only when its server runs in the first two minutes of a Monday.
- The original takes the postage from the character that you play.
- A seasonal character has no **Spar** button. The original shows one that never works.
- Until a party has its first season, crowns begin once the game has run for five minutes. A short visit to an older party leaves its files as they were.

## Backups

The first season or weekly run creates `seasons.save` in the party directory. Each season also has a folder of its own, such as `season-1`. Back up the whole stopped directory. The game refuses to start if one of these files was put back alone. A folder is no longer needed once its season is archived, but it is the only place that still has the complete seasonal characters. Older versions can't open a party that has used seasons or won crowns.

## Reproduce the study

The comparison runs the pinned original without changes and needs Node.js 24. The second program is the host and three members over HTTP on Linux. It stops the game after every file of a step.

```sh
node realm/checks/season_replay.mjs --reference-only
node realm/checks/season_replay.mjs PROBE
python3 -B realm/checks/season_restart.py BINARY ASSETS
bash scripts/verify-realm.sh
```
