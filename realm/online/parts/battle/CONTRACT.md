# Battle

All writes run with the actor and turn bank held. Database faults abort the action.
Refusals that keep cleanup, allocation or lockout changes are marked for commit.
Live messages leave with the action. What an action owes to the guild is settled once, as the last step of `run`.
A refusal and a lost fight owe nothing. A cleared room counts its victims for the contracts without a point for the guild.

Wrong fields of a fight or a practice fight count after the activity: inside a site or an expedition the player hears
about that, and the lock on a site that is gone or lies in another zone is cleared. The list of sites is a plain read.
It becomes a write only when a monster has left meanwhile.

## Fights

Open combat checks activity, recovery, encumbrance, HP, location and opponent before play.
Read the zone, family, mob, events, equipment and plan in the transaction. Resolve through
tactics and render its journal without drawing more words. Charge 50 turns before settlement.
Settle potion use, wear, resources, loot, XP, sightings, quest progress, achievements and history.
After defeat use the escape result for remaining health, gold and recovery. The original
deducts gold and applies normal wear and potion consumption without dropping carried gear.
Returning enemies start with regenerated HP and keep their stored maximum in the response and log.
The kernel takes no wounded enemy with more than 787 HP, so more in a stored wound counts as 787. The original keeps it.
Only the strongest enemies of the expeditions have more. They and the others of their kind stand in the table for one zone,
where a player who knows their ID can fight them. A fresh one has all its health.
Victory deletes the original wound using the stored HP as the guard. A fresh injury uses
the new prefix. The history list, individual log and exploration fights belong to their player.
A page of the history whose first row has a number above 64 bits is empty. The original answers 500.
The stored history keeps 16 significant digits of a number, as the original's database driver does.
The answer has them all.

## Rooms

List sites after decay. Each filter keeps the first occurrence of each ID, then sorts by name.
The filters and the list have a query each. Sites of the same moment come in the order in which PostgreSQL finds them.
Decay and the room preview keep slot order. The next enemy and the party entering combat use role order
(ordinary, elite, mini-boss), then slot. A target still names its original slot. After a chest grant the
locked site is deleted by player and site ID, even if decay changed its occupants.
Starting manual play resumes a stored room or snapshots its party,
equipment, guild combat bonuses, pools and supplies. Snapshot mob HP and XP from the same
prefix, event and role calculation as the preview. Refresh the template at each round. A private snapshot expires
after 84 hours. Only a terminal round charges turns. Automatic play first discards manual state.
Two rounds ordered together are played one after the other, because the orders of a player wait for each other.
The original starts both from the same stored state and keeps the later result.
Both paths use siteplay. Manual defeat leaves kills unrecorded. Automatic defeat records fallen
enemies. A clear grants XP for newly defeated slots and either advances or grants a chest.

Two simultaneous orders for a site pay once. The original can pay twice. In the recording `recovery`, `resolve-twice`,
it answers the first order with 500 and settles the second. Here either order can win. An automatic order
admitted while another automatic order or a manual round for that player and site is pending waits on the board.
It sees a deleted site as missing (404) or a surviving site as unavailable (409), even when the manual round
settled nothing. The refused order pays nothing. A later order can proceed. This overlap check is local to the single server
and does not deduplicate requests made after a previous response was lost. An absent manual
session clears the lockout. A terminal refusal can remove the session without paying for a room.
A session can outlive its player. Then a room answers 404 here, because the site is gone too, and leaving a site does nothing.
The original answers 500 to both, because it can't write the lock into the missing row.

The original gives up with 409 `TURN_STATE_CHANGED` when somebody else changes the turn bank at each of its
attempts to settle the last round. Here the bank is held, so the other one waits and the room is settled
(recording `rooms`, `concurrent-round-3` and `concurrent-check`).

## Plans and practice

The first template is active. Check the limit before validating each slot and its alternative.
A place above 2147483647 is refused last, with 400 `INVALID_INPUT`. The original fails to write it and answers 500.
An action named like something that every JavaScript object has, such as `constructor`, is unknown here. The original takes
it for a locked one. Both answer 400, with `UNKNOWN_ACTION` here and `ACTION_UNAVAILABLE` there.
Replacement edits delete old slots together. A player can only edit or activate their own plans
and cannot delete their active plan. Without a plan use a light attack.

Town training checks cooldown and bestiary first. At zero HP it returns 400 `NO_HP` without starting a cooldown.
The original lets the player act at zero HP, which the combat kernel cannot do.
With positive HP training plays the current plan without carried potions or guild
bonuses, then sets a 60 second cooldown. It never pays turns, grants XP or persists wounds.

## Integration and limits

The waiting time after a practice fight is a row in `rattle.cooldowns`, which the application installs. The application also
checks `rattle.room_fights` at startup. The public schema stays unchanged.
Room play accepts the catalog of siteplay, at most five living enemies at entry. They belong to one family, but not always
to one zone: the administrator's desk fills a site with the whole family, and each monster fights with the values of its own zone. Gear, effects
and consumables must be representable by the kernel. A custom mob absent from the roster cannot
be played. The log of a room names the shortage behind an exhausted action and what a potion without healing does.
In ordinary combat the defence scroll is applied
after the guild bonus rounds. The kernel shares one multiplier for physical and magical defence. While
a scroll raises armour this can also raise magical defence, unlike the original. Practice has no scrolls.

In interruptions the fixture puts an invalid list in Redis. Room sessions here use PostgreSQL.
The first start can allocate skills, the round can advance and the next start resumes that round.

In rechecks, abandon-in-progress starts auto-resolution before abandonment. Holding the player
through settlement lets the first command finish and pay once. In the recording the concurrent
abandonment lands between site reads and resolution returns 409.
