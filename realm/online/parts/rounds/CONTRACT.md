# World events, world bosses and guild expeditions

## Requests and clocks

This part handles 31 method and route pairs. The application authenticates the caller, checks the season
and guards administrator actions. A malformed boss detail or signup still checks for due rounds before
returning its validation error. Expedition history checks guild membership before pagination.

The public jobs `due_boss_job`, `due_expedition_job` and `spawn_job` run through the same board and
transactions as requests. A clock skips a busy root. A page read starts in a snapshot and retries as a
write when there is work to do. Each writer locks encounter or expedition rows before discovering
players, then locks players and banks. It rechecks status, deadline and membership. A roster change
outside the locks requires a new plan. Credits go through `settle_all` at the end. A receipt covers the
entire change, including rewards, and the board delivers messages after commit.

* Event list and catch-up use the shared events service. Zone and detail reads, template and active lists,
  manual spawn and cancellation, boss spawn and scheduler status are also available. Spawn and cancel
  share the scheduler slot. Eligibility and limits are in the events contract.
* Boss signup costs 200 turns. Updating a signup changes its automatic renewal preference without a
  second debit. A new 65th fighter receives 409 `ROUND_FULL` before any debit. A round without signups
  stays open. A living automatic participant with sufficient turns can join the next round while the
  fight continues. Each represented guild receives 10 XP per round, once even with multiple fighters.
* Boss views show private fields to participants and database administrators. Other viewers see
  numbered aliases and zero private counters. Detail and history return only the caller's rewards.
  A wipe retains the weakened boss and applies defeat without moving players home. A kill closes the
  event and awards ordinary drops, trophies, skill XP, recipes and achievements to contributors.
* Expedition launch checks treasury under the guild lock. Admission, targets, recovery, early start,
  abandonment, bot fill, cooldown reset, shop purchases and gear grants are atomic. Active and detail
  reads can close recruitment or play due rounds. A forced action remembers the room and round before
  waiting for its lock so a competing clock cannot turn one request into an extra step.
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
* The original increments expedition guild XP without levelling. The shared settlement service applies
  guild levels to all XP. At 100 XP in conquest the guild advances to level 2, adds a level log, and
  finishes with 125 XP instead of level 1 with 225 XP. The displayed membership and treasury caps follow
  the level. A raw expedition XP operation is needed in the settlement service.
* The application checks zone membership asynchronously. On a boss kill private achievements and
  world chat can reach the client before earlier zone messages. This changes delivery order and the
  comparison's mapping of chat IDs in messages and activity rows. The part queues each achievement and
  its zone message before the world and zone defeat announcements.
* The combat-site interruption and abandonment cases in the mixed suites belong to battle.

## Evidence

The vacancies specification describes the remaining places in a round by natural subtraction.
The combat kernels specify their own limits and outcomes. The adapters exercise recorded seeds,
including a boss kill, a wipe, a forced expedition round and five room clears. The database trial
`rounds.py` checks the transaction boundaries separately, including contention and lost commits.
SQL, network delivery and comparison with the original are runtime checks.
