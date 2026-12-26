# Active events and activity exclusions

Read active events newest first in exactly one zone or in the global scope. The scheduler owns expiry.
Apply zone multipliers before global ones, clamping each reduction factor at 0.1. A family match takes
precedence over a resource match when both contexts exist. Filter badges independently by entity type.

Check activity under the player lock. Clear a site reference only when the referenced site is absent,
belongs to someone else or is in another zone. A valid site takes precedence over an expedition in progress.
The caller must preserve a cleared reference on later refusals.
