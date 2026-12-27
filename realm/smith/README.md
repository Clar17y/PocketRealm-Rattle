# Make equipment and wear it

[Play from source](../README.md#build-and-launch) · [Stackable supplies](../artisan/README.md) · [Equipment catalogue](../outfit/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

Open **Workshop → All 196 recipes**. All 137 individual equipment recipes now use the actual production path. Each piece gets a number, its own rarity and any bonus rolls. Some recipes need a higher skill, a different town or a recipe that a site, a boss or the [token shop](../shop/README.md) teaches. Four need trophies of a [world boss](../encounters/README.md), which only a private group fights.

## Make a Copper Helm from the starting deposit

1. [Create a character](../arrival/README.md). The new character starts at Forest Edge with six Copper Ore available to mine.
2. Under **Gather**, enter **180** for Copper Ore and choose **Gather Copper Ore**. A full deposit gives six ore. You may also find gems.
3. Return to Millbrook and open **Workshop**. Set the Copper Ingot batch to **3** and craft it. This costs 15 turns.
4. Choose **All 196 recipes → Armorsmithing → Copper Helm**. Craft one for ten turns. Choose the numbered helmet in the receipt and equip it on the Equipment screen.
5. Check the head slot, armor and backpack count. The common helmet in [our walkthrough](results/REPORT.md) added four armor. You can leave the Wayfinder Buckler equipped.

In town, open the [Forge](../forge/README.md) to see the upgrade price for a piece you made. The sacrifice is permanent.

## Before ordering a batch

Every item needs a free slot **before** materials are consumed. Two identical swords take two slots. The skill to make an item can differ from the skill or character level to wear it. The receipt links to the actual copies. If you cannot equip one yet, store it and return when you meet the requirement.

All pieces in the same order use the skill level and working equipment luck you started with. Each complete ten levels above the recipe requirement increases base maximum durability by five percent before the game rounds it down. Gaining a level from the order can improve the next order.

A backpack has zero durability and never needs repair. Capacity depends on its tier and rarity, with extra slots from belt bonuses. A swap to a smaller bag can leave too many items in the backpack. Return to town and use [Storage](../pack/README.md) or sell items to make room. Gear can break in a fight. A broken weapon still selects a combat skill but supplies no working bonuses.

## Continue and verify

Back up the entire campaign directory with the game stopped. The first equipment order adds `PR19` to the earlier format. Earlier saves stay readable, and the new game keeps past battle effects when a piece is repaired, sold or destroyed. Older executables cannot read the new record. The 64 KiB limit still applies.

At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/0dcee55d392eca86ee1a57917d6a1df75ba795bf), use Python 3.11 or later to check the stored observations, timing tables and bound inputs. Omit `--verify-sources` when reading older evidence from another revision.

```sh
python3 -B realm/smith/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/smith/results
```

For an independent rerun use the [Linux source setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/artisan.mjs
node realm/checks/smith_replay.mjs --reference-only
python3 -B realm/checks/smith_restart.py --reference-only --game game
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/smith/results/check.py --timings ordered/realm/smith
```
