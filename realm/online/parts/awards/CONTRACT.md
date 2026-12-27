# Awards

`onlineawards` handles 16 routes. All changes use the caller's transaction and the worker's player lock.
A refused purchase rolls back its debit, purchase row and effects. Messages leave only after commit.

## Quests

- `GET /quests` uses a read-only snapshot for a current board. A missing state or overdue reset starts
  the action again under the player lock. UTC midnight expires open dailies and resets the bonus and
  reroll allowance. Monday also replaces the weekly quest. Skipping several days issues one batch.
  Daily assignments use rising millisecond timestamps in reverse display order. A new weekly
  in the same reset has the earliest time. The batch fits before the next UTC midnight. Reads use descending time and bytewise ID.
- `quests::open` selects the three dailies from the player's unlocks. Its level input is limited to
  1 through 100, preserving the reward bracket. Only the shuffle, prizes and optional prefix consume
  draws on an ordinary day. A weekly reset then draws one template and its prize.
- `POST /quests/:id/reroll` requires an active quest, excludes the current period's keys of its
  cadence, then checks the once-a-day allowance. The new row retains the old expiry. An online
  board can have extra rows. Single draws use the kernel's terms reproduced for these partial boards.
- `POST /quests/:id/claim` pays a completed quest once. `POST /quests/bonus` checks prior payment,
  presence of dailies and whether all are claimed, in that order. A new state row survives even
  a refusal. The reward is five plus half the character level rounded down.

## Achievements, titles and tokens

- The achievements list and unclaimed count use the badge catalog and the 55 metrics from
  `onlineprogress`. Secret details stay hidden until unlocked. A claim must identify a known,
  unlocked and unclaimed badge. Its claim marker, points, turns and legendary item are atomic.
  A nonempty title must be an unlocked badge with a title reward. An empty string and null
  are stored and returned distinctly. A clear with no player fails with HTTP 500.
- The shop checks the enabled item, balance, weekly and lifetime limits, and active buffs before
  applying an effect. Travel checks recovery, expedition and bag load. Rerolling a guild contract
  requires the locked guild and an officer or leader. Prestige purchases use achievement notifications.
- The app checks the administrator's role. A grant increments the token balance and writes an audit
  entry in the same transaction.

## Rankings and weekly crowns

- All 28 categories share their score definitions between display and snapshots. Category ranks
  sort by score then bytewise ID, both descending. Collectors exclude bots and sort by total,
  gold, silver and bronze descending, then username and player ID in ascending byte order.
  Byte order can differ from locale order for mixed case or accents.
- SQL ranks the requested board, counts it and selects at most 25 entries plus the viewer if
  outside that page. Centered pages use the same bounds as the pure rule. Only the viewer's
  own category rank contains the private ID and administrator flag. The public summary shows
  up to three collectors and the permanent leaders for weekly XP, kills, PvP rating and casino profit.
  The refresh time is the moment of the calculation. An empty summary has a null timestamp.
  Each query selects only its category's source. The summary takes the best gain per category in
  one statement without computing full ranks.
  A live board of an ended season reflects the remaining players as merge portions commit.
- Install `rattle.week_jobs` and `rattle.week_scores` from `trial/receipts.sql`. Once per minute
  submit `weekly_tick(now_ms)` to the board. On success submit the actions from `weekly_pieces(&done)`
  one at a time, continuing past failures. Deliver their live messages after commit. The application and trial both drive
  this sequence.
- The first tick of a week registers its Monday, however late. Weeks without a tick are never
  fabricated. Registration fixes the permanent and active seasonal realms and all categories,
  including empty ones. One advisory slot serializes writers. Each piece saves current scores,
  crowns, badge changes and its completion count in one transaction. Completed pieces keep their scores.
  Gains up to the actual sampling time count toward the previous week, even after a late restart.
- A piece can be tried again every minute, but only in its own week. The first tick of the next week
  closes what is still open as failed: no crowns for it, no world message for that week, and one log line
  `background weekly-piece/JOB 500 closed` without names. `rattle.week_jobs` shows the realm and the
  category of that job for one more week. The new week starts in the same tick. A category that failed
  has no baseline for the new week, so it pays again one Monday later.
- The original admits only during Monday's first two UTC minutes. Missing that window leaves the
  undated Redis baseline in place, so the board keeps counting. The 14-day snapshot marker can
  still allow crowns the following Monday. Here a late tick creates the dated baseline, and only
  an exact preceding Monday can yield crowns. A completely skipped week has no such baseline.
- The minute tick runs an hourly sweep. A full batch of 20,000 obsolete scores schedules another
  batch at the next tick, even without weekly work. Only an exhausted sweep waits another hour.
  It preserves the baseline of the preceding Monday and every newer score.
- Weekly ranks require a matching baseline and a positive gain. Character and skill level boards
  compare XP. The job scans the first 500 gains before removing bots and awards at most five
  crowns at competition ranks one through three. Ties share the rank. Guilds receive no crowns.
  The job locks tentative winners and requests a retry if a new winner appears while locking.
  Only inserted crowns trigger group badge checks. The final piece writes a single world message
  when the week earned any crowns. A lost COMMIT reply uses the ordinary receipt protocol.

## Kept rankings

`RANKING_SECONDS` (0 to 900, default 60) is the time that this process keeps a finished page: the
summary, the crowns, and each category with its period and season. The original's boards in Redis are up
to 15 minutes old, so these are never older. With 0 every question is calculated. That is the value for
the comparison with the original. These rules hold for every value:

1. **Age.** It counts from before the first statement of the calculation. A page that has reached
   `RANKING_SECONDS` is never given out. A payout of crowns and the end, evaluation or merge of a season
   empty the store, and a calculation that began before that is not kept. Another process on the same
   database doesn't notice. It can give out its own pages until they reach that age.
2. **Nobody's page.** It is calculated without a viewer, so it is the answer for somebody who isn't signed in.
   It never holds a player ID, an administrator flag or an own place. The own rank and the page around
   it come from their own statement at the time of the question. The original takes both from one
   refresh. Here the own rank can be newer than the page beside it. The website marks the row with
   that rank as the player's own, so for at most `RANKING_SECONDS` the mark can be on a neighbour.
3. **Bound.** At most 256 pages of at most 25 entries. After that a new page takes the place of the oldest.
   A season without characters and guilds costs one small statement and leaves no page, so invented
   names can't push out real ones.
4. **Two workers at most.** A kept answer asks no statement and has no board key. It needs a free worker for a
   moment only. All other ranking questions share the key `awards/rankings`, so one worker answers them.
   Weekly pieces and the end, evaluation and merge of a season share `awards/work`. Visitors can't hold those up.
5. **No lock during a calculation.** The store is locked only to look or to put. Equal questions that wait
   look again when their turn comes, so one calculation answers all of them.

A question for the own place costs as much as a page and helps nobody else. Four of them can wait for each player.
The next one gets HTTP 503 with `BUSY` at once. Other questions can still outwait the patience
of the board when a calculation is slow. They get the same answer then.

## Measured ranking cost

One HTTP read per case on a shared PostgreSQL 16 trial host, milliseconds. The range covers
all 28 signed-in categories. XP is the public page, weekly is the character level gain page,
and summary includes weekly leaders and crown collectors. These are observations under variable
load. They exclude fixture insertion and the two weekly jobs.

| Characters | Category range | Public XP | Centered XP | Centered crowns | Weekly | Summary |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1,000 | 3.5 to 466.2 | 173.3 | 300.2 | 136.9 | 80.1 | 64.8 |
| 5,000 | 14.2 to 799.6 | 49.9 | 38.3 | 55.7 | 303.3 | 657.6 |
| 20,000 | 11.6 to 2,473.6 | 249.4 | 1,025.1 | 245.1 | 1,217.6 | 2,423.5 |

Each character has 14 skills, one bestiary entry, two boss round records, three bets,
one rating and one crown. In the 1,000-character run, eight simultaneous ranking requests
waited behind a held crown table. Only one worker waited on that lock. A turn read took
6.91 ms alone and 9.57 ms during the overlap. Ranking requests can still exhaust their own
queue patience when a calculation is slow.

## Checks

The pure rules specify the exact bonus and centered page start. SQL, HTTP, recovery and clock
dispatch lie outside those proofs. Unit tests exercise routes, clock boundaries, page limits and
the minimum and maximum rewards generated at each level bracket.

- `trial/awards.py` covers progress, concurrent claims and resets, balances, titles, seasonal ties,
  duplicate jobs and three lost COMMIT cases on purchases.
- `trial/awards_review.py` checks transfer size, tied collectors, partial failure, late recovery with
  a lost COMMIT reply, two processes, a piece that still fails on the next Monday and multi-batch cleanup.
- `trial/awards_kept.py` checks kept pages: locked tables, invented seasons, the first visitor's data, the age,
  a shared calculation, the places of one account, season steps and a payout.
- `trial/awards_flood.py` runs the weekly job and a season end while one address asks for all boards.
- `trial/awards_scale.py` checks 28 scores, private and centered ranks, summary and weekly jobs
  on up to 20,000 characters. A held table forces eight reads to overlap an ordinary turn read.
  The default pages run seeds just the five weekly baselines it reads. Add `weekly` after the size
  to run the longer two-Monday stress test, or `end` for all 25 seasonal categories across restarts.

## Replay boundaries

- The reference clock gives every newly generated quest the same timestamp. The three daily
  assignments use successive milliseconds so their times differ from the frozen clock.
- In `questing`, two exploration responses assign the loot templates and quantities to
  different new item IDs. In `tavern`, personal badge events arrive before the earlier
  zone discovery chat while the app resolves membership. These differences concern
  inventory assignment and message delivery outside this part.
