# Equipped bonuses and durability

All operations use the caller's transaction. The caller holds the player for writes.

- Read occupied slots with the actual item and template. Ignore pieces at nonpositive current durability, using the
  template maximum when current durability is missing. Sum the twelve recognized numeric stats across template and
  item bonuses. A nonfinite total fails the action. This read creates no slots and changes no items.
- The names of the same pieces decide the [jewellery set](../../NUMBERS.md#jewellery-sets), and `stats` adds its bonus from the
  caller's numbers to the sum. `ahead` names the question of `stats`, so that it travels with others.
- Each read recomputes the totals. The original caches them for up to 600 seconds, so database edits may
  appear later. A wear check can clear the cache even if no item changes.
- Slot initialization creates only missing slots in the original order. Repeating it preserves equipment.
- Stat accumulation and wear follow the physical scan order of the equipment rows within the statement, so the
  join order of the item and template tables cannot change which slot comes first.
- Wear uses landed hits for weapons and received hits for armor. Compute each loss as hits times 0.03 times the
  multiplier, rounded to hundredths. Apply at most one loss per item. Fill missing durability from the maximum
  and clamp remaining durability at zero before rounding to hundredths.
- A break is reported only on the transition from positive durability to zero. The warning is reported only
  when a still-working item crosses from above ten percent to at most ten percent. The two flags cannot coincide.
  Zone battles, ambushes and Arena challenges share seven ordered loss fields. Friendly spars omit wear.
- `degrade` reads the worn pieces, wears them once and saves them. Several fights share the pieces of `worn` and call
  `Piece::wear` for each fight and `Piece::save` once.

`src/rules.rt` specifies the warning predicate. The database trial in `parts/goods/trials` checks slot initialization,
real stat totals, wear, broken equipment and missing durability. What the sets give has a trial in
[`attributes.py`](../../trial/attributes.py).

The contracts of [`fighters`](../fighters/CONTRACT.md) and [`hand`](../hand/CONTRACT.md) say how these totals reach a fight.
