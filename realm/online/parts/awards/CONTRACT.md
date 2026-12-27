# Awards

`onlineawards` handles 16 routes. All changes use the caller's transaction and the worker's player lock.
A refused purchase rolls back its debit, purchase row and effects. Messages leave only after commit.

## Quests

- `GET /quests` uses a read-only snapshot for a current board. A missing state or overdue reset starts
  the action again under the player lock. UTC midnight expires open dailies and resets the bonus and
  reroll allowance. Monday also replaces the weekly quest. Skipping several days issues one batch.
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
  A title can be cleared or set to an unlocked badge with a title reward.
- The shop checks the enabled item, balance, weekly and lifetime limits, and active buffs before
  applying an effect. Travel checks recovery, expedition and bag load. Rerolling a guild contract
  requires the locked guild and an officer or leader. Prestige purchases use achievement notifications.
- The app checks the administrator's role. A grant increments the token balance and writes an audit
  entry in the same transaction.

## Rankings and weekly crowns

- Category boards use descending score and descending bytewise ID within the requested realm.
  All 28 categories, including guilds, use the same definitions for display and snapshots.
  Pages contain up to 25 entries and can center on the viewer. Only the viewer's own category
  rank includes the private ID and admin flag. Lifetime collectors exclude bots and sort by total,
  gold, silver, bronze and then username. The public summary shows up to three collectors and the
  permanent realm's leaders for XP, kills, PvP rating and casino profit.
- The host needs to call `onlineawards::weekly(now_ms)` each minute and submit the returned action
  through the board. Only the trial drives it here. The window is Monday 00:00 through 00:01 UTC.
  A single advisory slot serializes jobs. Permanent and active seasonal baselines go into
  `rattle.week_scores`. The job creates this private table on first use and retains two weeks. A marker covers empty realms
  and prevents another job from replacing the same baseline.
- Weekly ranks require a matching baseline and a positive gain. Character and skill level boards
  compare XP. For each non-guild category and realm the job scans the first 500 entries, removes
  bots and awards at most five crowns at competition ranks one through three. Tied winners share
  the rank. The job locks tentative winners, rechecks the set and retries if another player is needed.
  Newly inserted crowns trigger group badge checks and one world message for the whole batch.
- Rankings read current SQL data. They can reflect changes sooner than the original Redis cache.
  Refresh timestamps use the request clock. An empty public summary has a null timestamp.
  Collector names use bytewise comparison, which can differ from locale ordering for mixed case
  or accented names. No weekly baseline means no weekly entries or payouts.

## Checks

The pure rules specify the exact bonus and the centered page start. The database adapter, HTTP
mapping, clock dispatch and SQL are outside those proofs. Unit tests cover route ownership, clock
boundaries, page limits, bonus arithmetic and reroll terms across level brackets.
`trial/awards.py` checks progress, simultaneous claims and resets, multi-player balances, tied
rankings, seasonal crown limits, duplicate jobs and three connection failures at COMMIT.

## Replay boundaries

The recordings include other parts of the server. Keep these differences visible in comparisons.

- In `overview`, rounds has no handler for the event list, so the expected event is absent
  on the subsequent detail read. Neither request reads the rankings.
- In `questing`, battle omits “Tough” from two initial monster names and the corresponding logs.
  Two exploration results assign loot templates and quantities to new item IDs in a different
  order. Four crafting responses return the same item IDs in a different inventory order.
  Two Arena challenges return 500 and roll back, leaving their expected quest and badge rows
  absent. The progress trial exercises the defender's two wins and damage separately.
  It does not establish where the Arena transaction fails.
- In `tavern`, the app waits for zone membership before delivering discovery chat. Two personal
  badge events reach the same player first. Only message order differs.
