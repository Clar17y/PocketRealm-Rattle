# Office

`handles` covers the 23 method and path pairs assigned to office. The app owns authentication,
the database role check, the season guard and field validation. Office uses the checked inputs and transaction time.
Spins draw from the request's random stream. Public ticket IDs and row UUIDs use separate random bytes.
Season actions and premium grants write an audit entry on completion. Standings and transfers can commit earlier.
Character creation, switching and the account archive page belong to entry.
Website tickets take the season name from the database at creation even when the original cache would
show Seasonal Realm. Staff lists and exports omit attachments and read up to 128 tickets at a time
from one cursor in creation time order. Equal times have no further sort key.

Alongside the private board and phase tables, install the [merge objects](README.md).
Two nonunique indexes are the only additions to the 87 public tables. They change no data, columns or constraints.
`rattle_encounter_sites_source_log_id` covers `encounter_sites(source_log_id)` and
`rattle_player_equipment_item_id` covers `player_equipment(item_id)`.
Startup installs missing objects under the schema advisory lock. A merge of an ended season checks again.

## The wheel

The board queues wagers by player. On a running round each wager takes `FOR SHARE` before its
player and bank. Other wagers can proceed. A draw takes `FOR NO KEY UPDATE` before reading the
roster, so it sees every committed bet. A clock tick skips a busy round and can retry next tick.
After waiting for another draw, a late request omits the bettors of an already paid round.
If payment becomes due while a wager waits for its player, the transaction restarts with the
draw locks. It never upgrades a shared lock. The advisory slot protects creation and turnover
when there is no running round to share. If a competing opener created the round while a wager
waited for the slot, the wager releases the slot and retries with the shared round lock.

The original pays a round only if someone visits it between 60 and 70 seconds after its start.
Once the Redis key `roulette:current_round` expires, the next visit opens a new round and leaves the old stakes unpaid.
Here the worker considers rounds with no result and rounds resolved at least 60 seconds after they started.
The highest `spin_number` among them is the current round. After 60 seconds it stays due until a tick or visit pays it.
This server pays every round it opens before opening the next. The clock skips only older unpaid rounds
left by the original. Their bettors receive no payout.

A page reads a snapshot until it needs a new round, a phase message or settlement.
The worker then retries in write mode. Before crediting anyone it locks the current round, bettors
and banks and checks the entire roster. It draws one word, changes only an unresolved round,
writes all payouts including zero in one statement, then credits all winners in a second statement.
That statement updates only increased peaks, applies the catalogue thresholds to those peaks,
and returns newly inserted badges in winner and catalogue order. The usual announcement service
logs and emits only those unlocks. Logging each new badge separately can take the action past its 15-second deadline.
A credit stops at 2,147,483,647 gold. The wager retains the full calculated payout.
A refused late bet that settles a round keeps the payment and sends the result. The next page
announces the phase. Pages and the clock save the latest announcement in `rattle.roulette_phase`
in their transaction. A rollback leaves the phase available to the retry. Delivery after commit
still depends on the host. Exchange and betting require a town. A missing player or null
zone ID gives 400 NO_ZONE. An unmatched zone ID gives 403 NOT_IN_TOWN.

An empty or unknown bet type in a stored row counts as `straight` for the public list, payment and result event.
The stored type stays unchanged. A new wager still needs a known type.

The phase decision in `specs/Lib.antt` uses milliseconds from the start and from actual payment.
Betting ends at 50,000. An unpaid round at or beyond 60,000 still needs its draw. A paid round
stays visible for 5,000 after resolution. History imported with no elapsed betting interval
does not act as a live result. The cap of twelve applies per bettor. The game rules for exchange,
validation, spin and payment come from the casino and roulette crates. Wagers advance both
quest counters and both achievement counters. The responses and casino room events use the
original public shapes.

`due_roulette(seed)` is a periodic worker action. The host must supply the seed, submit it once
per second and dispatch the returned live events after commit. The clock and a page can both
observe an expired round, but only one can pay. The trial runs the periodic worker directly.
The app starts the production clock, records request latencies and sweeps samples older than 30 days.

## The wheel in a shared world

With `SHARED_WORLD=1` the wheel follows [the page for all servers](../../SHARED.md), and nothing of the chapter above
about finding, opening and announcing a round applies. Redis names the round on the table. `src/wheel.rt` holds the
steps and their tests. A server alone asks the same statements as before.

| When | What it asks | What follows |
| --- | --- | --- |
| Every page and bet, before its transaction | `MGET` of the round, the last result and phase | A running round, a result, a draw or a new round |
| No round | Saves a row, then `SET roulette:current_round … EX 70 NX` | If another server was faster, its round counts and the own row goes |
| A round is 60 seconds old | `SET roulette:lock:ROUND 1 EX 30 NX` | It draws, or it looks for the result in the row |
| After the commit of a draw | One script shows the number and sets the result phase together | Only while the table still has this round |
| A page sees a new phase | One script compares the round and the last observed phase before setting `roulette:last_phase` for 70 seconds | Only the page that changed it announces it. A page leaves the next phase alone if a faster clock reached it up to one second early |

- **Order.** Redis is asked before the transaction and after it, never while rows are locked. A page needs a transaction only to draw.
- **Waiting visitors** pause for up to 3 seconds in total, plus database reads, then get 409 `LOCK_CONTENTION`. Each one holds a worker, and the website asks
  for its page again and again. So only two of them pause longer than 300 ms, and the others get 409 then. Otherwise a server that
  dies during a draw could stop all actions of another one for seconds.
- **Who hears the number.** Rattle broadcasts the result if Redis named the round when this server took its lock. An original that waits for the row
  can begin the next round before the script runs, and even then the players of the last one have to hear their number.
- **The phase after a draw** goes out together with the number after the Redis update is attempted. A crash can interrupt delivery.
  Another server can find the number in the row and announce the phase too. Players can hear the phase twice.
- **A refused bet.** Place and form are checked first, and a bet refused for them begins no round and draws none. Everything else is
  checked later, as in the original. So a bet without enough gold can begin a round, and one that comes too late can draw.
- **Payment on Rattle.** A bet holds `FOR SHARE` on its round. A draw takes `FOR UPDATE`, which waits for bets of
  every server that are not saved yet and lets no new one in. It pays only if the round has no result.
  A successful bet reaching the final clock check at 54 seconds or later is undone and refused with `BETTING_CLOSED`.
  That leaves five seconds to commit even when the original clock is a second ahead. A longer delay can still leave an
  unpaid stake because the original reads the bets before locking the round.
- **An uncertain end.** If nobody knows whether a draw was saved, Redis stays as it is, and the lock keeps everybody away for the
  rest of its 30 seconds. After that the row tells whether the round still has to be drawn. A lost answer to the opening of a
  round leaves at most a row without bets.
- **Forgotten rounds.** Once a second the clock looks in the database for rounds with bets, without a result and between 60
  seconds and one day old. It asks Redis only if there is one, and then draws one with each tick, the oldest first. So nothing is lost
  if Redis or all servers are away for hours. An older round stays unpaid. A round that is no longer on the table is paid in
  silence, because a website settles the bets it shows with every `casino:result` it hears. The original only draws the round that
  `current_round` names, for at most 10 seconds after it is due, and the lock of a draw lasts longer than that.
  The look uses the index of `resolved_at` and takes only the five oldest rounds. If the draws of five rounds always failed, younger
  ones would have to wait until those are a day old. We know of no such round.
- **Without Redis** pages and bets of the wheel answer 503 `BUSY`, and the clock tries again every second.
- The table `rattle.roulette_phase` and the advisory slot are not used.

[`trial/shared_world.py`](../../trial/shared_world.py) plays the moments that players can't produce: twenty first bets at once, a draw
that visitors and two clocks want, a connection that breaks at the `COMMIT` of a draw while another server looks on, a bet of another
server that is not saved yet, a bet that reaches 54.5 seconds, a server that died with the lock, a Redis that breaks, is away or has
lost everything, and a day without anybody. After each of them it checks that every bet of the last day is paid once.
It also checks that neither a clock almost a second behind nor a page overtaken while reading bets reverses the phase.

## Seasons

The season row serializes administrative changes. Activation and closure also take a common slot.
Only an upcoming season with no content can be copied. Bootstrap checks mob zones and both recipe
material key spellings before copying the permanent catalog. Three ID maps link the copies of zones,
item templates and mob templates. Mob families remain shared.
Activation checks status, starter and content, then any other active season.
In a shared world activation runs at serializable isolation so an original activating a different
season cannot also commit after both found no active season.
Closure cancels active events only in that season's zones. Archive and hall pages are public for
one hour in HTTP caches.

Closure, evaluation and merge share the board key `awards/work` with the weekly ranking pieces, because each can
build missing standings. These jobs hold the key for the whole request even if a board already exists.
Visitors who [ask for rankings](../awards/CONTRACT.md#kept-rankings) share the queue and workers with these jobs.
Ordinary play uses other keys.
Closure saves one category at a time, including seasons without reward tiers. Ties follow
descending byte order of player ID. At six seconds it stops starting categories. A partial response
gives `categoriesRemaining`. Each category uses one statement. Both casino categories group settled bets
across seasons before selecting the season's players. One run with 500,000 bets took 0.16 seconds.
At a constant time per bet, the statement would reach the default five-second timeout at about 15.6 million bets.
Place zero of the empty category in `rattle.season_board`
stores the one-based next category, including when previous categories had no rows. A zero score
marks completion. Existing boards without a marker and with positive places are already complete.
The cursor, names, scores, accounts and places commit together. Subsequent calls resume from that cursor.
Only the final portion sets `ended`, cancels events and audits End. Between portions the transitional
status `ending` excludes new joins, switches and game actions whose admission requires `active`.
It still reserves the active slot. An already admitted action can finish. A join takes no lock on the season,
as in the original, so a very slow one can still arrive after the season is archived. Legacy ended seasons
also build missing boards in portions on evaluation or merge. Neither operation consumes a partial board.
Evaluation upserts hall entries for surviving winners, adds missing achievements and soulbound items
to permanent recipients and updates only existing archives. JSON null for earned rewards counts as an empty object.
For a winner who still qualifies, another evaluation replaces the archived category reward
and keeps past grants. Removing a winner promotes nobody.
Any existing hall entry for that winner remains.

Merge takes the season lock followed by all its expeditions in one ordered statement for planning.
One query looks up the characters of that season in Arena histories, roulette bets and expedition launches.
Those it finds receive one error each without entering the transfer loop. A request stops admitting characters
at six seconds.
The app must pass the arrival instant through the role lookup to `route_since` for that budget
to include admission. The compatibility `route` starts it when the action is constructed.
Each transfer locks the season, the departing player's expeditions, the player pair in byte order and
their banks, then reads fresh balances. A missing recipient, invalid arithmetic or a refused write
rolls back just that pair. A separate transaction records pair failures in `rattle.merge_failures`,
including transfer lock timeouts. A timeout on the initial season lock goes unrecorded there.
The request can run out of time before it saves a failure. Later requests start with untried characters.
They retry recorded failures as time permits. Another failure moves the character to the tail. Success removes it.
The archive retains seasonal skills, attributes, combat templates, ranks and the transfer log.
It saves only the counts of crafts, turns spent, deaths and bets, plus peak gold and total gold wagered.
Permanent-template items go to the stash, seasonal-template items disappear. The transfer includes
gold, experience, level gains, achievements, crowns, bestiary records, permanent recipes and discoveries.
Only the active character pointer that still names the departing character changes.
Each transfer commits independently. The final transaction audits the portion and reports its
merged count and errors. A time deferral adds the count of all remaining characters, including
blocked ones. When a request uses a merged administrator's token, any audit entry for a season action
or premium grant names the permanent recipient. A clean finish locks all expeditions by byte order, bots,
banks and guilds, checks for new launches, removes bots and guilds and archives the season.
A season bot with an Arena history stops this last step, because the match still names it. The original fails
there too. Here the answer is 500 `RESULT_UNKNOWN`, and repeating the request does not help.

The merge uses the worker connection in `Mode::One` with explicit transaction boundaries.
Planning, each pair, failure records and the final report have separate receipts. The action holds
a pending receipt and outcome across worker retries. Before continuing on a fresh connection it
probes the receipt by unique insertion in a rolled-back transaction. Only confirmed commits count.
If the worker gives up with a receipt still unresolved or a portion already committed, the answer
is 500 `RESULT_UNKNOWN`. A fresh merge of an archived season returns 500 `INTERNAL_ERROR`
without another transfer or audit, as in the original. On an internal retry, the receipt
can confirm the commit so the running action can return the reply it kept in memory.
The season row and the fresh participant check protect against other administrators between commits.
After a process crash the next request sees only surviving characters. The original request's final
audit can be absent if the process stopped before its reporting transaction.

## Support, premium and reports

The ticket and its event are written together. Updates lock the ticket before comparing statuses.
After writing the creation event for a website ticket, the handler registers an optional [triage card](../../triage/CONTRACT.md).
The handler queues it only after a confirmed commit. A failed delivery leaves the ticket intact.
Staff lists retain report details. NDJSON hides private and undecided bodies, filters titles and
public bodies, and labels reporters by public ID. Even restricted reports can include the
reporter's Discord ID and unfiltered context. Both lists fetch one extra row to detect truncation.
Premium grants lock the account and extend the later of now and the current expiry.

Balance analytics cache one consistent snapshot per period in the process for ten minutes.
Concurrent misses can both compute a report. A cold request still runs eleven sequential queries
and a long log can exhaust the action deadline. Latency reports aggregate counts, weighted durations,
gauges and histogram buckets in SQL by action and by time step. Large scans still have the statement
deadline, and the result must fit the driver limit of 100,000 grouped rows.

`record_latency` takes a method, route pattern,
status and elapsed time for an eligible request. Loot sessions and PvP matches use `:id` in the saved path.
The mean keeps fractional samples. The histogram, extrema and percentiles use the nearest millisecond.
An empty action filter includes every action. `flush_latency(now, sessions, players, memory_mb)`
returns a worker action for all pending samples, dated to the minute of `now` even after a
delay. A shared slot serializes flushes. The first snapshot stores exact sample
percentiles. Further batches for the same minute, action, method and route add to that snapshot.
Both merged snapshots and reports estimate percentiles from the combined histogram and weight
means by request count. Replay supplies snapshots. It cannot measure wall time, demonstrate
a live app callback, or establish the accuracy of process metrics. Each flush samples signed-in sockets and distinct players together.
Memory is process RSS in MiB rounded to hundredths (Linux x86-64 statm, zero if unavailable),
in place of the original JavaScript heap measurement. New snapshots record zero event loop lag.
Repeated flushes preserve the stored lag and take the peak connection, player and memory values.
Reports average the stored lag values.

Entry shares the purchase list with GET /admin/premium/purchases/:playerId after the administrator guard.

## The speed of all servers

A page of PocketRealm compares how quickly its servers answer and how many players they have. All of them measure by
[the same rules](https://github.com/Clar17y/PocketRealm/blob/main/docs/reference/server-speed.md), which are younger than the
recordings. [speed.rt](src/speed.rt) repeats the names of requests and the steps of time from there, and its tests have the same examples.

- `measure` takes the method, the route pattern, the status and the elapsed time of every request. A refusal doesn't count, and a
  failure only adds to the failures.
- Once a minute the application takes everything with `take_speeds`, and `save_speeds` adds it to the minute that has just ended, in one
  row for each of the four sizes. If that fails, `keep_speeds` puts it back, and it counts with the next minute.
- Only PocketRealm's migration makes the two tables `server_speeds` and `server_players`. Without them, or without the right to change
  them, the numbers are dropped. This server never deletes a row there. The TypeScript server does that for all.

## Comparison limits

- The closed suite installs a Redis resolver lock. The database worker has no such lock to observe.
  It pays on the first due request, so that request's seed and event timing carry through the result
  and history. The malformed Redis loot steps belong to inventory.
- Simultaneous bets: the order of the players can differ in the simultaneous casino bets of `race-roulette-bets`.
  The worker delivers one action's bet and achievements together. The original can interleave both bet events
  before either achievement. This server lists bets by their current physical location (`ctid`).
  The original specifies no order within a round.
- The `seasons` recording has empty archive `leaderboard_ranks` because nobody opened a ranking
  before the merge. Here ranks are saved even without a prior page view or reward tiers.
  The merge stores 17 categories per archive and the account history returns them in
  `leaderboardRanks` for that recording. An earlier cached score in the original can also differ
  from the score saved for that category.
- Fresh rankings for an ended season show the remaining characters. Cached pages can still show transferred characters.
  The app clears its local ranking cache when closure, evaluation or merge requests finish.
  Archives and rewards use the ranks saved separately for each category. One very expensive transfer or a long lock wait
  can still exceed the deadline. Evaluation still grants all eligible prizes in one request.
- Both servers store the supplied value for bets on red, black, odd or even. If a value longer than 32 characters
  reaches insertion, both return 500 and take no gold. The original keeps a round opened by the failed bet.
  Here the failure rolls back the round only if that bet opened it.
- A character whose gold doesn't fit into the bank of the permanent one stays in the season on both servers. The entry in
  `errors` says `numeric value out of range` here. The original shows the text of its database driver.
- A season shows its zones, recipes and bosses as soon as bootstrap copies them. The
  original caches each list for 24 hours from
  its last refresh. Preparing a season leaves the cache intact. A list can omit new entries until it expires.
- Fractional season overrides are stored with 16 significant digits. Season dates before 1970
  cannot be formatted by this server and creation returns 500 where the original accepts them.
- A failed flush or restart can lose pending latency samples.
