# Train Melee, Ranged and Magic

[Build and play](../README.md#build-and-launch) · [Rules](CONTRACT.md) · [Results](results/REPORT.md) · [Character points](../attributes/README.md) · [Gear catalog](../outfit/README.md)

Open **Equipment** and choose a free training weapon from Kessa Ironweld. **Choosing** puts one item in your backpack. **Equipping** it sets your main hand. Both are free. A character who is recovering can take the gift and must recover before equipping it.

| Kessa's gift | Combat skill | Associated attribute | Working bonus |
|---|---|---|---:|
| Training Sword | Melee | Strength | +4 attack |
| Training Bow | Ranged | Dexterity | +3 ranged power |
| Training Staff | Magic | Intelligence | +5 magic power |

All three start at 70 durability. A broken weapon keeps its combat skill but loses the bonus. You can repair it, remove it or switch to another weapon you own. A weapon in the stash still counts as yours. Kessa offers no second training weapon while you own one. These gifts have no sale price. If you discard the only one you own or lose it in a destructive repair, the original claim rule makes you eligible again.

## Your first fight

1. Equip the weapon and check **Character** for your attack range, accuracy and effective bonuses.
2. In a wilderness area, open **Hunt**. Each fight costs 50 turns. Light Attack spends ten stamina, even with the staff. The staff targets magic defense.
3. Open **Skills** after a win. Each combat skill has its own XP and level. Melee and Ranged contribute to stamina, and Magic determines your mana pool. Your character earns separate XP.
4. Check the [catalog](../outfit/README.md) for equipment that requires a higher skill level. You can train toward all eight previously locked weapon requirements.

Unarmed hunts and ambushes use your highest combat skill. A tie favors Melee, then Ranged, then Magic. Unarmed [site battles](../vault/README.md) always use Melee. Your current skill can therefore differ between those two screens. An earlier fight keeps its own record after you switch weapons or level up.

## Compatibility and limits

For the original adventurer, the first accepted training weapon claim adds a `PR13` record. [New characters](../arrival/README.md) include it from creation. New records preserve both additional skill balances, their XP windows and the inputs needed by older logs. Existing campaigns keep their XP, equipment and unspent points. Keep a backup before upgrading. Older executables cannot read the new format.

Light Attack is the default. A [custom hunt](../tactics/README.md) can train several skills with one enemy. Find weapons in caches and site chests or [craft one](../smith/README.md) with the right materials. You can [learn talents](../talents/README.md) and [edit saved templates](../rotations/README.md). Multiplayer is still outstanding.

## Reproduce

Use Python 3.11 or later for the offline commands. At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/111260987dff916e940f37deb885e9d4aafdef2d), compare the exact recorded input files with `--verify-sources`. Omit the flag on later revisions.

```sh
python3 -B realm/styles/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/styles/results
```

For new native builds, service comparisons and timing, follow the [Linux instructions](../../README.md#reproduce-from-source) and run from the repository root.

```sh
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/styles/results/check.py --timings ordered/realm/styles
```
