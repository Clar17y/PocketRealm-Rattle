# Fight other players in the Arena

[Start a private party](../friends/README.md) · [Arena rules](CONTRACT.md) · [What was checked](results/REPORT.md)

The Arena opens to every member of a private party at character level 10. Your opponent can be offline. A solo game has no Arena.

1. Go to a town and open **Arena**. The ladder lists the members near your rating with their titles, best first. Everybody starts at 1000.
2. **Scout** costs 100 turns. It shows the opponent's style, armor, total power beside yours, the size of the saved rotation, stamina and mana. The other player learns that you looked. Your last report stands beside that player on the ladder, with its date. It is hidden while the player is not on your ladder, for example in the six hours after your attack, and gone after 50 newer scoutings of the same player.
3. **Fight** costs 500 turns. You bring your current health, stamina and mana. The defender is always at full strength and uses the equipment and rotation of that moment. After 100 rounds the fight is a draw.
4. The result shows the replay and your new rating. The defender finds an alert beside **Arena** and the same replay in **History**, also after a restart.
5. To fight a friend without a rating, open **Friends** and choose **Spar**. It costs 200 turns. Very old replays, including your last spar, can disappear when Arena history fills up.
6. **Rankings** has four boards for the Arena: PvP Rating, PvP Wins, Best Rating and Win Streak. The last one is your current streak.

## What a fight changes

- You pay the turns and keep the health, stamina and mana that remain. Both ratings and records change, and both sides' equipment wears. Nobody gains or loses gold, experience or items.
- If you lose your own attack, you get away with 15% of your health or with 1. You never have to recover afterwards. The defender loses no health at all.
- You can attack the same player again after six hours. If that player attacked you in the last seven days, your attack is a revenge and costs 250 turns. The button still asks for 500 and stays closed if you have less, as in the original.
- You can challenge players within a quarter of your own rating, or 100 points if that is more. The ladder looks further when it finds fewer than ten opponents, so it can show somebody whom you cannot challenge yet.
- A friendly fight costs its turns and nothing else. Your friend gets a letter with the result. It calls a draw a loss, as in the original.
- Every win counts toward the Arena achievements, but a tier unlocks only when you win a fight that somebody else started. An attack that you win counts for no assignment and no guild contract either. The original has the same gap.

The game refuses an attack before it costs anything: during a fight in an encounter site, outside a town, below level 10, while you recover, without health, within the six hours, outside the rating range, with too few turns or when the other player's save file is full.

Others can attack you while you fight your way through a site. Your room stays as it was.

## Differences from the original

- The original shows an error after an attack that you win, although it saves the fight. Here you see the result.
- The ladder and the rankings list every member from level 10, not only those who have opened the Arena before.
- Arena assignments can appear on your quest board after your first scouting, attack or defense. A defense that you do not lose counts on the board of its day (UTC), even if you have not played that day. In the original you have to open that board first.
- Alerts stay until you choose **Mark all as read**, which covers the fights on that page. There are no push messages.
- Each side keeps its last 100 fights. Rotations with hundreds of steps can fill the file sooner. Then the group's oldest fights go first.
- Somebody else's attack changes your save. If the game then calls a form outdated, reload the page and try again. Nothing was charged.

## Backups

The first scouting or fight creates `arena.save` in the party directory. Back up the whole stopped directory. Its files belong together. The game refuses to start if `arena.save` or the save of a fighter was put back alone. If the game stopped during a fight, start the same version once more before you change to a newer or an older one. It finishes that fight and charges it once. Older versions can't open a party that has used the Arena.

## Reproduce the study

The comparison runs the pinned original without changes and needs Node.js 24. The second program plays three members over HTTP on Linux. It also opens saves that look as if the game had stopped after each file of a decision.

```sh
node realm/checks/pvp_replay.mjs --reference-only
node realm/checks/pvp_replay.mjs PROBE
python3 -B realm/checks/pvp_restart.py BINARY ASSETS
bash scripts/verify-realm.sh
```
