# Spend the points you earn from achievements

[Start a character](../arrival/README.md) · [Track achievements](../badges/README.md) · [Choose attributes](../attributes/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

1. Enable achievement tracking. Open **Achievements** to inspect the goals. If a card groups several tiers, open **View all tiers**.
2. After unlocking an award with attribute points, select **Claim points**. An unused reward does not count toward your balance.
3. Follow **Spend points** on the receipt. The character page shows both the balance you can spend and your lifetime earnings from achievements. Spending never reduces the lifetime figure.
4. Expand the attribute you want to raise, choose an amount and check the resulting total. **Confirm** applies a permanent change. You can also leave the points unspent.

Veteran, at character level 25, pays one point. Legend, at level 50, pays three. Both need tracking to be on [before you reach level 100](../badges/README.md#older-saves). Levels and achievements add to one budget, which your six attributes share. A talent reset does not refund character attributes.

## What changes when you spend

Vitality raises maximum health by five per point. An increase keeps the existing recovery cost if you were knocked out. An earlier battle continues to show the stats used at departure. Your next adventure uses the new stats.

The five starting points are already in Vitality for the original adventurer. A newly named character can allocate them freely. Existing records and active equipment remain in place. A collected point award adds a `PR25` payment history. Stop the game and back up the entire save directory before switching executables. Older versions cannot load the new payment record.

## Reproduce the study

At the measured revision, check the recordings with Python 3.11 or later. Omit `--verify-sources` on a later revision.

```sh
python3 -B realm/rewards/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/rewards/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/reward_replay.mjs --reference-only
python3 -B realm/checks/reward_restart.py --reference-only --game game
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/rewards/results/check.py --timings ordered/realm/rewards
```

To repeat the [adventures with 107 points](results/outings.py) on Linux, pass it the path of the packaged game and its `assets` folder.
