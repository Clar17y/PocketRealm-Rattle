# Health, stamina and mana

Call with the same transaction as the action. Reads do not write projections back. Each pool uses
its own clock. Negative ages count as zero. The rules see at most 31,536,000,999 milliseconds and
at most the derived cap for the stored amount. The projection specification states this minimum.

The caller passes the [shared numbers](../numbers/CONTRACT.md) of its action, because level and attributes make the maxima and
the rates as [the table](../../NUMBERS.md#what-attributes-give) says. With the original's numbers all of it is as in the original.

Use vitality up to 160 and integral equipment health up to 65,535, including rerolled awards
above the usual 137. Larger bonuses fail the load with 500. Combat keeps its separate equipment limit.
Combat skills range from 1 through 100.
The view of the health carries the gear whose health its maximum counts, so a fight needs no second reading of the gear.
Use the evasion skill, defaulting to one. The independent resource rules support online rows with
unrelated point totals, overfull pools and premium entitlement. Estimates use the projected rates.

Setting all three values floors each at zero or above and stamps all three clocks together.
Setting HP alone touches only that value and its clock, preserving even a pending recovery.
Knockout sets HP to zero and saves the current maximum as the cost. HP does not regenerate during
recovery. Paying that cost tax-free restores a quarter of the current maximum, rounded down.

Resting all pools rejects recovery and charges for the longest heal. It reports fractional
healing but saves only whole HP. While a turn of rest heals a share of the maximum, HP comes back in whole points,
also in the reply, and costs no more turns than these points need.
Single-pool rest updates just the selected pool and clock. A read of a full pool cannot by itself
spend turns. Domain refusals precede writes. The returned bank and pool snapshots use the same
rows as the debit. The guild's rate is read once. The result carries the assessed tax, and the caller
settles it last, after logging the gross spend.
Propagate all worker faults so the bank and player changes roll back together.
