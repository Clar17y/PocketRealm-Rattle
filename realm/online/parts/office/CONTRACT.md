# Office

`handles` covers the 23 method and path pairs assigned to office. The app owns authentication,
the database role check, the season guard and field validation. These actions use its checked inputs,
the transaction clock and the request's random stream. Administrative changes include an audit entry.
Character creation, switching and the account archive page belong to entry.

Startup installs the private board and phase tables from the same schema as the trial.
No public table depends on this setup.

## The wheel

The board queues wagers by player. On a running round each wager takes `FOR SHARE` before its
player and bank. Other wagers can proceed. A draw takes `FOR NO KEY UPDATE` before reading the
roster, so it sees every committed bet. A clock tick skips a busy round and can retry next tick.
After waiting for another draw, a late request omits the bettors of an already paid round.
If payment becomes due while a wager waits for its player, the transaction restarts with the
draw locks. It never upgrades a shared lock. The advisory slot protects creation and turnover
when there is no running round to share. If a competing opener created the round while a wager
waited for the slot, the wager releases the slot and retries with the shared round lock.

A page reads a snapshot until it needs a new round, a phase message or settlement.
The worker then retries in write mode. Before crediting anyone it locks the current round, bettors
and banks and checks the entire roster. It draws one word, changes only an unresolved round,
writes all payouts including zero in one statement, then credits each winner and checks peak gold.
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

Closure saves scores, names, accounts and places in `rattle.season_board` in the same transaction,
including seasons without reward tiers. Ties follow descending byte order of player ID. Rewards
and merge require an ended season. For a season ended before the table existed the first evaluation
or merge builds the board from surviving players. Both operations read these saved places. A removed
character leaves a gap. Place zero marks an empty board and grants nothing. Evaluation upserts
hall entries for surviving winners, adds missing achievements and soulbound items to permanent
recipients and updates only existing archives.

Merge locks the season and its guild expeditions before players. It attempts the first character
and starts no further character at or after six seconds from action creation. The first pair waits with the
sender in the usual sorted player and bank locks. Later pairs lock players in byte order, followed
by their banks. If another transaction holds a player lock in a later pair, merge defers that
pair to avoid waiting out of order. A fresh statement
reads the balances and restrictions. Merge skips characters without permanent recipients
and those whose deletion is restricted by Arena history, roulette or an expedition launch.
The archive retains the seasonal skills, attributes, stats, combat templates, ranks and transfer log.
Permanent-template items go to the stash, seasonal-template items disappear. The transfer includes
gold, experience, level gains, achievements, crowns, bestiary records, permanent recipes and discoveries.
Only the active character pointer that still names the departing character changes.
Each request commits its transfers and audit together. When the sender merges, the permanent
recipient gets the audit, including later portions requested with the same seasonal identity.
Time or lock deferrals add a remaining count to `errors`. A partial merge leaves the season ended.
A clean merge locks the bots and their banks, then the guilds,
checks again for new expeditions, removes seasonal bots and guilds and archives the season.
A missed launch restarts the transaction.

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
status and elapsed milliseconds for an eligible request. `flush_latency(now)` returns a worker action
for a nonempty minute. A shared slot serializes flushes. The first snapshot stores exact sample
percentiles. Further batches for the same minute, action, method and route add to that snapshot.
Both merged snapshots and reports estimate percentiles from the combined histogram and weight
means by request count. Replay supplies snapshots. It cannot measure wall time, demonstrate
a live app callback, or establish the accuracy of process metrics. New snapshots use zero for
connection counts, event loop lag and memory until the host supplies those measurements.

## Comparison limits

- The closed suite installs a Redis resolver lock. The database worker has no such lock to observe.
  It pays on the first due request, so that request's seed and event timing carry through the result
  and history. The malformed Redis loot steps belong to inventory.
- In the simultaneous casino bets, player order can differ. The worker delivers one action's bet
  and achievements together. The original can interleave both bet events before either achievement.
  Lists preserve the database's physical bet order within the round.
- The `seasons` recording has empty archive `leaderboard_ranks` because nobody opened a ranking
  before the merge. Here ranks are saved even without a prior page view or reward tiers.
  The merge stores 17 categories per archive and the account history returns them in
  `leaderboardRanks` for that recording. An earlier cached score in the original can also differ
  from the end-time score.
- Merge uses one receipt and transaction per portion. Unexpected errors roll back that portion.
  The original commits each character separately. One very expensive character or a long lock wait
  can still exceed the deadline. Evaluation still grants all eligible prizes in one request.
- Fractional season overrides are stored with 16 significant digits. Season dates before 1970
  cannot be formatted by this server and creation returns 500 where the original accepts them.
- A failed flush or restart can lose pending latency samples.
