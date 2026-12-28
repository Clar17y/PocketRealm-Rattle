# Office

`handles` covers the 23 method and path pairs assigned to office. The app owns authentication,
the database role check, the season guard and field validation. These actions use its checked inputs,
the transaction clock and the request's random stream. Administrative changes include an audit entry.
Character creation, switching and the account archive page belong to entry.

Alongside the private board and phase tables, install the [merge objects](README.md).
Two nonunique indexes are the only additions to the 87 public tables. They change no data, columns or constraints.
`rattle_encounter_sites_source_log_id` covers `encounter_sites(source_log_id)` and
`rattle_player_equipment_item_id` covers `player_equipment(item_id)`.
A missing installation is repaired on the first merge under the schema advisory lock.

## The wheel

The board queues wagers by player. On a running round each wager takes `FOR SHARE` before its
player and bank. Other wagers can proceed. A draw takes `FOR NO KEY UPDATE` before reading the
roster, so it sees every committed bet. A clock tick skips a busy round and can retry next tick.
After waiting for another draw, a late request omits the bettors of an already paid round.
If payment becomes due while a wager waits for its player, the transaction restarts with the
draw locks. It never upgrades a shared lock. The advisory slot protects creation and turnover
when there is no running round to share. If a competing opener created the round while a wager
waited for the slot, the wager releases the slot and retries with the shared round lock.

Every choice of a round means the newest one. The original pays a round only if someone visits it between
60 and 70 seconds after its start. After that its Redis key `roulette:current_round` is gone, the next visit
opens a new round and the old stakes are never paid. Such a row stays without a result below the newer rounds.
It stays so here too: nothing draws it, and no lock waits for its bettors. The newest round is always drawn
here at the next tick or visit, however late that is.

A page reads a snapshot until it needs a new round, a phase message or settlement.
The worker then retries in write mode. Before crediting anyone it locks the current round, bettors
and banks and checks the entire roster. It draws one word, changes only an unresolved round,
writes all payouts including zero in one statement, then credits all winners in a second statement.
That statement updates only increased peaks, applies the catalogue thresholds to those peaks,
and returns newly inserted badges in winner and catalogue order. The usual announcement service
logs and emits only those unlocks. A very large number of simultaneous new badges can still
exhaust the statement budget in that service.
A credit stops at 2,147,483,647 gold. The wager retains the full calculated payout.
A refused late bet that settles a round keeps the payment and sends the result. The next page
announces the phase. Pages and the clock save the latest announcement in `rattle.roulette_phase`
in their transaction. A rollback leaves the phase available to the retry. Delivery after commit
still depends on the host. Exchange and betting require a town. A missing player or absent zone
returns 400 NO_ZONE.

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

## Seasons

The season row serializes administrative changes. Activation and closure also take a common slot.
Only an upcoming season with no content can be copied. Bootstrap checks mob zones and both recipe
material key spellings before copying the permanent catalog. A new ID map per table keeps foreign
keys local to the copy. Activation checks status, starter and content, then any other active season.
Closure cancels active events only in that season's zones. Archive and hall pages are public for
one hour in HTTP caches.

Closure, evaluation and merge share the board key `awards/work` with the weekly ranking pieces, because each can
build missing standings. Visitors' ranking questions have a key of their own and never hold them up. After each of
these steps the application empties the kept ranking pages. The key stays taken for the whole request even if a
board already exists. Ordinary play uses other keys.
Closure saves one category at a time, including seasons without reward tiers. Ties follow
descending byte order of player ID. At six seconds it stops starting categories. A partial response
gives `categoriesRemaining`. Each category is one statement that reads its table as a whole, other seasons
included. With 500,000 bets that took 0.16 seconds on the test machine, so the limit of 5 seconds for a
statement lies near 15 million. Place zero of the empty category in `rattle.season_board`
stores the one-based next category, including when previous categories had no rows. A zero score
marks completion. Existing boards without a marker and with positive places are already complete.
The cursor, names, scores, accounts and places commit together. Subsequent calls resume from that cursor.
Only the final portion sets `ended`, cancels events and audits End. Between portions the transitional
status `ending` excludes new joins, switches and game actions whose admission requires `active`.
It still reserves the active slot. An already admitted action can finish. A join takes no lock on the season,
as in the original, so a very slow one can still arrive after the season is archived. Legacy ended seasons
also build missing boards in portions on evaluation or merge. Neither operation consumes a partial board.
Evaluation upserts hall entries for surviving winners, adds missing achievements and soulbound items
to permanent recipients and updates only existing archives. A removed winner leaves a gap.

Merge takes the season lock followed by all its expeditions in one ordered statement for planning.
One query looks up the characters of that season in Arena histories, roulette bets and expedition launches.
Those it finds receive one error each without entering the transfer loop. A request stops admitting characters
at six seconds.
The app must pass the arrival instant through the role lookup to `route_since` for that budget
to include admission. The compatibility `route` starts it when the action is constructed.
Each transfer takes the season lock, relevant expedition memberships, one pair in byte order and
their banks, then reads fresh balances. A missing recipient, invalid arithmetic or a refused write
rolls back just that pair. A separate transaction records the character once in `rattle.merge_failures`.
Untried characters precede failures. Another failure moves that character to the tail. Success removes it.
A character that failed only because of a lock or a time limit counts as a failure too, and the next request
tries it again.
The archive retains the seasonal skills, attributes, stats, combat templates, ranks and transfer log.
Permanent-template items go to the stash, seasonal-template items disappear. The transfer includes
gold, experience, level gains, achievements, crowns, bestiary records, permanent recipes and discoveries.
Only the active character pointer that still names the departing character changes.
Each transfer commits independently. The final transaction audits the portion and reports its
merged count and errors. A time deferral adds the count of all remaining characters, including
blocked ones. A later request with the merged administrator's token audits the permanent recipient
on every season action and premium grant. A clean finish locks all expeditions by byte order, bots,
banks and guilds, checks for new launches, removes bots and guilds and archives the season.
A season bot with an Arena history stops this last step, because the match still names it. The original fails
there too. Here the answer is 500 `RESULT_UNKNOWN`, and repeating the request does not help.

The merge uses the worker connection in `Mode::One` with explicit transaction boundaries.
Planning, each pair, failure records and the final report have separate receipts. The action holds
a pending receipt and outcome across worker retries. Before continuing on a fresh connection it
probes the receipt by unique insertion in a rolled-back transaction. Only confirmed commits count.
If the worker gives up with a receipt still unresolved or a portion already committed, the answer
is 500 `RESULT_UNKNOWN`. A fresh merge of an archived season returns 500 `INTERNAL_ERROR`
without another transfer or audit, as in the original. A retry of the same request can still
recover its saved final reply from the receipt.
The season row and the fresh participant check protect against other administrators between commits.
After a process crash the next request sees only surviving characters. The original request's final
audit can be absent if the process stopped before its reporting transaction.

## Support, premium and reports

The ticket and its event are written together. Updates lock the ticket before comparing statuses.
Staff lists retain report details. NDJSON replaces private and undecided bodies, redacts public text
and uses the public ID for the reporter label. Both lists fetch one extra row to detect truncation.
Premium grants lock the account and extend the later of now and the current expiry.

Balance analytics cache one consistent snapshot per period in the process for ten minutes.
Concurrent misses can both compute a report. A cold request still runs eleven sequential queries
and a long log can exhaust the action deadline. Latency reports aggregate counts, weighted durations,
gauges and histogram buckets in SQL by action and by time step. Large scans still have the statement
deadline, and the result must fit the driver limit of 100,000 grouped rows.

`record_latency` takes a method, route pattern,
status and elapsed milliseconds for an eligible request. `flush_latency(now, sessions, players, memory_mb)` returns a worker action
for a nonempty minute. A shared slot serializes flushes. The first snapshot stores exact sample
percentiles. Further batches for the same minute, action, method and route add to that snapshot.
Both merged snapshots and reports estimate percentiles from the combined histogram and weight
means by request count. Replay supplies snapshots. It cannot measure wall time, demonstrate
a live app callback, or establish the accuracy of process metrics. Each flush samples signed-in sockets and distinct players together.
Memory is process RSS in MiB rounded to hundredths (Linux x86-64 statm, zero if unavailable),
in place of the original JavaScript heap measurement. There is no JavaScript event loop so lag stays zero.
Repeated flushes retain the peak of each gauge.

GET /admin/premium/purchases/:playerId is outside the server with payments. No website page calls it.

## Comparison limits

- The closed suite installs a Redis resolver lock. The database worker has no such lock to observe.
  It pays on the first due request, so that request's seed and event timing carry through the result
  and history. The malformed Redis loot steps belong to inventory.
- Simultaneous bets: the order of the players can differ in the simultaneous casino bets of `race-roulette-bets`.
  The worker delivers one action's bet and achievements together. The original can interleave both bet events
  before either achievement. Lists preserve the database's physical bet order within the round.
- The `seasons` recording has empty archive `leaderboard_ranks` because nobody opened a ranking
  before the merge. Here ranks are saved even without a prior page view or reward tiers.
  The merge stores 17 categories per archive and the account history returns them in
  `leaderboardRanks` for that recording. An earlier cached score in the original can also differ
  from the end-time score.
- The public live ranking of an ended season reflects remaining characters as portions commit.
  Archives and rewards retain end-time ranks. One very expensive transfer or a long lock wait
  can still exceed the deadline. Evaluation still grants all eligible prizes in one request.
- The value of a bet on red, black, odd or even is saved as it came. With more than 32 characters it doesn't fit, so both
  servers answer 500 and take no gold. If it was the first bet of a round, the original keeps the round that it has opened.
  Here the next visit or bet opens it.
- A character whose gold doesn't fit into the bank of the permanent one stays in the season on both servers. The entry in
  `errors` says `numeric value out of range` here. The original shows the text of its database driver.
- A new season shows its zones, recipes and bosses at once. The original keeps these lists for 24 hours, and preparing a
  season doesn't empty them. If somebody has opened such a page before, the characters of the new season miss them there
  until the next day.
- Fractional season overrides are stored with 16 significant digits. Season dates before 1970
  cannot be formatted by this server and creation returns 500 where the original accepts them.
- A failed flush or restart can lose pending latency samples.
