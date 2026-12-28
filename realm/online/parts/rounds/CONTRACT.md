# World events, world bosses and guild expeditions

## Requests and clocks

This part handles 31 method and route pairs. The application authenticates the caller, checks the season
and guards administrator actions. Only a valid boss detail or signup targets a specific fight.
The active boss list and invalid IDs do not advance a round. Expedition history checks guild membership before pagination.
It counts terminal runs and reads one page of summaries in the same snapshot. Room data and logs stay
in the database. Scheduler status counts open deadlines as pending timers. The database is the only
timer list, so there is no separate key list or drift.

The board scheduler `schedule_rounds` scans due IDs once per kind and submits independent jobs with
`boss/ID` or `run/ID` keys. Each process keeps at most one open job per ID. A busy root is skipped for
that scan. A terminal failure logs the public ID once and delays that ID for 5, 10, 20, 40, 80, 160,
then 300 seconds until success or disappearance. A restart rediscovers work from the database.

A guild page considers only its own active or specified expedition. Reads start in a snapshot and
retry as writes when there is work to do. Each writer locks encounter or expedition rows before discovering
players, then locks players and banks. It rechecks status, deadline and membership. A roster change
outside the locks requires a new plan. Boss credits go through `settle_all`.
Expeditions use `settle_expeditions` to increment XP without applying the level curve. A receipt covers the
entire change, including rewards, and the board delivers messages after commit.

* A page that waits three seconds for rows somebody else keeps shows what is saved: the event list, the detail of a boss
  and both pages of an expedition. The next visitor or the clock catches up. Pages of one boss wait for each other. So
  if several people open it at once, the later ones can reach the limit of the queue and get 503 `BUSY`.
* The event clock and list never play rounds. Failed list catch-up rolls back before retrying the
  list alone. A busy event slot lets the list proceed without catch-up. Zone and detail reads, template and active lists,
  manual spawn and cancellation, boss spawn and scheduler status are also available. Spawn and cancel
  share the scheduler slot. Eligibility and limits are in the events contract.
* The background event clock reconciles expired Champion flags at startup and hourly. A null expiry
  stays active. A failed transaction leaves the sweep deadline unchanged for the next tick.
* Boss signup costs 200 turns. Updating a signup changes its automatic renewal preference without a
  second debit. A second click that came before the first one had ended keeps the place of the first one, new or
  paid for earlier, and pays nothing, even if the round was played meanwhile, because the original takes the round
  on arrival. If that round knocked the player out or ended the fight, it gets 400 `IS_RECOVERING` or 410
  `ENCOUNTER_ENDED`. One that asks for automatic renewal goes on to the next round, as the renewal would. A click
  after the end of the first one is a signup for the next open round. If the first one failed, the second one
  signs up like any other. If the end of the first one is unknown, the second one looks for its place in that
  round. A single click that waits for somebody else while the round is played signs up for the next one.
  A new 65th fighter receives 409 `ROUND_FULL` before any
  debit. A round without signups stays open. A living automatic participant with sufficient turns can join
  the next round while the fight continues. Each represented guild receives 10 XP per round, once even with
  multiple fighters.
* Boss views show private fields to participants and database administrators. Other viewers see
  numbered aliases and zero private counters. Detail and history return only the caller's rewards.
  A wipe retains the weakened boss and applies defeat without moving players home. A kill closes the
  event and awards ordinary drops, trophies, skill XP, recipes and achievements to contributors.
* Expedition launch checks treasury under the guild lock. Admission, targets, recovery, early start,
  abandonment, bot fill, cooldown reset, shop purchases and gear grants are atomic. Active and detail
  reads can close recruitment or play due rounds.
* One force-round plays at most one round and one auto-resolve clears at most one room, the one that was
  open when the server admitted the order after its guards. `orders.rt` counts every saved step of a run: a round,
  a start, the end of recruitment and an abandonment, by whomever, also by the clock. The COMMIT of a step can
  be under way when an order comes. The order asks about it when it holds the run with all its members, and waits
  up to a second for the end. A step that was rolled back counts for nobody. One whose end stays unknown counts,
  because it can be saved. After a step between admission and turn auto-resolve returns 409
  `CONCURRENT_MODIFICATION` and force-round reports the progress. Only a missing run (404) and a missing
  right (403) come before that. Other commands and refused orders overtake nobody. The original compares
  with what it read on arrival, where a run that was not active yet gets 400 `NOT_ACTIVE`.
* This count belongs to one process. A step of another one is only seen after the order has left the board:
  it remembers a missing or inactive run, or its wipe count, room and round, before waiting for the lock and
  across retries. A room already under way refuses auto-resolve even if the next room opens during the wait.
* Cooldown reset locks the guild's completed and failed expeditions before the administrator and
  guild, without locking former parties. A different set under the guild lock requires a new plan.
  Bot fill locks recruiting expeditions and their parties.
* Each room fixes combat stats for up to two hours. Plans and potions refresh every turn. The private
  table `rattle.expedition_fights` stores stats across requests. A cache miss reloads from player rows.
  Clearing a room, wiping or abandoning drops the cache. Automatic resolution runs up to 100 rounds.
  The response keeps full precision, while stored round logs use 16 significant digits. Clearing awards
  loot and tokens, then rests the party or archives completion. A wipe reopens recruitment until the
  third attempt. Terminal attempts set cooldowns and remove bots.

## Boundaries and known differences

* The 64-player capacity is intentional. Administrative boss spawns require one of the two combat
  templates supported by `bossfight`, Alpha Wolf or Ancient Spirit. An unsupported mob receives 400
  `INVALID_BOSS` instead of creating an encounter that cannot be resolved.
* Before taking over an existing database, run `./online check`. The original can leave a boss
  with another creature, more than 64 signups in one boss round, or an expedition without a theme.
  The check reports the encounter, encounter and round, or expedition ID respectively. It also
  reports unknown themes. These rows can stall the affected fight. An open boss can also prevent
  the next scheduled boss from spawning. Have an administrator cancel the boss event or a guild
  officer abandon the expedition. Cancellation frees the slot but the check also examines history,
  so correct the reported rows on a copy and repeat the check before switching servers.
* The application checks zone membership asynchronously. On a boss kill private achievements and
  world chat can reach the client before earlier zone messages. This changes delivery order and the
  comparison's mapping of chat IDs in messages and activity rows. The part queues each achievement and
  its zone message before the world and zone defeat announcements.
* The fighters of a boss round act in the order in which the database gives their rows, as in the original. Nobody asks for
  an order, so the draws, the loot and the last blow can go to another fighter than there.
* The log of an expedition writes the name of every action, such as Fire Bolt. The original takes all names from the actions
  of the first fighter. One that he has not learned appears there as its key, `fire bolt`.
* A boss round with a number above 2,147,483,647 is missing like any other, with 404 `NOT_FOUND`. The original answers 500,
  because the number doesn't fit into its column.
* A fighter starts each round of a boss or an expedition with at most 1,037 HP, the most that the pieces of the catalogue
  allow. The original has no limit. Only a family reward with bonuses or a piece that somebody added or changed gives more.
* An enemy that dies from its own wound keeps the former number of rounds of that wound in the saved room. The original
  saves one round less. Nobody reads the effects of a dead enemy.
* The combat-site interruption and abandonment cases in the mixed suites belong to battle.

## Evidence

The vacancies specification describes the remaining places in a round by natural subtraction.
The combat kernels specify their own limits and outcomes. The adapters exercise recorded seeds,
including a boss kill, a wipe, a forced expedition round and five room clears. The database trial
`rounds.py` checks the transaction boundaries separately, including contention and lost commits.
Its trials `twice`, `behind_clock`, `behind_page`, `during` and `signup_twice` hold the first order back
until the second one waits, and count rounds, rooms and turns. `beside` shows a harmless command in front.
In `undone_auto`, `undone_force` and `signup_undone` the first order has done its work when the database refuses
its last lock, and the second one finds everything as it was. In `signup_lost` nobody hears how the first COMMIT
ended, once with a place saved and once without.
SQL, network delivery and comparison with the original are runtime checks.
