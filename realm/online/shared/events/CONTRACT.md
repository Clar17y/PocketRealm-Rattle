# Active events, scheduler and activity exclusions

Read active events newest first in one zone, in the global scope, or across all scopes.
Apply zone multipliers before global ones, clamping each reduction factor at 0.1. A family match takes
precedence over a resource match when both contexts exist. Filter badges independently by entity type.

`noticed` and `all_noticed` add the effects that only one player has, because of a choice on the [road](../../ROADS.md). They
multiply like one more event of the zone. Whoever acts for a player asks these two. The scheduler, its limits and the pages
for administrators ask `active` and `all_active`, which never see such an effect. Without the table `player_zone_effects`, or
without the right to read it, there are none, and then `noticed` takes no second statement.

Spawning enforces per-zone cap (2), global ambient cap (4, excluding bosses) and per-zone effect-type
uniqueness within the caller's transaction. Add the duration to the clock before dropping fractional
milliseconds from the end time. At or after `expires_at`, mark active events and their
`waiting` or `in_progress` boss encounters as `expired`. Try to announce expiry worldwide.
After a local SQL refusal, keep the event change and try the other lines. Timeouts and
conflicts affect the whole attempt.
On a standalone server this includes keeping expiry when a chat insert returns 25001.
The announcement finishes the `optional_step` savepoint opened by `Tx::aside` in that case.
Send zone messages only for zoned events. Save messages in `chat_messages` before adding them to `Done.live`.
Cancelling an event expires it at `tx.now` and cancels any active boss encounter.

In production, `check_and_spawn` runs expiry and an empty hook before the minute check.
Boss rounds run separately. When due, the scheduler checks the 12-hour boss cooldown before the
30-minute ambient delay. World and zone rolls are equally likely.
Scheduled and administrative writers acquire `Root::Slot(SPAWN_SLOT)`. Explorations already hold a player, so they only
try the same transaction slot for pending expiry, a due clock or a rolled discovery. A busy slot skips that
operation without changing events, messages or clocks. The winner rechecks expiry, the minute gate and
spawn limits as applicable under the slot. A player-discovered boss bypasses ambient caps but still requires
no active encounter. New scheduler attempts run at most once per minute. Choosing a boss zone consumes the
12-hour attempt even when that zone has no boss. Both clocks use private cooldown rows and therefore
survive a process restart, unlike the original in-memory attempt timers.

With browser push, the event list checks the scheduler deadline before requesting due boss jobs.
A scheduler pass without a new boss requests a scan after commit. This also covers login,
refresh and exploration, including a saved refusal to spend turns. A boss that dies in that scan
can free a place for the next scheduler pass. The original can use it in the same pass.
With push enabled, a scheduled boss adds one browser announcement to the committed batch.
Scheduled world and zone events use chat only.
Player discovery uses a separate path and never adds one.

In a shared world `spawn` and `create_boss_encounter` ask for a strict transaction (`Tx::strict`), as the original does for its
events. So its limits and the new event of another server cannot both slip through. Whoever comes second starts again and
finds the place taken. The original looks for an active boss outside its transaction, so two bosses can still appear at once.

Check activity under the player lock. Clear a site reference only when the referenced site is absent,
belongs to someone else or is in another zone. A valid site takes precedence over an expedition in progress.
The caller must preserve a cleared reference on later refusals.
