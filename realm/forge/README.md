# Upgrade or reroll equipment

[Launch the game](../README.md#build-and-launch) · [Make gear](../smith/README.md) · [Equipment slots](../outfit/README.md) · [Rules](CONTRACT.md) · [Evidence](results/REPORT.md)

**Every completed attempt permanently consumes a second item. A failed upgrade can destroy the target as well.** You can inspect every offer without committing to it.

## Try the Forge

1. Visit Millbrook or Thornwall. Open **Workshop → Forge** or **Equipment → Forge**. Remove anything you want to use from its equipment slot. An item in storage can stay there.
2. Choose the item you want to improve. Check its number, rarity, current bonuses and condition. An unnumbered drop has a copy number for this selection.
3. Review **Upgrade** or **Reroll**. Each option lists the eligible sacrifices. A second matching item in the same stack can be used. A broken piece is still eligible.
4. Expand **Review** under the item you are willing to lose. Check both numbers, the price and the risk. You can close the offer or choose another target without spending anything.
5. Confirm only if you accept the loss. The receipt identifies the spent item and the result. Use the link to inspect the surviving piece.

For a fresh game, [craft a Copper Helm](../smith/README.md) and inspect its quote. The starter Wayfinder Buckler can be offered as a sacrifice once you remove it. **There is no replacement starter grant.** In the walkthrough we used a separate test character.

## Prices before discounts

| Target rarity | Upgrade | Base chance | Reroll |
|---|---:|---:|---:|
| Common | 100 turns | 60% | Unavailable |
| Uncommon | 250 turns | 35% | 75 turns |
| Rare | 500 turns | 15% | 150 turns |
| Epic | 1,000 turns | 5% | 300 turns |
| Legendary | Unavailable | — | 600 turns |

An upgrade needs another weapon for a weapon, or another armor piece for armor. Both must have the same rarity. An upgrade adds one bonus and keeps previous picks. Each full skill level above a known recipe's requirement saves 20% of the price, reaching zero at five levels. Each point of allocated and working gear Luck adds 0.1 percentage points, up to ten additional points. The price can be zero while the risk remains.

With [Forge scrolls](../tokens/README.md), Luck doubles the adjusted chance up to 100%. Protection saves the target on a failed attempt. Every completed upgrade uses one active Luck charge. Only failure uses Protection. Neither saves the sacrifice. Rerolls leave both effects alone.

A reroll needs the same template and rarity. It replaces all bonuses. The result can be better, worse or identical. Neither operation restores durability. A surviving item stays in its original location. A previously counted drop gets its own permanent number when it first changes.

## Saves and reproduction

Stop the game before copying the entire save directory. A successfully transformed piece introduces a `PR21` record. Older campaigns open normally. An earlier executable cannot load that new record. The limit remains 64 KiB per campaign.

At the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/3af86b2469210ab7df11d3a756eb837d830586c6), check the recordings with Python 3.11 or later. Omit `--verify-sources` on a later revision.

```sh
python3 -B realm/forge/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/forge/results
```

For fresh comparisons, follow the [Linux setup](../../README.md#reproduce-from-source).

```sh
node realm/checks/forge_replay.mjs --reference-only
python3 -B realm/checks/forge_restart.py --reference-only --game game
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
python3 -B realm/forge/results/check.py --timings ordered/realm/forge
```
