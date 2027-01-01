# World events, world bosses, guild expeditions and raids for one player

## Requests and clocks

All 35 method and route pairs require sign-in. Eight require administrator access.
Fourteen check the season if the claim is present and nonempty.
Without push, only boss detail and signup requests with valid fields can advance their own
boss on demand. Signup can still fail afterwards.
With browser push, boss list, detail and signup first run due boss jobs, even for invalid boss IDs.
The event list does this when the scheduler is due. With push, expedition detail and a
guild member's active list first run due jobs across guilds. Without it they check only
their guild. Each job rechecks its deadline under lock.
Expedition history checks guild membership before pagination.
It counts terminal runs and reads one page of summaries in the same snapshot. Room data and logs stay
in the database. Scheduler status counts open deadlines as pending timers. The database is the only
timer list, so there is no separate key list or drift.

The board scheduler `schedule_rounds` scans due IDs once per kind and submits independent jobs with
`boss/ID` or `run/ID` keys. Each process schedules at most one background job per ID.
Pages can queue other jobs. The scan skips a locked boss or run. After each failure the scheduler waits 5, 10, 20, 40, 80, 160, then 300 seconds
per ID until success or disappearance. With error logging on, each failure appears once, with `invalid`
for unsafe IDs. A restart rediscovers work from the database.

After any due jobs a guild page considers only its own active or specified expedition. Reads start in a snapshot and
retry as writes when there is work to do. For an existing fight the worker locks the boss or run before
finding and locking players and banks. Launch and shop purchases skip the fight lock. Due jobs recheck
status and deadline. Forced play checks authority and the observed fight state. A roster change
outside the locks requires a new plan. Boss credits go through `settle_all`.
Expeditions use `settle_expeditions` to increment XP without applying the level curve. A receipt covers the
entire change, including rewards, and the board delivers messages after commit.

* A page that waits three seconds for rows somebody else keeps shows what is saved: the event list, the detail of a boss
  and both pages of an expedition. The next visitor or the clock catches up. Round pages
  use a snapshot. Signup and clock jobs share a queue with the boss detail page. So
  if several people open it at once, the later ones can reach the limit of the queue and get 503 `BUSY`.
* The event clock and list actions themselves never play rounds. Failed list catch-up rolls back before retrying the
  list alone. If the event slot is busy, the list skips catch-up. Zone and detail reads, template and active lists,
  manual spawn and cancellation, boss spawn and scheduler status are also available. Spawn and cancel
  share the scheduler slot. Eligibility and limits are in the events contract.
* The background event clock reconciles expired Champion flags at startup and hourly. A null expiry
  leaves the flag set but gives no Champion bonus on boss loot. A failed transaction leaves the sweep
  deadline unchanged for the next tick.
* A new boss signup costs what the [shared numbers](../../NUMBERS.md#what-actions-cost) say. An automatic one costs what they say
  when the round before it is resolved. Changing automatic renewal on an existing signup is free.
  After the zone check, a recovering player gets 400 `IS_RECOVERING`. Losing all HP in a round
  need not start recovery. The next check returns 410 `ENCOUNTER_ENDED` for a defeated or expired boss.
  A single signup targets the next open round, even after a wait.
  The original chooses the round after resolving due fights and checking zone and recovery.
  Each process tracks signups by boss and player. If it records a signup while a manual repeat waits,
  the repeat reuses the latest place in that or a later round for free, even if the round has ended.
  A rollback leaves no record. If the commit result is unknown, the repeat still looks for the place.
  A repeat on another process can pay for the next round.
  A signup with automatic renewal targets the next open round.
  The server refuses a 65th fighter with 409 `ROUND_FULL` before charging turns. An empty round stays open.
  While the fight continues, survivors with automatic renewal and enough turns join the next round.
  All renewals share a savepoint. A local SQL refusal rolls back the batch. The server retries each renewal
  in its own savepoint. A second local refusal cancels only that signup and debit. With error logging on,
  the first refusal appears twice if it recurs. Conflicts and lost connections affect the whole attempt.
  A fighter whose turn bank has an impossible value stays out of the next round, without a line in the log.
  Each guild earns 10 XP per round for one or more fighters.
* Game administrators see private boss fields. Encounter detail also shows them to anyone who joined
  that encounter. A round page checks participation in that round alone. Other viewers see numbered
  aliases for participant and player IDs and zero private counters. Encounter detail still shows
  participant usernames. The round page omits them.
  Detail and history return only the caller's rewards.
  A malformed effect, summary or reward invalidates its whole column. With warnings
  enabled, the host gets one warning per bad column read, without its values. Null columns
  need no warning. Missing effects become an empty list,
  and missing summaries or rewards become null. A round preserves valid effects and appends to valid
  summaries, starting a new list if necessary. Effects do not change damage.
  A wipe retains the weakened boss and applies defeat without moving players home. A kill closes the event.
  Contributors receive skill XP and any available trophies. The server rolls for drops and, if the boss
  has a family, a new recipe. It checks for achievements.
  A permanent database refusal of a chat announcement leaves the round and its rewards intact.
  World and zone lines can succeed independently.
* Expedition launch checks treasury under the guild lock. Admission, targets, recovery, early start,
  abandonment, bot fill, cooldown reset, shop purchases and gear grants are atomic. Active and detail
  reads can close recruitment or play due rounds. The level for a signup is a
  [shared number](../../shared/numbers/CONTRACT.md), and bots come five levels above it with the health that 20 points of Vitality give there.
  An empty or unknown expedition status appears as `failed`. Reading it does not change the stored status.
* The shop sells [fifteen items](../../REPAIRS.md#the-raid-shop-sells-its-fifteen-items) with the bonuses of their rows.
* Worn pieces of a [raid set](../../NUMBERS.md#bonuses-of-a-raid-set) give their bonuses here and in no other fight.
  They are counted together with the stats of a room and kept with them. A sign-up counts them for the health alone.
  A round and a return from a knock-out store the maximum health that they used, and nobody begins a round with more.
  In the original the maximum of the sign-up stays. There a heal for a member with more health than that takes the surplus
  away, and the log counts it as a loss.
* Templates react to what raid monsters and world bosses announce, and in a raid they choose whom they hit ([announced attacks](../../ANNOUNCED.md)).
  The monsters themselves stay as they are, and no block costs them a move. With the two tables a warning in the log of a raid says what
  kind of attack comes. It says how hard it strikes only if the party has one member, because everybody reads the same log.
  `boss_resolve.rt` chooses the move before `bossfight` plays the round. Nobody drinks or keeps an effect there.
* A launch and a wipe make the rooms with the monsters that the [rows](../../NUMBERS.md#monsters-of-a-raid) describe
  at that moment. A round is fought with the numbers in its room.
* `force-round` plays at most one round. `auto-resolve` clears at most one room.
  A refused order keeps the deadline. A due fight fails if the room or its enemy array is missing or the theme is unknown.
  An unknown room type counts as ordinary. An unknown living enemy leaves the fight due for retry.
  On failure the clock or page clears the fight cache and bots without charging players a weekly cooldown.
  After the guards pass, `orders.rt` records the local step count for the run. A round, a start, failed
  recruitment or abandonment counts as a step, including work by the clock. With the run and
  members locked, the order polls a pending commit up to 500 times, sleeping 2 ms between checks.
  A rollback cancels the step. An unknown result counts as a step.
  The server checks for a missing run (404) or insufficient permissions (403) first.
  If a local step intervenes, `auto-resolve` returns 409 `CONCURRENT_MODIFICATION`.
  In that case `force-round` reports progress. Other commands and refused orders overtake nobody.
* Another process can change the room before the worker first reads the run. Before locking it, the worker
  remembers a missing or inactive run across retries. For an active run it compares the initial wipe count,
  room and round with the locked row. If the first read shows a room under way, `auto-resolve` refuses
  even if the next room opens during the wait.
  The original checks activity on the first read for `force-round` and on a later read for `auto-resolve`.
  Inactivity then gives 400 `NOT_ACTIVE`. Both read the round after checking permissions.
* Cooldown reset locks the guild's completed and failed expeditions before the administrator and
  guild, without locking former parties. A different set under the guild lock requires a new plan.
  Bot fill locks recruiting expeditions and their parties.
* Each room caches stats for up to two hours, with what the [attributes](../../NUMBERS.md#what-attributes-give) add to them. What a dodge
  leaves of a sure blow is the number of each round. Timed and forced rounds reload plans and potions.
  `auto-resolve` uses one plan and one supply of potions per fighter for the whole room.
  A potion restores its stored amount. One with an amount that the rules don't know stays in the bag.
  The rules report no health potion that heals nothing. After one, the log of the same room can give the name of another
  health potion with the same amount. No world of the original's seed has two such names.
  The cache uses `rattle.expedition_fights`. A miss reloads stats from player rows.
  When the party has a survivor and the last room starts with no living enemies, the server awards completion immediately.
  Only the original's automatic play counts a round, saves an empty log and creates missing skill allocations.
  Timed and forced rounds clear the room before preparing fighters.
  Clearing a room, wiping or abandoning drops the cache. Automatic resolution runs up to 100 rounds.
  The response keeps full precision, while stored round logs use 16 significant digits.
  Clearing pays room tokens and loot before rest or completion. Completion tokens follow
  the archive update, then any automatic bonus. A wipe reopens recruitment until the
  third attempt. Two or more earlier wipes always make the next wipe final. The recorded count
  stops at the largest signed 32-bit integer. All terminal runs remove bots and start the guild delay.
  Completion, a final wipe and abandonment also set the weekly player cooldown for that tier.
  Failed recruitment skips it.

## A shared world

With `SHARED_WORLD=1` other servers play on the same tables, among them the original. The rules are in [SHARED.md](../../SHARED.md).

* Only the clock's job plays the round of a boss. It takes `boss_resolve:ID` before its first statement and gives it back
  after its last one. The page of a boss and a signup run the due jobs first, as every boss page does with browser push.
  If another server has the lock or Redis is away, the job ends without a statement and the next tick tries again.
  Clock and pages together ask for a refused lock at most once in 0.9 seconds. If the outcome of a COMMIT stays
  unknown, the lock stays until its 30 seconds are over. An action ends within 15.
* A signup asks once whether somebody holds the lock. If so, or if the check fails, a new seat on an active boss
  with no deadline or at most a minute to go gets 409 `ROUND_STARTED` at no cost. A saved seat can still change
  automatic signup. An original can take the lock after a successful check and miss the new fighter.
* On a kill we try to lock the event without waiting. If expiry holds it we give up the whole attempt and try again.
  Otherwise an original expiring the event could wait for the boss while we wait for the event.
* A raid has no lock. Its round is saved only while the run is in progress, at the round number that it began with, and has a
  deadline. Automatic play needs no deadline, because an original that begins the same room removes it first and gives up later.
  A forced round does nothing without a deadline. At that moment an original pays for the room.
* The clock leaves a due raid alone for two seconds, because the timer of an original starts at the deadline.
* Every room of a raid begins at round 0, and an original reads the run without a lock. Its claim for automatic play or its
  round can therefore come after this server has cleared that room. It would take the next room for the old one, and the guild
  would be paid for a room that nobody has fought. So the next room is saved with a round number that nobody has ever seen in the
  old one, the last saved number plus one. During rest the deadline is null so an original cannot save a forced round
  from this temporary number. The real deadline in milliseconds waits in the room snapshot under `rattleDeadline`.
  Half a second after commit we try to restore it and round 0 together before answering. If the connection fails or
  the server stops, the next Rattle clock, page or order that locks this run can finish the rest on its own connection.
  A worker finding the marker waits half a second in case the room has just opened. Only the matching room, temporary
  number and saved deadline can be restored. A null deadline left by an original has no marker and stays untouched.
  An original that needs more than half a second to claim the old room can still take the wrong room.
* Every server keeps the stats of a room for itself: this one in `rattle.expedition_fights`, an original in Redis under
  `expedition:RUN:room:ROOM:player:PLAYER:combat`. Whenever this server drops its own, it deletes those of the whole party for
  that room too, after the COMMIT. The first round of a room does the same for its fighters, because a server that stopped after its
  COMMIT can have left the keys of an earlier attempt. An original does not drop ours. So our rows name the attempt, which is the number of wipes, and
  count only for that one. If a server goes on with a room that another one began, it reads the fighters anew. Clothes that were
  changed within the room then count there at once.
* Events and bosses that appear use a strict transaction, see the contract of the events.
* An original can also fight with unsupported mobs and over 64 fighters. Here such a round fails and the clock tries again
  after 5 to 300 seconds. In between the lock is free for the original.

`trial/beside.py` plays these cases with a small Redis and with the statements of another server.

## Browser messages

An administrative spawn broadcasts the boss and zone. A kill notifies each distinct contributor,
including earlier rounds and zero damage. A failed chat announcement leaves the notification intact.
Launch invites the guild. Victory and the final wipe notify the party including knocked-out members.
Other room changes, abandonment and failed recruitment are silent.

## Boundaries and known differences

With the bot key set, an administrative boss spawn notifies linked subscribers. A kill notifies each contributor
once across rounds. Launch invites linked guild members who opted in. Reopening
recruitment sends no invitation. Victory and the final wipe reach the party.
An intermediate wipe, failed recruitment and abandonment send no Discord notice. The news service checks each preference.

* The 64-player capacity is intentional. Administrative boss spawns require one of the two combat
  templates supported by `bossfight`, Alpha Wolf or Ancient Spirit. An unsupported mob receives 400
  `INVALID_BOSS` instead of creating an encounter that cannot be resolved.
* Before taking over an existing database, run `./online check`. It reports unsupported bosses by encounter ID
  and boss rounds with over 64 signups by encounter ID and round number. It lists expeditions by ID if they
  have over 64 members or a missing or unknown theme. Oversized rosters can stall the affected fight.
  An open boss can also prevent the next scheduled boss from spawning. Have an administrator cancel the
  boss event or a guild officer abandon the expedition. Cancellation frees the slot but the check also examines history,
  so correct the reported rows on a copy and repeat the check before switching servers.
* An unknown theme fails a due fight even with survivors. It does not stop a recruited party from
  starting. Before the deadline, a forced or automatic round that reaches the theme check gets 500
  `NO_THEMES`. The original plays the stored enemies without summons and needs the missing theme to
  reopen recruitment after a wipe. Our fight rules know the enemies of four themes and no others.
* The application checks zone membership asynchronously. On a boss kill private achievements and
  world chat can reach the client before earlier zone messages. This changes delivery order and the
  comparison's mapping of chat IDs in messages and activity rows. The server queues contributor achievements
  and any zone messages for them before the defeat announcements. Guild achievements can follow those announcements.
  Players who have left the zone receive the world announcement but no Boss Hunter or defeat lines from the zone.
* Both servers resolve boss rounds in database order. Row order can change who gets each draw or drop.
  The highest positive damage total wins kill credit. Row order breaks ties.
* The expedition log uses action names such as `Fire Bolt`. The original looks up player action names in
  the first fighter's definitions. These include actions in that fighter's plan even without an unlock.
  If the definition is missing, the original displays `fire_bolt` as `fire bolt`.
* A boss round with a number above 2,147,483,647 is missing like any other, with 404 `NOT_FOUND`.
  Commit 73026c2c reports a failure in the original above that limit. Unhandled query errors give 500.
* The rules of a boss fight accept at most 1,037 current HP on entry, so the server caps the loaded value even
  when gear raises maximum HP further. The original loads stored HP directly. The rules of a raid accept a million, more than gear and sets can give.
* An enemy that dies from its own wound keeps the former number of rounds of that wound in the saved
  room. The original subtracts one round per tick from existing wounds. In automatic play it can
  subtract several rounds or omit a new wound on a dead enemy. Nobody reads the effects of a dead enemy.
* The combat-site interruption and abandonment cases in the mixed suites belong to battle.

## Evidence

The vacancies specification describes the remaining places in a round by natural subtraction.
The kernels check combat limits and specify individual calculations. The adapters exercise recorded seeds,
including a boss kill, a wipe, a forced expedition round and five room clears. The database trial
`rounds.py` checks the transaction boundaries separately, including contention and lost commits.
Its trials `twice`, `behind_clock`, `behind_page`, `during` and `signup_twice` overlap requests with other
orders, pages or the clock and check rounds, rooms and turn costs. `beside` shows a harmless command in front.
In `undone_auto`, `undone_force` and `signup_undone` the first order has done its work when the database refuses
its last lock, and the second one finds everything as it was. In `signup_lost` nobody hears how the first COMMIT
ended, once with a place saved and once without.
`raid_sets.py` fights raids in the armour of the raid shop with percentages of its own. A whole raid in such armour comes
from [a later version of the original](../../../../online/reference/later/README.md), and this server plays it without a difference.
SQL, network delivery and comparison with the original are runtime checks.
