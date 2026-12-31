# Awards

`onlineawards` handles 16 routes. For writes on these routes the worker locks the player within the transaction.
A refused purchase rolls back its debit, purchase row and effects. Messages leave only after commit.

## Quests

- `GET /quests` uses a read-only snapshot for a current board. A missing state or overdue reset starts
  the action again under the player lock. The first board read after UTC midnight expires open dailies
  and resets the bonus and reroll allowance. Until then, completed dailies remain
  claimable if the season check passes.
  The first read since Monday at 00:00 UTC also replaces the weekly quest. Skipping several days issues one batch.
  Daily assignments use rising millisecond timestamps in reverse display order. A new weekly
  in the same reset has the earliest time. The batch fits before the next UTC midnight.
  Reads use descending time and bytewise ID.
- `quests::open` selects the three dailies from the player's unlocks. Its level input is limited to
  1 through 100, preserving the reward bracket. Only the shuffle, prizes and optional prefix consume
  draws on an ordinary day. A weekly reset then draws one template and its prize.
- `POST /quests/:id/reroll` requires an active quest, excludes unexpired keys assigned this period
  at the same cadence, then checks the stored allowance. After midnight an unused reroll lasts
  until the first board read resets the count. The new row retains the old expiry. An online
  board can have extra rows. Single draws use the kernel's terms reproduced for these partial boards.
- In a shared world each reroll must delete exactly one active quest of the player or one active contract of
  the guild. Losing the target returns 400 `QUEST_NOT_ACTIVE` or `INVALID_CONTRACT` and rolls back the
  whole action, including the token debit and shop purchase for a contract.
- `POST /quests/:id/claim` pays a completed quest once. `POST /quests/bonus` checks prior payment,
  presence of dailies and whether all are claimed, in that order. A new state row survives even
  a refusal. The reward is five plus half the character level rounded down.

## Achievements, titles and tokens

- The achievements list and unclaimed count use the badge catalog. Only the list reads the 55 metrics
  from `onlineprogress`. For locked secrets the list hides the title and description but shows the goal and progress.
  A claim must identify a known, unlocked and unclaimed badge.
  Its claim marker, points, turns and legendary item are atomic.
  A nonempty title must be an unlocked badge with a title reward. An empty string and null
  are stored and returned distinctly. A clear with no player fails with HTTP 500.
- The shop checks the enabled item, balance, weekly and lifetime limits, and active buffs before
  applying an effect. Travel checks recovery, expedition and bag load. Rerolling a guild contract
  requires the locked guild and an officer or leader. Prestige purchases use achievement notifications.
  An Attribute Reset Scroll also takes off all worn gear that asks for points, see
  [Gear that asks for an attribute](../../NUMBERS.md#gear-that-asks-for-an-attribute). It asks for none unless
  somebody raises its two numbers in the shared table.
- The app checks the administrator's role. A grant increments the token balance and writes an audit
  entry in the same transaction.

## Rankings and weekly crowns

- All 28 categories share their score definitions between display and snapshots. Category ranks
  sort by score then bytewise ID, both descending. Collectors exclude bots and sort by total,
  gold, silver and bronze descending, then username and player ID in ascending order.
  Names follow the original's `localeCompare`: underscore, digits, then letters, where small and capital
  letters only decide between names that are otherwise equal, small first. Player names hold no other characters.
- SQL ranks the requested board, counts it and selects at most 25 entries plus the viewer if
  outside that page. Centered pages use the same bounds as the pure rule. Only the viewer's
  own category rank contains the private ID and administrator flag. The public summary shows
  up to three collectors and the permanent leaders for weekly XP, kills, PvP rating and casino profit.
  The summary gives the calculation time or `null` if both lists are empty.
  The original gives the last successful refresh time for permanent boards or `null` if none is recorded.
  Each query selects only its category's source. The summary takes the best gain per category in
  one statement without computing full ranks.
  A live board of an ended season reflects the remaining players as merge portions commit.
- Startup installs `rattle.week_jobs` and `rattle.week_scores`. Use `trial/receipts.sql` if
  installation fails. Each minute the production scheduler submits `weekly_tick(now_ms)` to the
  board. On success the app submits the jobs from `weekly_pieces(&done)` one at a time. A failed job
  lets the next run. A full board defers the rest. The app publishes live messages after commit.
  The trial submits plans at a fixed time and checks the messages.
- Weekly writers share one advisory lock. A tick does nothing if the lock is busy or its week has passed.
  The first tick that gets the lock for the current week and commits registers that Monday.
  Registration fixes the permanent and active seasonal realms and all categories, including empty ones.
  Each piece saves current scores, crowns, badge changes and its completion count in one transaction.
  Completed pieces keep their scores.
  Gains up to the actual sampling time count toward the previous week, even after a late restart.
- A piece can be retried every minute, but only in its own week. Registration closes older unfinished jobs
  without paying crowns for them or sending a world message for those weeks. With error
  logging enabled, the worker logs `background weekly-piece/JOB 500 closed` once per
  closed job after commit. The tick deletes jobs from
  `rattle.week_jobs` dated before the preceding Monday. After a gap the next successful piece sets
  a new baseline for its realm and category. Crowns are possible the following week.
- On startup the original schedules an immediate run only in Monday's first two UTC minutes.
  A timer already set can fire later. Skipping a week leaves the undated Redis baseline in place,
  so the board keeps counting. The 14-day snapshot marker can still allow crowns the following Monday.
  Here only scores from the preceding Monday's baseline can yield crowns. A skipped week has no baseline.
- The minute tick runs an hourly sweep. A full batch of 20,000 obsolete scores schedules another
  batch at the next tick, even without weekly work. Only an exhausted sweep waits another hour.
  It preserves the baseline of the preceding Monday and every newer score.
- Weekly ranks require a matching baseline and a positive gain. Character and skill level boards
  compare XP. Only PvP includes bots in the top 500 gains. The job removes bots before ranking
  those gains. At most five players at competition ranks one through three earn crowns per board.
  Ties share the rank. Guilds receive no crowns.
  The job locks tentative winners and requests a retry if a new winner appears while locking.
  Only inserted crowns trigger group badge checks. If the week earned crowns, the final
  piece tries to post one world message. A local SQL refusal leaves the payout intact. A
  lost COMMIT reply uses the ordinary receipt protocol.

## Weekly crowns in a shared world

With `SHARED_WORLD=1` a tick first decides whose crowns they are. It asks Redis only until the pieces of the week exist.

1. **The pieces exist.** Any of our servers goes on with them. A row in `rattle.cooldowns` expiring next Monday
   allows crowns for all realms (`awards:crowns`) or for one realm (`awards:crowns:REALM`).
2. **No start scores of the last Monday.** This server can't give crowns. It saves new start scores at once.
3. **Before 00:15 UTC on Monday** it waits for the original. Until the new start scores are saved, the weekly boards are empty.
4. **`leaderboard:weekly_job_ran:MONDAY` exists and every realm has a crown for the past week.** It only saves new start scores.
5. **The job has run, but a realm has no crown.** The original may have lost that realm's mark. This server takes the lock
   and records which realms lack crowns together with the pieces. Even after a restart it gives crowns only in those realms.
   The marks stay, because the original has
   just written them for the next Monday. That week it gives the crowns itself again. The same points can count for two weeks here.
   If nobody gained anything, the original rightly gave no crowns, and what players gain before this look earns them for the quiet
   week. If this server starts in the middle of the week, it counts everything up to then for the past week, and the original counts
   what was gained since Monday again for the next one. Each week still has only one set of crowns. Conversely, if the
   original gave crowns and this server saves its baseline later, gains in between can miss both weeks here.
6. **Otherwise** it takes `leaderboard:weekly_job_lock:MONDAY` for 600 seconds, looks again whether the job has run, deletes
   `leaderboard:weekly_snapshot:REALM` of all realms, and saves the pieces together with the row. Then it gives the lock back,
   and the pieces give the crowns. Without these marks an original gives no crowns for this week. They go before the first crown,
   so a server that stops in the middle can't lead to a second winner.

A piece gives no crowns if its category already has some for this week and realm. They can only come from another server,
even if Redis has forgotten it.
Without Redis the decision waits for the next tick. If nobody knows whether the pieces were saved, the lock runs out by itself.

## Kept rankings

`RANKING_SECONDS` (0 to 900, default 60) sets the refresh interval for the summary, the
collectors board and each category page by period and season. The original tries to refresh category
boards after 15 minutes but can serve older scores. We use 0 for replay to calculate every answer.

1. **Age.** It counts from before the first statement of the calculation. At that age the next request
   tries to refresh the page. If the database refuses the read, the last public page kept for that board can still
   answer with its original time. The log names the refusal if errors are enabled. The next request tries again.
   A weekly page or the summary does not outlive its week in this way. Without a usable page
   the error stands. Zero disables storage. A payout of crowns and the end, evaluation or merge of a
   season empty the store, and a calculation that began before that is not kept. Another process on the
   same database doesn't notice and can still serve its own pages.
2. **Nobody's page.** It is calculated without a viewer, so it is the answer for somebody who isn't signed in.
   It never holds a player ID, an administrator flag or the viewer's rank. A centered page and the
   viewer's rank come from one fresh ranking query. The original reads category ranks and pages
   separately, so a Redis refresh can fall between them. Here the viewer's rank can be newer than
   the cached top page. The website highlights the row at that rank. It can mark another player
   until the website loads fresh data. If a top page or private rank read is refused, a fallback page
   has a null rank. A signed-in centered request never falls back to a top page. Without a
   viewer, `around_me` requests the top page.
3. **Bound.** At most 256 pages of at most 25 entries. After that a new page takes the place of the oldest.
   Each calculation checks once for players or guilds in the requested season. A signed-in request can
   check twice. A zero byte in the ID skips the query. Empty seasons cannot evict pages because we never cache them.
4. **One worker for each key.** A fresh public hit asks no statement and has no board key. It needs a free worker
   for a moment only, and several can run at once. The category list also has no key. Other ranking requests share
   `awards/rankings` and run one at a time per process.
   The weekly job and the end, evaluation and merge of a season share `awards/work`.
   Visitors can fill the shared queue and delay weekly work until a later tick.
   With fewer than three `WORKERS`, one job on each of these two keys can keep everybody else waiting.
5. **No lock during a calculation.** Waiting requests for the same top page check the cache again.
   They skip the calculation only while the page remains available and fresh.

A signed-in request for a top page can fill the public cache. It calculates the viewer's rank separately.
Each process allows four requests per player for their own crowns and for the ranking of a category, including a running one.
The public summary and the list of categories take none of these places.
The next gets HTTP 503 with `BUSY` immediately. A queue timeout also gives 503 `BUSY` and adds `Retry-After: 1`.

## Measured ranking cost

From the record [scale-sample.json](../../../../online/server/results/scale-sample.json), measured with
`trial/awards_scale.py`, today's mode `weekly`, at revision `2e673563`. The record has the digests of the logs, and
the revision is our own statement. The record gives one sample per size. No page was kept.
The first Monday saves the baselines. The second also pays crowns.

| Characters | Public summary | First Monday | Second Monday |
| ---: | ---: | ---: | ---: |
| 1,000 | 64.8 ms | 3.386 s | 5.057 s |
| 5,000 | 657.6 ms | 15.680 s | 23.818 s |
| 20,000 | 2,423.5 ms | 43.947 s | 75.229 s |

Each character has 14 skills, one bestiary entry, two boss round records, three bets,
one rating and one crown.

## Checks

The pure rules specify the exact bonus and centered page start. SQL, HTTP, recovery and clock
dispatch lie outside those proofs. Unit tests exercise routes, clock boundaries, page limits and
the minimum and maximum rewards generated at each level bracket.

- `trial/awards.py` covers progress, concurrent claims and resets, balances, titles, seasonal ties,
  duplicate jobs and three lost COMMIT cases on purchases.
- `trial/awards_review.py` checks transfer size, tied collectors, partial failure, late recovery with
  a lost COMMIT reply, two processes, a piece that still fails on the next Monday and multi-batch cleanup.
- `trial/awards_kept.py` checks locked tables, invented seasons, privacy, expiry, refused reads, recovery, shared calculations,
  the limit per player, season steps and a payout.
- `trial/shared_world.py crowns` checks that nobody decides about a week without Redis, and that a category with crowns from
  another server gets no more. `mondays` plays three Mondays: this server alone, the original first without marks, and the
  original with its new marks.
- `seasonal` recovers both seasonal XP categories while leaving a crowned permanent realm alone.
  `interrupted_week` stops the server between admission and payment, removes the original's completion
  flag and checks the same outcome after a restart.
  `daily` and `contract` replace the target during a reroll and check the refusal, rollback and next successful purchase.
- `trial/awards_flood.py` runs the weekly job and ends a season while one address requests the summary
  and category boards.
- `trial/awards_scale.py` checks 28 scores, private and centered ranks, summary and weekly jobs
  on up to 20,000 characters. The trial launches eight ranking reads, waits for one
  blocked session, times a turn read and checks all eight replies.
  The default pages run seeds just the five weekly baselines it reads. Add `weekly` after the size
  to run the longer two-Monday stress test, or `end` for all 25 seasonal categories across restarts.

## Replay boundaries

- The reference clock gives every newly generated quest the same timestamp. The three daily
  assignments use successive milliseconds so their times differ from the frozen clock.
- With distinct creation times the original lists a new weekly first and the dailies in reverse draw order.
  It leaves ties unordered. Here the dailies follow draw order and the new weekly comes last.
- In `tavern`, personal badge events arrive before the earlier zone discovery chat while the app
  resolves membership. This difference concerns message delivery outside this part.
