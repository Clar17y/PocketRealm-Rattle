# Fight a world boss with your party

[Start a private party](../friends/README.md) · [Boss rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Everyone in a private game shares one boss at a time. **Each round you join costs 200 turns.** The game plays the rounds for you, so nobody has to be online when one starts. One player can also fight alone.

1. Sign in and open **Bosses**. The name in brackets beside the link is the boss that you can fight now.
2. Travel to it. The Alpha Wolf appears in Deep Forest and Whispering Plains, the Ancient Spirit in Ancient Grove. If you are knocked out, recover first.
3. Choose **Sign Up (200 turns)**. You enter with your current health and full stamina and mana.
4. Tick **Auto re-signup each round** if you want to pay another 200 turns after each round you survive. You can change this choice for free until the round starts, as long as you are in the boss's zone.
5. The first round starts fifteen minutes after the boss appeared, the next ones five minutes apart. If nobody has signed up by then, the round starts as soon as somebody does. To fight together, sign up before the time on the page.

The game uses your equipment, skills and active [template](../rotations/README.md) as they are when the round starts. With auto re-signup your health, stamina, mana and threat carry over from one round to the next. If you sign up yourself, you start afresh. Each player who joins a round adds 300 to the boss's health in Deep Forest and 600 in the other two zones. The boss keeps its share of health when that number changes.

## Win or lose

If you fall while others are still standing, you only drop out of the next round. It costs you no gold and you may sign up again. If **nobody** is left standing, everyone in that round flees. You may be knocked out or get away, and either way you lose some gold. The boss keeps the damage it has taken and waits for the next party.

When the boss falls, everyone who fought in any round is rewarded, even if they fell or left earlier. Each player gets two to four trophies, other drops and experience for the weapon they hold at that moment. There is a small chance to learn one of the boss's recipes. The size of your part in the fight only changes the experience. Rewards go straight to your inventory, even if your backpack is full. Alpha Wolf Fangs and Spirit Essences have no use yet, because this version has no trophy exchange.

**Boss History** lists the fights you took part in. Everyone can see who fought and how much damage and healing they did. Only those who took part see health, threat and chosen actions. What you won, and what a defeat cost you, is shown to nobody else.

## How bosses appear

Every twelve hours the game picks one of nine wild zones. Three of them have a boss, so most tries bring none. The first try comes right after the game starts, unless a boss appeared less than twelve hours ago. Exploring Deep Forest, Ancient Grove or Whispering Plains can also reveal a boss at any time while none is open. A boss stays until somebody defeats it.

Keep the game running for rounds to start on time. If it was stopped when a round was due, it plays that one round at the next start.

## Backups

After the first boss, back up the entire stopped party directory. It then also holds `encounters.save` with the shared fights. Older versions of the game can't open a character who has signed up. If the game stopped during a round, start the same version once more before you update, so it can finish the round. Never remove `encounters.save` to get past a refusal at startup. The game keeps the last 100 fights, up to 1,000 rounds of each, and the details of the latest rounds.

## Reproduce the study

Check the recordings with Python 3.11 or later. The option `--verify-sources` works while the program's inputs match the measured revision. Omit it if any have changed.

```sh
python3 -B realm/encounters/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/encounters/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/encounter_replay.mjs --reference-only
node realm/checks/bossfight_replay.mjs --reference-only
node realm/checks/bossloot_replay.mjs --reference-only
python3 -B realm/checks/boss_restart.py --reference-only
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/encounters/results/check.py --timings ordered/realm/encounters
```
