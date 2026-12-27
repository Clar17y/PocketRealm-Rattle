# Active events, scheduler and activity exclusions

Read active events newest first in one zone, in the global scope, or across all scopes.
Apply zone multipliers before global ones, clamping each reduction factor at 0.1. A family match takes
precedence over a resource match when both contexts exist. Filter badges independently by entity type.

Spawning enforces per-zone cap (2), global ambient cap (4, excluding bosses) and per-zone effect-type
uniqueness within the caller's transaction. Expiring stale events transitions active rows past `expires_at`,
cancels waiting or in-progress boss encounters on stale boss events, and appends world and zone end messages
to `Done.live` after persisting `chat_messages`. Cancelling an event expires it at `tx.now` and cancels any
active boss encounter.

The catch-up scheduler runs expiry, the caller's due-boss hook, the 12-hour boss spawn check, and the
30-minute ambient spawn check (50/50 world-wide vs zone) in the original RNG draw order. Callers acquire
`Root::Slot(SPAWN_SLOT)` so concurrent spawns serialize without over-spawning. Expiry and due rounds
run on each check. New spawn attempts run at most once per minute. Choosing a boss zone consumes the
12-hour attempt even when that zone has no boss. Both clocks use private cooldown rows and therefore
survive a process restart, unlike the original in-memory attempt timers.

Check activity under the player lock. Clear a site reference only when the referenced site is absent,
belongs to someone else or is in another zone. A valid site takes precedence over an expedition in progress.
The caller must preserve a cleared reference on later refusals.
