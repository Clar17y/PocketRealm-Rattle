# Wear and repair Forest Edge equipment

[Build and play](../README.md#build-and-launch) · [Comparisons and performance](results/REPORT.md) · [Rules](CONTRACT.md) · [Native source](src/lib.rt)

For gear from other regions, see the [wider equipment guide](../outfit/README.md).

1. [Explore Forest Edge](../trail/README.md) for hidden caches or clear the last room of a [site](../rooms/README.md) to open a chest.
2. Choose **Inventory → Equipment**. Look for the numbered item. Identical new copies share a card until one changes. An action affects only the numbered copy.
3. Equip a piece to move it out of the backpack. The previous piece in that slot returns to the pack. You need Melee level 8 to use the mace. Recover first if you are knocked out.
4. Open the equipment page after a battle to check wear. A broken piece stays in place and stops granting bonuses. Repairing it spends turns and permanently lowers its maximum durability. A repair can destroy an item with little maximum durability left. Read the warning before confirming.

| Equipment | Bonus while working | Repair turns, damaged / broken |
|---|---|---:|
| Rat Hide Gloves | +2 attack, +1 dodge | 50 / 75 |
| Spider Silk Belt | +3 health, +2 dodge | 50 / 75 |
| Boar Hide Boots | +2 armor, +2 health | 50 / 75 |
| Boar Tusk Mace | +10 attack, +1 armor | 75 / 113 |

Armor has no sale price. To sell a mace, return to Millbrook and remove it first. Sale price depends on rarity and durability. Equipment affects direct hunts, ambushes, site battles and [training against known creatures](../siteplay/README.md#try-your-build-for-free). Training does not wear it out. The practice fighter there still uses its own starting conditions.

## Your save

Back up the campaign while the server is stopped. Earlier saves open without a conversion step. The first saved equipment change writes PR7, which older programs cannot open. [Item identity and condition](../app/src/gear.rt) use the lifetime grant count for each template and rarity. Worn items, changes and removals take additional space. The local save has a 64 KiB limit. An update that cannot fit is refused. Your previous file is preserved.

The [storage update](../pack/README.md) now enforces capacity and lets you move items into the stash or claim pending loot. This guide covers the four Forest Edge templates. You can also [equip drops from other regions](../outfit/README.md) and [craft individual gear](../smith/README.md), including designs learned from site chests.

## Reproduce

Use Python 3.11 or later for the offline commands. The optional source comparison checks the 332 inputs at the [measured commit](https://github.com/Clar17y/PocketRealm-Rattle/tree/2f581233c961a693e69bb377b2bd172631b5418a). On later commits omit `--verify-sources` to inspect the saved observations and timings independently of source drift.

```sh
python3 -B realm/kit/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/kit/results
```

For new builds use the [pinned Linux setup](../../README.md#reproduce-from-source). These scripts run the earlier campaigns too. New equipment observations go to `ordered/realm` and new equipment timings to `ordered/realm/kit`.

```sh
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```
