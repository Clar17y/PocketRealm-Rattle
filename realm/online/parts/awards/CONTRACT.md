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
  Requests read current SQL data with no process cache and can be fresher than Redis. Refresh
  timestamps use the request clock. An empty summary has a null timestamp.
  A shared worker-board key serializes category, collector and summary reads and weekly scoring
  within the server. Season end, evaluation and merge use the same key when queued because
  they may build missing standings. Other actions can still run.
  Each query selects only its category's source and calculates the page and private rank together.
  The summary takes the best gain per category in one statement without computing full ranks.
  A live board of an ended season reflects the remaining players as merge portions commit.
- Install `rattle.week_jobs` and `rattle.week_scores` from `trial/receipts.sql`. Once per minute
  submit `weekly_tick(now_ms)` to the board. On success submit the actions from `weekly_pieces(&done)`
  one at a time, continuing past failures. Deliver their live messages after commit. The application and trial both drive
  this sequence.
- Every tick may register this Monday if it has no plan yet. An older pending week runs first.
  The next tick after its completion can open the current plan. Weeks with no plan and no tick
  are never fabricated. Registration fixes the permanent and active seasonal realms and all categories,
  including empty ones. One advisory slot serializes writers. Each piece saves current scores,
  crowns, badge changes and its completion count in one transaction. Completed pieces keep their scores.
  Gains up to the actual sampling time count toward the previous week, even after a late restart.
- The original admits only during Monday's first two UTC minutes. Missing that window leaves the
  undated Redis baseline in place, so the board keeps counting. The 14-day snapshot marker can
  still allow crowns the following Monday. Here a late tick creates the dated baseline, and only
  an exact preceding Monday can yield crowns. A completely skipped week has no such baseline.
- The minute tick runs an hourly sweep. A full batch of 20,000 obsolete scores schedules another
  batch at the next tick, even without weekly work. Only an exhausted sweep waits another hour.
  It preserves the preceding baseline of the oldest pending plan and every newer score.
- Weekly ranks require a matching baseline and a positive gain. Character and skill level boards
  compare XP. The job scans the first 500 gains before removing bots and awards at most five
  crowns at competition ranks one through three. Ties share the rank. Guilds receive no crowns.
  The job locks tentative winners and requests a retry if a new winner appears while locking.
  Only inserted crowns trigger group badge checks. The final piece writes a single world message
  when the week earned any crowns. A lost COMMIT reply uses the ordinary receipt protocol.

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
  a lost COMMIT reply, two processes, catch-up after a missed Monday and multi-batch cleanup.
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
