# Backpack, stash and pending loot

[Build and play](../README.md#build-and-launch) · [Findings and performance](results/REPORT.md) · [Rules](CONTRACT.md) · [Storage code](../app/src/cargo.rt)

Open **Inventory → Storage** to see your backpack, stash and any waiting rewards. Each stack takes one slot, regardless of quantity. Each unworn piece of equipment in your backpack takes one more. You start with 24 slots. Champion adds eight until it expires.

## Making space

* **In town**, deposit a quantity or select several stacks and individual pieces to move together. The workshop can use ingredients in either location. It uses the oldest materials first.
* **In the forest**, equip an eligible item or discard something you can spare. Discarding pays no gold. Confirm the quantity and item before continuing. You can still gather into a stack you already carry.
* **At exactly the limit**, you can still travel and fight. You can withdraw an entire stack into a matching stack with the batch control. A single withdrawal needs an open slot.
* **Over the limit**, opening a new stack, traveling, fighting, exploring and crafting are blocked. Items remain yours. Open Storage to get back under the limit.

## Claiming loot

**Waiting rewards expire after ten minutes. Each group can be claimed once.** Refresh to check the time. Neither refreshing nor restarting the game buys more time.

1. Free enough slots for the entries you want. A claim needs one open slot per selected entry, even if it can merge.
2. Select items in the pending group. The game takes them in displayed order.
3. Open **Review claim** and confirm. Every unselected item and every selection that does not fit will be discarded. Confirming an empty selection discards the whole group.

If several groups wait, **Claim everything that fits** takes them in one step, oldest first. A group that doesn't fit whole stays in the list, so nothing is discarded.

A log can show an item that was rolled but never entered your inventory. Claim pending loot before walking away. Walking discards it. A Hearthstone or Teleport Scroll keeps it until expiry. You can claim a reward in the forest. You can also drink a stored health potion or equip a stored item by opening [Equipment](../kit/README.md). Removing an item equipped from stash leaves it there. To sell it, withdraw it in town.

## Limits

When two journeys finish in the same millisecond, the later log can show the earlier journey's pending loot notice because the log identifies it by time.

## Save compatibility and evidence

Back up your campaign while the game is stopped. A PR8 save adds storage and pending records ahead of the existing campaign. Old files still open unchanged. An older executable cannot read the new prefix. The local 64 KiB save limit still applies. Discarding equipment records the removed ID. If that record will not fit, abandoning an unwanted site can free file space. Pending loot also frees its space when it expires after ten minutes. Each accepted form spends its revision once. A failed action leaves the prior file and its expiry times intact.

Use Python 3.11 or later for the offline checks. The optional source comparison uses the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/96035e80d448f1745c662a069bed6c4030e12021). On a newer revision, omit `--verify-sources` to read the archived evidence independently.

```sh
python3 -B realm/pack/results/check.py --verify-sources
python3 -B -m unittest discover -s realm/pack/results
```

For new runs, use the [pinned Linux setup](../../README.md#reproduce-from-source). The verification script also replays all earlier campaigns. Look in `ordered/realm` for new comparisons and `ordered/realm/pack` for new timings.

```sh
bash scripts/verify-realm.sh
bash scripts/benchmark-realm.sh
```
