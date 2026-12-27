# Equipped bonuses and durability

All operations use the caller's transaction. The caller holds the player for writes.

- Read occupied slots with the actual item and template. Ignore pieces at nonpositive current durability, using the
  template maximum when current durability is missing. Sum the twelve recognized numeric stats across template and
  item bonuses. A nonfinite total fails the action. This read creates no slots and changes no items.
- Slot initialization creates only missing slots in the original order. Repeating it preserves equipment.
- Stat accumulation and wear follow the physical scan order of the equipment rows within the statement, so the
  join order of the item and template tables cannot change which slot comes first.
- Wear uses landed hits for weapons and received hits for armor. Compute each loss as hits times 0.03 times the
  multiplier, rounded to hundredths. Apply at most one loss per item. Fill missing durability from the maximum
  and clamp remaining durability at zero before rounding to hundredths.
- A break is reported only on the transition from positive durability to zero. The warning is reported only
  when a still-working item crosses from above ten percent to at most ten percent. The two flags cannot coincide.
  Battles, ambushes and duels report the same seven loss fields in the same order.

`src/rules.rt` specifies the warning predicate. The database trial in `parts/goods/trials` checks slot initialization,
real stat totals, wear, broken equipment and missing durability.

Combat uses the forge code for a plain crafted piece. Repeated rolls are stored as a sum per stat.
The adapter splits each sum into the fewest legal picks within the rarity budget. Critical bonuses
use integer hundredths, so adding the picks may differ in the last floating-point bit. Reinforcement
changes durability only and a Vex shield transformation clears rolls. Family rewards (144 to 162)
with host-added rolls are outside the Forge catalogue. A boss item whose merged bonuses do not form a
normal roll is tried after subtracting its exact stone bonuses. A reroll can leave an inactive augment
row, so the row alone does not grant stone stats. Unrepresentable bonuses fail the load.
