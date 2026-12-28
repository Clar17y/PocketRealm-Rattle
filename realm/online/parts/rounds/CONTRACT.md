# World events, world bosses and guild expeditions

## Requests and clocks

All 31 method and route pairs require sign-in. Eight require administrator access.
Eleven check the season if the claim is present and nonempty.
By default, only valid boss detail and signup requests can advance a round.
With browser push, boss list, detail and signup first run due boss jobs, even for invalid boss IDs.
The event list does this when the scheduler is due. Expedition detail and a guild member's active
list first run due expedition jobs, including other guilds. Each job rechecks its deadline under lock.
Expedition history checks guild membership before pagination.
It counts terminal runs and reads one page of summaries in the same snapshot. Room data and logs stay
in the database. Scheduler status counts open deadlines as pending timers. The database is the only
timer list, so there is no separate key list or drift.

The board scheduler `schedule_rounds` scans due IDs once per kind and submits independent jobs with
`boss/ID` or `run/ID` keys. Each process keeps at most one open job per ID. A busy root is skipped for
that scan. A terminal failure logs the public ID once and delays that ID for 5, 10, 20, 40, 80, 160,
then 300 seconds until success or disappearance. A restart rediscovers work from the database.

After any due jobs a guild page considers only its own active or specified expedition. Reads start in a snapshot and
retry as writes when there is work to do. Each writer locks encounter or expedition rows before discovering
players, then locks players and banks. It rechecks status, deadline and membership. A roster change
outside the locks requires a new plan. Boss credits go through `settle_all`.
Expeditions use `settle_expeditions` to increment XP without applying the level curve. A receipt covers the
entire change, including rewards, and the board delivers messages after commit.

* A page that waits three seconds for rows somebody else keeps shows what is saved: the event list, the detail of a boss
  and both pages of an expedition. The next visitor or the clock catches up. Pages of one boss wait for each other. So
  if several people open it at once, the later ones can reach the limit of the queue and get 503 `BUSY`.
* The event clock and list actions themselves never play rounds. Failed list catch-up rolls back before retrying the
  list alone. If the event slot is busy, the list skips catch-up. Zone and detail reads, template and active lists,
  manual spawn and cancellation, boss spawn and scheduler status are also available. Spawn and cancel
  share the scheduler slot. Eligibility and limits are in the events contract.
* The background event clock reconciles expired Champion flags at startup and hourly. A null expiry
  leaves the flag set but gives no Champion bonus on boss loot. A failed transaction leaves the sweep
  deadline unchanged for the next tick.
* A new boss signup costs 200 turns. Changing automatic renewal on an existing signup is free.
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
  If the database refuses a renewal, only that signup and its debit are undone. Other survivors still renew.
  All renewals share a savepoint. After a refusal the server repeats them with one savepoint each,
  so the log names such a refusal twice.
  A fighter whose turn bank has an impossible value stays out of the next round, without a line in the log.
  Each guild earns 10 XP per round for one or more fighters.
* Game administrators see private boss fields. Encounter detail also shows them to anyone who joined
  that encounter. A round page checks participation in that round alone. Other viewers see numbered
  aliases for participant and player IDs and zero private counters. Encounter detail still shows
  participant usernames. The round page omits them.
  Detail and history return only the caller's rewards.
  A malformed effect, summary or reward invalidates its whole column. The host gets one warning per bad
  column read, without its values. Null columns need no warning. Missing effects become an empty list,
  and missing summaries or rewards become null. A round preserves valid effects and appends to valid
  summaries, starting a new list if necessary. Effects do not change damage.
  A wipe retains the weakened boss and applies defeat without moving players home. A kill closes the event.
  Contributors receive skill XP and any available trophies. The server rolls for drops and, if the boss
  has a family, a new recipe. It checks for achievements.
  A permanent database refusal of a chat announcement leaves the round and its rewards intact.
  World and zone lines can succeed independently.
* Expedition launch checks treasury under the guild lock. Admission, targets, recovery, early start,
  abandonment, bot fill, cooldown reset, shop purchases and gear grants are atomic. Active and detail
  reads can close recruitment or play due rounds.
  An empty or unknown expedition status appears as `failed`. Reading it does not change the stored status.
* `force-round` plays at most one round. `auto-resolve` clears at most one room.
  A refused order keeps the deadline. If the current room, its list of enemies or the theme is
  missing or unrecognized, the clock or a page closes the run as failed when it is due. This clears
  the fight cache and bots without charging players a weekly cooldown.
  After the guards pass, `orders.rt` records the local step count for the run. A round, a start, failed
  recruitment or abandonment counts as a step, including work by the clock. If a commit is still pending
  when the order holds the run and its members, the order waits up to a second for the result.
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
* Each room caches stats for up to two hours. Timed and forced rounds reload plans and potions.
  `auto-resolve` uses one plan and one supply of potions per fighter for the whole room.
  The cache uses `rattle.expedition_fights`. A miss reloads stats from player rows.
  When the party has a survivor and the last room starts with no living enemies, the server awards completion immediately.
  The original counts a round, saves a summary and initializes skill points in that case.
  Clearing a room, wiping or abandoning drops the cache. Automatic resolution runs up to 100 rounds.
  The response keeps full precision, while stored round logs use 16 significant digits. Clearing awards
  loot and tokens, then rests the party or archives completion. A wipe reopens recruitment until the
  third attempt. Two or more earlier wipes always make the next wipe final. The recorded count
  stops at the largest signed 32-bit integer. All terminal runs remove bots and start the guild delay.
  Completion, a final wipe and abandonment also set the weekly player cooldown for that tier.
  Failed recruitment skips it.

## Browser messages

An administrative spawn broadcasts the boss and zone. A kill notifies each distinct contributor,
including earlier rounds and zero damage. A failed chat announcement leaves the notification intact.
Launch invites the guild. Victory and the final wipe notify the party including knocked-out members.
Other room changes, abandonment and failed recruitment are silent.

## Boundaries and known differences

With the bot key set, an administrative boss spawn notifies linked subscribers. A kill notifies each contributor
once across rounds. Expedition recruitment reaches all guild members. Victory and the final wipe reach the party.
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
* If only the theme of a due run is unknown, the run ends as failed although a member may still stand. A forced
  or automatic round before that gets 500 `NO_THEMES`. The original plays on with the enemies stored in the room
  and needs the theme only after a defeat. Our fight rules know the enemies of four themes and no others.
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
* A boss round with a number above 2,147,483,647 is missing like any other, with 404 `NOT_FOUND`. The original answers
  500, because the number doesn't fit into its column.
* Both combat kernels accept at most 1,037 current HP on entry, so the server caps the loaded value even
  when gear raises maximum HP further. The original loads stored HP directly. During `auto-resolve`,
  healing can carry more than 1,037 HP into a later round.
* An enemy that dies from its own wound keeps the former number of rounds of that wound in the saved room. The original
  saves one round less. Nobody reads the effects of a dead enemy.
* The combat-site interruption and abandonment cases in the mixed suites belong to battle.

## Evidence

The vacancies specification describes the remaining places in a round by natural subtraction.
The kernels check combat limits and specify individual calculations. The adapters exercise recorded seeds,
including a boss kill, a wipe, a forced expedition round and five room clears. The database trial
`rounds.py` checks the transaction boundaries separately, including contention and lost commits.
Its trials `twice`, `behind_clock`, `behind_page`, `during` and `signup_twice` hold the first order back
until the second one waits, and count rounds, rooms and turns. `beside` shows a harmless command in front.
In `undone_auto`, `undone_force` and `signup_undone` the first order has done its work when the database refuses
its last lock, and the second one finds everything as it was. In `signup_lost` nobody hears how the first COMMIT
ended, once with a place saved and once without.
SQL, network delivery and comparison with the original are runtime checks.
