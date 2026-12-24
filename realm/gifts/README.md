# Collect a legendary family reward

[Track achievements](../badges/README.md) · [Manage equipment](../outfit/README.md) · [Inventory and storage](../pack/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Open **Achievements → Families**. Each family has its own milestones. Defeat 5,000 enemies in the same family to earn its legendary item. A single matching action can unlock several tiers. Use **View all tiers** to inspect the chain. The gear catalog under **Equipment** lists all nineteen items. Each links to its achievement and shows whether it is locked, ready to claim or claimed.

1. Open the completed family achievement and choose **Claim gear**.
2. Check the receipt for the name and permanent item number. Follow **View equipment**.
3. Equip the item if you meet its requirement. The Bandit Lord's Blade needs Melee 30. You may claim and carry it earlier.
4. Move a spare piece into storage if you need backpack space. Each new award starts unequipped, at full durability and without rolled bonuses.

**A full bag does not prevent a claim.** If the reward takes you over capacity, equip an eligible piece or make space before travelling, crafting or fighting. Swapping one worn piece for another may put the old piece back in your backpack.

**You can claim each item only once.** Discarding it or losing it on a destructive repair is permanent. Its sale value is zero. The Forge does not accept family rewards, so you cannot upgrade, reroll or sacrifice them.

## Saves and reproduction

The first delivery adds a `PR26` history before the existing achievement and point records. It keeps the original serial after removal. Earlier executables cannot open this format. Back up the entire save directory while the game is stopped.

At the measured revision, check the recordings with Python 3.11 or later. Omit `--verify-sources` on a later revision.

```sh
python3 -B realm/gifts/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/gifts/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/gift_replay.mjs --reference-only
python3 -B realm/checks/gift_restart.py --reference-only --game game
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/gifts/results/check.py --timings ordered/realm/gifts
```

To repeat the [check of all nineteen rewards](results/collection.py) on Linux, pass it the path of a game built from the merged release and its `assets` folder.
