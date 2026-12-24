# Equipment beyond Forest Edge

[Launch the game](../README.md#build-and-launch) · [Equipment rules](CONTRACT.md) · [Findings and timings](results/REPORT.md) · [Earlier starter gear](../kit/README.md)

Open **Inventory → Equipment**. You can see all twelve positions, your effective combat stats and the requirements of each item you own. **Gear catalog** lists all 162 original templates. Choose a position to jump directly to its items. A link on a worn item takes you to that exact copy.

## Getting and using gear

1. [Explore](../atlas/README.md) for caches or [clear a site](../vault/README.md) in a wilderness region. Learn a recipe or collect a piece of gear. If the piece did not fit, use [Storage](../pack/README.md) to claim it within ten minutes.
2. Look for the item under **Equipment**. Armor checks your character level. A weapon checks its own combat skill. You may have several identical pristine copies. **Equip one** selects just one copy and gives it an individual number, so the game can track its own durability.
3. Equipping replaces any item in the same position. It spends no turns. Each worn item frees one slot if it came from the backpack. Your current HP stays put when a health bonus raises your maximum.
4. Check condition after combat. Weapons wear when you land hits. Armor wears when enemies hit you. Broken pieces stay in place and supply no bonuses. You can remove them or pay to repair them. Each paid repair lowers the maximum. At zero the item is destroyed.
5. Return to town to sell an unequipped item with a sale price. A stashed item must be withdrawn before sale. Discarding pays nothing. Both operations affect only the chosen copy.

The current cache and site pools contain 36 gear templates. You can [train all three combat skills](../styles/README.md) to meet their requirements. Kessa offers a choice of three additional training weapons. [Named characters](../arrival/README.md) also start with a Wayfinder Buckler. The original adventurer has no buckler grant. The [workshop](../smith/README.md) offers 137 equipment recipes, including the 36 designs shared with drops. Some recipes need unavailable ingredients. Nineteen other designs are [rewards for defeating 5,000 enemies of one family](../gifts/README.md). The last two designs in the catalogue, both shields, have no local source yet.

Use the [Forge](../forge/README.md) in town to change an unequipped piece. The Forge lists the risk and the other item you must lose before you can confirm.

## Existing saves

The first time you wear one of the later drops, the game adds a `PR12` record. It tracks individual pieces and the gear that affected each retained battle or journey. You can sell, break or replace gear later and still reopen the old log. Untouched copies keep their original grouped counts. Old campaigns remain readable. Back up your save before using the new version because earlier executables cannot read the new format.

The local file limit remains 64 KiB. Crafted copies and first equips of later drops share the same three million serials over the lifetime of a save. An exhausted identifier range rejects another activation. It never reuses a deleted number.

## Reproduce

Use Python 3.11 or later. At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/c9210083d9cf834d60dc5e7b2f7bb11f255454e9), include `--verify-sources` to compare the recorded source bytes. On later revisions omit that option to inspect the saved evidence.

```sh
python3 -B realm/outfit/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/outfit/results
```

For a fresh build and service comparisons, follow the [Linux setup](../../README.md#reproduce-from-source). The catalog check reads the pinned seed. Timing uses temporary campaigns with their own saves and local ports.

```sh
node realm/checks/wardrobe.mjs
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/outfit/results/check.py --timings ordered/realm/outfit
```
