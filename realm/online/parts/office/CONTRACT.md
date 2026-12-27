# Office

`handles` covers the 23 method and path pairs assigned to office. The app owns authentication,
the database role check, the season guard and field validation. These actions use its checked inputs,
the transaction clock and the request's random stream. Administrative changes include an audit entry.
Character creation, switching and the account archive page belong to entry.

## The wheel

An advisory slot protects first creation and turnover across processes. Within a process the wheel
also has a board key. A page reads a snapshot until it needs a new round, a phase message or settlement.
The worker then retries in write mode. Before crediting anyone it locks the current round, bettors
and banks and checks the entire roster. It draws one word, changes only an unresolved round,
saves each payout including zero, then credits the sum per winner and checks peak gold.
A refused late bet that performed settlement keeps that settlement.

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
Production scheduling and the latency callback belong to the app.

## Seasons

The season row serializes administrative changes. Activation and closure also take a common slot.
Only an upcoming season with no content can be copied. Bootstrap checks mob zones and both recipe
material key spellings before copying the permanent catalog. A new ID map per table keeps foreign
keys local to the copy. Activation checks status, starter and content, then any other active season.
Closure cancels active events only in that season's zones. Archive and hall pages are public for
one hour in HTTP caches.

Rewards and merge require an ended season. The roster includes the permanent recipients.
Rank ties follow descending byte order of player ID. Reward evaluation upserts hall entries,
adds missing achievements and soulbound items, and updates only existing archives.
Merge reads standings before removing anyone. It skips characters without permanent recipients
and those whose deletion is restricted by Arena history, roulette or an expedition launch.
The archive retains the seasonal skills, attributes, stats, combat templates, ranks and transfer log.
Permanent-template items go to the stash, seasonal-template items disappear. The transfer includes
gold, experience, level gains, achievements, crowns, bestiary records, permanent recipes and discoveries.
Only the active character pointer that still names the departing character changes.
A partial merge leaves the season ended. A clean merge removes seasonal bots and guilds and archives it.

## Support, premium and reports

The ticket and its event are written together. Updates lock the ticket before comparing statuses.
Staff lists retain report details. NDJSON replaces private and undecided bodies, redacts public text
and uses the public ID for the reporter label. Both lists fetch one extra row to detect truncation.
Premium grants lock the account and extend the later of now and the current expiry.

Balance analytics read one consistent snapshot. `record_latency` takes a method, route pattern,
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
- The server has no Redis leaderboard cache. For reward seasons it reconstructs ranks from locked
  rows. For seasons without tiers it leaves archive ranks empty. Previously cached scores, including
  ranks after a partial merge, can differ. The worker uses one receipt for the request. It handles
  the known per-character failures before transfer. An unexpected database error rolls back the
  request together, whereas the original commits each character separately.
- In the finale, the people part's Arena challenge returned 500 before saving a match. Without
  that foreign key the merge accepts the fighter as well as the free character, so the response,
  audit, transferred rows and fighter's archive differ. The office trial creates both match and
  roulette history directly and checks that neither restricted character transfers.
- Phase announcements and pending latency samples are process-local. A failed flush or restart
  can lose samples. The receipt protects committed money and archive changes.

Exchange and roulette betting require a town. A missing player or absent zone returns 400 NO_ZONE.
Season merge locks active expeditions before players and seasonal guilds, then checks for newly launched
expeditions before any transfers. A missed launch restarts the transaction.
