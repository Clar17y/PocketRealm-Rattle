# Start a new character

[Build and launch](../README.md#build-and-launch) · [Creation rules](CONTRACT.md) · [Results](results/REPORT.md) · [Choose a weapon](../styles/README.md) · [Spend attributes](../attributes/README.md)

Open **Characters** and type a unique name with 3 to 32 ASCII letters, numbers or underscores. Names are case sensitive. **Create character** opens your new game at Forest Edge. Choose **Existing adventurer** to return to the original campaign at any time.

## Your first few minutes

1. Start [the guide](../tutorial/README.md) or skip it. Choose a sword, bow or staff from Kessa. Open Equipment and equip it. The Wayfinder Buckler already in your off hand gives seven accuracy and four maximum HP.
2. Select your name to spend up to five attribute points. Leaving Vitality at zero is allowed. Strength helps a sword, Dexterity a bow and Intelligence a staff. Only a scroll from the [token shop](../shop/README.md) returns spent points.
3. Open **Sites**. The first Small Vermin Nest holds one ordinary Field Mouse. It costs 50 turns to enter. A win earns skill and character XP and opens a chest. The mouse can leave if you wait four hours.
4. Gather Copper Ore or Oak Logs from the two starting deposits. Each starts with six units. Explore to find more. Take the free return to Millbrook to sell or process your supplies.

You begin with 100 of 104 HP, 100 of 103 stamina, 50 of 53 mana and 64,800 spendable turns. Refresh to see regeneration. Your character starts with all fifteen skills at level one and no XP. Four production trades can [make materials or potions](../artisan/README.md). The other five let you [turn the first deposit into equipment](../smith/README.md) and train toward better gear. The guide goes on with [your first talent](../talents/README.md), [a combat template](../rotations/README.md), the attribute points, your first exploration, a site, a deposit, a journey and the workshop. You can skip it at any step to play freely.

## Local saves

Opening another character leaves your existing tab on its current character. Each named game has a URL under `/c/Name/` and a separate `character-Name.save` file. The original campaign still uses `realm.save` and its original URLs. The server checks the player name and save revision on submissions. Refresh a stale page before taking another action. If the game cannot confirm a save, reopen the character to see whether your change was recorded before trying again.

**Anyone who can reach the local server can play any of these characters.** Names identify files. There is no login or privacy boundary between users on the same computer. Keep the game on loopback and use fictional names. Stop the process and back up the entire save directory before upgrading or moving it. The 64 KiB limit applies to each file. Older executables do not understand the new `PR14` records.

## Reproduce

Use Python 3.11 or later. At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/db6a645cc9670501a37abbff99f6a79a1ac9f1dc), compare the recorded source files as well as the observations. Omit `--verify-sources` on later revisions to inspect the saved results.

```sh
python3 -B realm/arrival/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/arrival/results
```

For fresh comparisons and timing use the [pinned Linux setup](../../README.md#reproduce-from-source). These commands work from the repository root with an isolated checkout of the original game under `game/`.

```sh
node realm/checks/arrival-reference.mjs
node realm/checks/birth_replay.mjs --reference-only
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/arrival/results/check.py --timings ordered/realm/arrival
```
