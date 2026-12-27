# Spend character points

[Build and launch](../README.md#build-and-launch) · [Rules](CONTRACT.md) · [Results and limits](results/REPORT.md) · [Allocation code](src/lib.rt)

Choose **Skills → Character** or use the **Character** link in your adventurer panel. Your level, character XP and unspent points appear at the top. The bar shows progress to your next level. The level cap is 100.

A [new named character](../arrival/README.md) has five unspent points and zero Vitality. The existing adventurer keeps the original five in Vitality. Each character level earned after that gives you one point. Some [achievements](../rewards/README.md) give extra points. Earlier campaigns keep the unspent balance they already earned. A level in a skill such as Mining or Melee has its own separate progression.

Choose **Raise** under an attribute and select how many points to spend. Check the new total in the menu before you confirm. **Only an Attribute Reset Scroll from the [token shop](../shop/README.md) returns spent points.** You can leave points unspent as long as you like. A second tab with an old form needs a refresh.

| Attribute | Effect in this build |
|---|---|
| Vitality | Each point adds five maximum HP and increases passive regeneration and healing per rest turn. A new rate also applies to time since the last HP update. |
| Strength | Each point adds one attack and one accuracy when using Melee. Your attack determines your base damage range. |
| Evasion | Helps with avoidance and fleeing. Every ten points adds one speed for initiative rolls. Automatic room fights always start with the player phase. |
| Luck | Can improve the rarity of equipment from hidden caches. Gathering and crafting read equipment luck separately. |
| Dexterity | Improves attack and accuracy with Ranged, including [Kessa’s bow](../styles/README.md). |
| Intelligence | Improves attack and accuracy with Magic, including [Kessa’s staff](../styles/README.md). |

Check **Combat & health** to see your current stats with working [gear](../outfit/README.md). If you are knocked out, the cost to recover stays at the amount recorded at defeat. Your HP on return uses the new maximum. [Training](../rematches/README.md) shows what a change does without spending turns.

## Saves and replays

Keep a backup before upgrading. Reading the game never spends a point or converts an old file. The first successful allocation adds a `PR11` record. Previous executables cannot open the new format. It preserves your earlier battle inputs, so spending points after a fight cannot make you stronger in that replay. The local campaign retains the 64 KiB file limit.

You can inspect the current character via `GET /api/v1/player/attributes`. Allocation uses the local `POST /play/allocate` form with the save revision, attribute number and number of points. It does not spend turns. Named forms also include the player name and use the character’s own URL.

## Reproduce

Use Python 3.11 or later. At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/28a7dd9d6869f21d3995bb79020e852ee90aad25) use `--verify-sources` to compare the recorded source bytes. Omit the option on later versions to check the saved data and timing table.

```sh
python3 -B realm/attributes/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/attributes/results
```

For new comparisons, follow the [pinned Linux setup](../../README.md#reproduce-from-source) and run from the repository root.

```sh
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/attributes/results/check.py --timings ordered/realm/attributes
```
