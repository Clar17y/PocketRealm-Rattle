# A workshop for the whole map

[Build and play](../README.md#build-and-launch) · [First seven recipes](../workshop/README.md) · [Recipe rules](CONTRACT.md) · [Measured outcomes](results/REPORT.md)

Open **Workshop → All 196 recipes**. Choose a trade to see its recipes, your level, the station requirement and your available materials. Tick **Show only recipes I can craft now** to find orders you can fill. The 137 [equipment recipes](../smith/README.md) need a free backpack slot per piece. They include advanced designs you can learn by clearing sites.

## Your first leather

1. Go to Forest Edge. Hunt Field Mice until you have two Rat Pelts. Each attempt costs 50 turns and a pelt is not guaranteed. Rest as needed.
2. Return to Millbrook. Choose **Workshop → All 196 recipes → Tanning**.
3. Look for **Rat Leather**. One piece costs two pelts and five turns. Set the batch size and select **Craft**. Your receipt shows the actual XP and turns spent.
4. Check **Inventory**. You can sell the leather in town or put it in [Storage](../pack/README.md). **Skills** shows your Tanning progress. Ten pieces at full efficiency give 80 Tanning XP, enough to reach level two.

## Provisions and limits

| Trade | Stackable recipes | Equipment recipes |
|---|---:|---:|
| Refining | 30 | 0 |
| Alchemy | 14 | 0 |
| Tanning | 9 | 0 |
| Weaving | 6 | 0 |
| Weaponsmithing | 0 | 27 |
| Armorsmithing | 0 | 27 |
| Leatherworking | 0 | 28 |
| Tailoring | 0 | 30 |
| Jewelcrafting | 0 | 25 |

Millbrook accepts recipes through required level 20. More advanced orders need Thornwall. You can inspect the catalogue in the wilderness. There is no crafting station there. A missing material, low skill, insufficient turns or a full bag can prevent the entire order. Ingredients can come from both the backpack and the stash. An existing carried stack can grow in a full pack. An output only in the stash still needs a free backpack slot.

Both [direct hunts](../tactics/README.md) and [ambushes](../ambushes/README.md) can use all fourteen potion types with an active rotation and stock in your backpack. Combat does not draw from the stash. Potions that you can brew depend on available ingredients and your Alchemy level. Some ingredients and high-level characters in the [reference tests](results/REPORT.md) were supplied by the test harness.

## Save compatibility and reproduction

The first order or storage change that needs the additional records writes `PR18`. Earlier games remain readable. For older split world stacks whose creation dates were never recorded, the stash is treated as older than the carried stack. Keep a complete backup with the game stopped. Older versions cannot read the new record.

At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/b7f857e023985a6517c29281a53c35a34089f506), check the source hashes and run the offline tests with Python 3.11 or later. Omit `--verify-sources` on later checkouts.

```sh
python3 -B realm/artisan/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/artisan/results
```

For fresh comparisons use the [pinned Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/artisan.mjs
node realm/checks/produce_replay.mjs --reference-only
node realm/checks/phials_replay.mjs --reference-only
python3 -B realm/checks/artisan_restart.py --reference-only --game game
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/artisan/results/check.py --timings ordered/realm/artisan
```
