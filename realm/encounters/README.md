# Fight a world boss with your party

[Start a private party](../friends/README.md) · [Boss rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Everyone in a private game shares one boss at a time. **Each round you join costs 200 turns.** The game plays the rounds for you, so nobody has to be online when one starts. One player can also fight alone.

1. Sign in and open **Bosses**. If a boss is waiting to be fought, the link shows its name in brackets.
2. Travel to it. The Alpha Wolf appears in Deep Forest and Whispering Plains, the Ancient Spirit in Ancient Grove. If you are knocked out, recover first.
3. Choose **Sign Up (200 turns)**. You enter with your current health and full stamina and mana.
4. Tick **Auto re-signup each round** if you want to pay another 200 turns after each round you survive. You can change this choice for free until the round starts, as long as you are in the boss's zone and not knocked out.
5. The first round starts fifteen minutes after the boss appeared, the next ones five minutes apart. If nobody has signed up by then, the round starts as soon as somebody does. To fight together, sign up before the time on the page. While you wait for a round, the page loads itself again once a minute and right after the round.

The game uses your equipment, skills and active [template](../rotations/README.md) as they are when the round starts. Potions do nothing in these rounds, so a template that drinks one loses that turn. Once you have signed up, you fight on from anywhere and can still lose health and gold. With auto re-signup your health, stamina, mana and threat carry over from one round to the next. If you sign up yourself, you start afresh. The boss can have at most 300 health for each player in the round in Deep Forest and 600 in the other two zones. It keeps its share of health when the number of players changes.

## Win or lose

If you fall while others are still standing, you only drop out of the next round. It costs you no gold and you may sign up again. If **nobody** is left standing, everyone in that round flees. You may be knocked out or get away, and either way you lose some gold. The boss keeps the damage it has taken and waits for the next party.

When the boss falls, everyone who fought in any round is rewarded, even if they fell or left earlier. Each player gets two to four trophies, other drops and experience for the weapon they hold at that moment. There is a small chance to learn one of the boss's recipes. The size of your part in the fight only changes the experience. Rewards go straight to your inventory, even if your backpack is full. Take Alpha Wolf Fangs and Spirit Essences to [Vex](../vex/README.md), who trades shields, repairs and stones for them. Skill and character experience each stop at 1,000,000,000. Any excess is lost. Other fighters still receive their shares.

**Boss History** lists the fights you took part in. Everyone can see who fought and how much damage and healing they did. Only those who took part see health, threat and chosen actions. What you won, and what a defeat cost you, is shown to nobody else.

## How bosses appear

Every twelve hours the game picks one of nine wild zones. Three of them have a boss, so most tries bring none. The first try comes right after the game starts, unless a boss appeared less than twelve hours ago. Exploring Deep Forest, Ancient Grove or Whispering Plains can also reveal a boss at any time while none is open. A boss stays until somebody defeats it.

Keep the game running for rounds to start on time. If it was stopped when a round was due, it plays that one round at the next start.

A full save file never stops a round. Its owner still gets the rewards up to the experience limits, but can't sign up again before the file has room, and the automatic sign-up leaves them out. The game makes room by itself where it can, and abandoning old [sites](../rooms/README.md) helps too. On an expedition that may have to wait until it has ended. Each guild earns ten experience per round. The game tries its fighters in sign-up order until one can save the entry. If none can, the round goes on and the terminal reports the missed experience. Changing automatic sign-up also needs room to record your request for the guild contract.

If the computer's clock is set back, the running game keeps its latest time. Sign-ups go on, and the next round waits until the clock has caught up. Don't stop the game before then, because it can't start again until it does.

## Backups

After the first boss, back up the entire stopped party directory. It then also holds `encounters.save` with the shared fights. Older versions of the game can't open a character who has found a boss or signed up for one. If the game stopped during a round, start the same version once more before you update, so it can finish the round. Never remove `encounters.save` to get past a refusal at startup. The game keeps the last 100 fights with up to 1,000 rounds of each. What each player did is kept for the latest rounds, up to 16,384 entries with one for each player and round.

## Reproduce the study

Check the recordings with Python 3.11 or later. The option `--verify-sources` works while the program's inputs match the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/119d6f4473732625a657a7c8537f5fbcdf2e7d3f). Omit it if any have changed.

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
