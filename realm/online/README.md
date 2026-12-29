# Adding an online route

Follow [hero](parts/hero/src/lib.rt) for a read of the turn bank and an administrator's grant.
The latter changes the bank and inserts the audit row together. Both use the same proved rules as the local game.

1. Add a library and tests in `parts/NAME`. Give it a `route` function with the signature in `hero`.
   Register its library in `app/BUILD.bazel` and both `handles(&Route) -> bool` and `route` in
   `app/src/entry.rt`. Use the same selector in dispatch and in the test.
   Match the method and route pattern. The app test counts owners for all 278 table entries.
   Update the [route bindings](../checks/api_routes.txt) and the [route guide](../api/ROUTES.md) together.
   A unique owner can still have unfinished handlers. Check the responses in replay.
2. For a normal request the app finds the pattern, checks the session or bot key and calls `api::routes::check`.
   The Stripe webhook takes a separate path before JSON parsing so its signature covers the original bytes.
   Match the route with its checked `api::Input`. Copy only the needed fields, claims, request ID and seed
   into the action. Use `onlineparts::refused` with the request ID
   or `onlineparts::json` with a complete JSON value. Never put a secret in an answer or log.
3. Implement `onlineworks::Act`. Choose `One` for one SELECT, `Snapshot` for several consistent reads, and
   `Write` for changes. Use `View` for a page that only occasionally writes. It starts as a snapshot
   and restarts as a write on SQLSTATE 25006. List the known player IDs, possibly none. The board prefixes these with
   `p/`. Add early shared keys such as `boss/ID` in `shared_keys`. Leave late tax credits off the board.
4. For writes, `locks` discovers roots. The worker locks slots, seasons, bosses, expeditions and wheels in that order.
   Use a season lock only for administrative work or a merge. Under those locks, `roster` adds players. Then the worker
   takes players and banks, asks `guilds` and locks those guilds. Recheck tentative targets. Return `Fault::Replan`
   if one moved outside the set. Never acquire an extra player late.
5. In `run`, read through `Tx::ask` with fixed SQL and typed parameters. Calculate from fresh rows, `tx.now` and
   `tx.rng` before writing. Call other rules with this transaction. Never submit a nested job.
   Collect tax, experience and contracts in `onlinesettle::Dues`. Call `settle` (or `settle_all` for several
   players) last, after the bank, pools, activity log and personal achievements. See [the settlement trial](trial/settle.py).
   Only a refusal whose writes must survive gets `save_refusal`. Put messages in delivery order in `Done.live`.
   Use `Tx::aside` for an optional step such as a chat announcement. Return its messages to the caller
   only on success. Connection loss and conflicts still affect the whole attempt.
   Round timers submit `BossClock` or `RaidClock` with `Locks.due`.
   Both recheck the current round, status and deadline under lock.
6. Add cases in `trial/check.py` for both the response and the changed rows. Include a refusal, a retry and any
   shared lock. Compare against the recorded original and run the proved targets before handoff.

[Account routes](parts/entry/CONTRACT.md) also need a signing key. The application dispatches them
separately. A password request goes to the preparation queue first and returns to the same board
as every other write. Socket actions also use the board. Send a committed event to a room, an
individual socket or a session revocation target through `Done.live`.

The [server check](../../online/server/steps.py) fingerprints the server, storage and foreign trees,
the rule packages reached through BUILD labels including test dependencies, and the scripts and data used for comparison.

## Where the outside services live

| Package | Responsibility |
| --- | --- |
| [rows/outside](rows/outside) | Row types for push subscriptions and nine Discord tables. The other 77 tables use [rows](rows). |
| [https](https/CONTRACT.md) | Shared trust roots, HTTPS deadlines, destination checks and bounded queues for the API process |
| [app payments](app/src/payments.rt) and [shared/champion](shared/champion/CONTRACT.md) | Checkout, confirmation and the grant shared with webhooks and administrator actions |
| [push](push/CONTRACT.md) | Select opted-in devices, encrypt each browser message, send it and remove expired subscriptions |
| [parts/discord](parts/discord/CONTRACT.md) | Player links, bot requests, community XP, support tickets and notification receipts |
| [Discord member](parts/discord/member/CONTRACT.md) and [shared/arena](shared/arena/CONTRACT.md) | Linked characters, search, rankings and friendly duels with a shared combat log |
| [shared/news](shared/news/CONTRACT.md) | Chat and persistent Discord notices written in the game transaction |
| [triage](triage/CONTRACT.md) | Optional support webhook for website and bot tickets |
| [Discord bot](HOSTING.md#discord-bot) | Separate process. It uses the HTTP interface and never opens the game database. |

### Add an outside call

Read and validate settings at startup. Decide what the server does with the service disabled.
Keep decisions and message formatting in a pure package. Use `onlinehttps::Trust` and `Host` for the transport.
Use `Reach::Public` for destinations supplied by players. Bound the waiting queue, worker count and the time
from name lookup to response. Log a fixed description and status only.

For a notification, prepare owned data in the transaction and use `Tx::after_commit` to put it on an
`onlinehttps::Queue`. Never perform network I/O in the callback or under a game lock. Callbacks run in order
after a confirmed successful COMMIT, including confirmation by receipt. A rolled-back optional step loses
its callbacks. A saved refusal can keep a game change but lose the success callbacks. For that case see
[committed boss announcements](push/src/lib.rt), consumed before socket delivery. A full queue or a restart
can lose work. For durable polling use a table as [Discord notices](parts/discord/src/notes.rt) do.

If the answer depends on an outside read, use a separate preparation pool before submitting the write,
as checkout does. Exercise refusal, overload, lost COMMIT replies and retries with the [local stand-in](trial/outside.py).

## Startup

Apply the original migrations first. Startup installs the [private schema](app/src/sql/receipts.sql)
before opening the listener. Repeated starts add absent tables and the receipts index without replacing data.
The role needs permission to create the missing objects. Generate the [standalone SQL](trial/receipts.sql)
with `python realm/online/tools/private.py` and verify it with `--check`. The database trial
`check.py ./online private startup private_keys` compares the columns, defaults, identities, keys and indexes after
a fresh start and an upgrade, then checks that incompatible columns and missing keys stop startup.

The comparison program accepts only the disposable database. The prototype spend endpoint requires that
database and `ONLINE_TRIAL=1`. It exists for the contention and recovery trials.

## Periodic work

Original paths below are under `apps/api/src/` at the recording revision. Constants marked **game**
are in `packages/shared/src/constants/gameConstants.ts`. [The application](app/src/lib.rt) starts
[one scheduler](app/src/schedule.rt) with the ordinary database board. A forward jump runs one scan
per elapsed kind. A backward jump waits for a new slot. Restart scans immediately. No timer runs in
`standstill`. The disposable contention mode runs only receipt cleanup.

| Job | Original interval and source | Application call | Failure or pause |
| --- | --- | --- | --- |
| Weekly crowns and baselines | Monday 00:00 UTC, first two minutes, `index.ts:59-69`, `jobs/weeklyLeaderboardJob.ts:37-39` | Every minute, `Slot::Weekly` tries to schedule `weekly_tick`, then `Week::enqueue` submits `weekly_pieces` | Committed pieces stay complete. After a failure the next piece can run. A full board defers the rest to a later scan. The first committed plan opens its week even if late and closes older unfinished pieces without crowns. |
| Latency samples | One minute, `services/apiLatencyMetricsService.ts:86,443-469` | `Trace::answered` calls `record_latency`, then `Slot::Latency` calls `flush_latency` | A tick submits at most one batch and skips empty minutes. A full board, failed write or stop can lose samples. |
| Latency retention | Daily after a flush, keep 30 days, `services/apiLatencyMetricsService.ts:87,433,728-740` | Daily `Slot::Retention` calls `Cleanup::Samples`, even when idle | Retry failed or full batches next second. Startup also checks old rows. |
| Boss rounds | Per deadline, five minutes, `services/roundTimerRegistry.ts:62-85`, **game** 752 | Each second, `Slot::BossRounds` calls `schedule_rounds` for bosses | Recheck under lock. A rollback or busy root leaves the deadline due. Victory clears the deadline. Otherwise the round sets a new one. |
| Expedition rooms | Per deadline, two or three minutes, five minutes of rest, `services/roundTimerRegistry.ts:62-85`, **game** 1638-1645 | Each second, `Slot::ExpeditionRounds` calls `schedule_rounds` for expeditions | Resume one due step under lock. The run fails if too few players join by the deadline. A refused order keeps its deadline. A missing theme or room ends the run when due. Other failed updates stay due for retry. |
| Event expiration and spawns | Expire on demand. Check spawns at most once a minute. Scheduled boss attempts use a 12-hour timer. `services/eventSchedulerService.ts:16,266-294,363-396`, **game** 758 | Every minute, `Slot::Spawns` calls `spawn_job`. Login, refresh, the events list and exploration also trigger checks. | Database cooldowns survive restart. Failure rolls back the markers. No burst of missed draws. |
| Roulette | On access, 60 seconds, `services/casinoService.ts:81,263,294`, **game** 1540 | Each second, `Slot::Roulette` calls `due_roulette`. Reads and bets can also call `settle_round`. | An unpaid round stays due. Recheck the locked wheel and bettors before payout. |
| Champion expiry | Startup and hourly, `index.ts:84-87`, `services/premiumReconciliation.ts:7-18` | `Slot::Spawns` calls the rounds service's `events::background` every minute, with an hourly deadline | Retry next minute after rollback. A restart checks expired accounts even if a prior deadline remains. |
| Discord retention | Startup and every five minutes, `index.ts:89-92` | With a bot key, `Slot::Discord` calls `sweep::scan` to delete notices delivered over 30 days ago and list enabled full-bank preferences | A failed scan rolls back. Pending notices stay available. |
| Discord full turn banks | Same scan, `services/discordTurnsCappedSweep.ts` | `sweep::pieces` checks each preference in a separate transaction. A full bank fires once until observed below cap or re-enabled. | A refusal or a busy board leaves work for the next scan. |
| Receipts | Server recovery protocol, no original job | Hourly `Slot::Cleanup` calls `Cleanup::Receipts` | Keep at least one hour. Retry full or failed batches next second. |
| Fight sessions and pending loot | Redis expiry, 84 hours, two hours and 600 seconds, `services/encounterSiteManualCombat.ts:99,151`, `services/expeditionCombatCache.ts:27,40`, `services/pendingLootService.ts:51`, **game** 362 | Hourly `Slot::Cleanup` calls `Cleanup::Sessions` | Reads check expiry immediately. Locked rows wait for a later sweep. Full or failed batches retry next second. |
| Cooldowns and attempts | Redis expiry, chat and training 60 seconds, login 15 minutes, reset one hour, `services/chatActivityService.ts:156-162`, `services/trainingService.ts:122`, **game** 1551, 1705, 1771, 1794 | Same hourly session sweep | Deadlines still apply while cleanup waits. Renewals and live keys survive. |

The separate bot polls links every minute and tickets and notices every 30 seconds after the guild is ready.
It starts with all three jobs and skips ticks of a job already queued or running.

Run [jobs.py](trial/jobs.py) with `./online` for the production callbacks, including weekly recovery
with one worker, latency retention without traffic and a failed expedition. Due bosses and
expeditions each run in their own transaction. A failed round reports its status at `error` and retries after
5 seconds, doubling up to 300 seconds. Other due rounds continue independently. Failed round scans log the status
and a retry delay of one second. Other worker failures log the status and a fixed error code.
The logs omit response bodies. [awards_review.py](trial/awards_review.py)
also checks admission, two processes and a lost commit reply. The original public refresh-token rows
retain their per-account deletion on session issue (`services/authSessionService.ts:56`).
