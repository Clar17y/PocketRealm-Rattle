# The player in position 26 still has a rank

We opened a private game with 26 supplied characters in a browser window 360 pixels wide and signed in as the player in last place. Top 25 left that player out of the list but showed **Your rank #26** above it. View my rank moved the list so that the player appeared in it. On the Total Kills board for friends the same character was **Unranked**, because they had no bestiary entry yet. A player with an entry and zero kills does get a position. We did not record this browser session. The [private HTTP check](rank_restart.json) repeats the case with 26 supplied characters.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Ranking library](../src/lib.rt) · [Committed scores](../../app/src/rankings.rt) · [Page](../../app/src/rank_page.rt) · [Build record](build.json)

## What a tie means

The [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.ts) keeps scores in Redis, which gives players with equal scores different positions. It orders them by player ID, and the leaderboard reads that order backwards. Players in a private game are numbered in the order they were listed when it was created. The same rule therefore puts the later player first. The native game compares the scores as exact whole numbers. Character Level gets no extra tie-break by experience or name.

With at most 25 visible players, both views fit in one window. With more players, the centered view aims to place twelve rows above the viewer and twelve below. At either end it moves the window back onto the list. Without a recorded score, the viewer gets the top window and no invented position.

## Scores and privacy

The [original creation service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts#L160-L167) starts all fifteen skills at level one. The original leaderboard gives fourteen of them a separate category. Jewelcrafting contributes to the sum. The first three boards are Character Level, Total XP and Total Skill Level. Total Kills completes this release's eighteen categories.

Total Kills adds the kills in the bestiary for every monster, with and without a name prefix, and counts none of them twice. Losing a direct encounter can create an entry with zero kills. A lost ambush alone cannot. Training fights do not count, and neither do room defeats that earn no bestiary credit.

Every page is built for the signed-in player. If either of two players has blocked the other, neither appears in the other's rankings, and the positions are counted without them. The Friends view keeps only accepted friends and the player. A pending request does not make anyone visible as a friend. The original leaderboard has no blocking and no Friends view. We added both for private groups, so the comparison with the original cannot test them. Our own tests do. Whoever controls the game's files can still read and change everything in them. Only local accounts exist. The page reads the current saves, while the original refreshes its leaderboard in the background. These results contain no past seasons, weekly awards, crowns, bots, guild totals, arena ratings, casino scores or boss damage.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Service comparison](rank_replay.json) | 18 metrics, 1,151 personal scores and 1,288 boards including 52 with supplied visibility |
| [Exact integer model](rank_replay.json) | 11 scores and 180 boards |
| [Combined windows](rank_replay.json) | 734 Top 25 and 734 My Rank, 245 off-screen viewers and 25 absent viewers |
| [Probe comparison](rank_replay.json) | 2,683 rows including 3 invalid metrics and 50 invalid rosters, 18 negative controls |
| [Private forecasts](rank_restart.json) | 176 views with 1,496 rows across 17 checkpoints and 16 page corruption checks |
| [Private HTTP](rank_restart.json) | 190 pages, 12 committed writes and 49 refusals |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The [reference script](../../checks/rank-reference.mjs) runs the pinned original ranking code on data held in memory. No Redis server ran, so the order of equal scores comes from our model of it. The [comparison](../../checks/rank_replay.mjs) counts four kinds of cases separately: calls to that original code, very large scores checked against an exact whole-number model, invalid input, and blocks or friendships that we supplied.

The [HTTP driver](../../checks/rank_restart.py) starts new players, earns experience through real actions and checks the pages of both. It covers a completed action, an old form, friendship, blocking, private sessions, a supplied larger group, a title change and a restart. It checks the rows, the number of ranked players, the player's own rank and score above the list, and that reading a page or refusing a request leaves the saves unchanged.

The Friends page now reads levels from the same data as the rankings. We therefore check that page and its search with three supplied players at levels 1, 10 and 100, before and after one of them reaches level 2, and again after a restart. Two of them then exchange letters. After every letter sent, opened or deleted, both read the rankings, and the number of unread letters in the Mail link has to be right.

One conflict got past the first version. The game refused to show rankings after somebody replaced a campaign or the group file, but with an unexpected mailbox file it still showed a page with the old unread count. It now checks that file too. We tried eight such changes, including a player's file replaced by another with the same revision, an older group file, and a damaged or missing file of another player. Each gives a signed-in request the status 503 and then **stops the game for everyone in the group**, because the running game can no longer trust what it holds in memory. With a damaged or missing file it does not start again either. Once the last saved file is back, it starts and shows the same rankings. A request without a session gets 403 before any private data is read. These checks assume a single server process that holds the directory lock.

For the layout we opened the real private page with its credentials and live form targets removed. Nothing overflowed sideways. We did not record that check either, and it says nothing about access control. The private HTTP tests cover the real actions.

## Proof coverage

The first rule build needed termination measures for adding skill levels and counting higher-scoring players. The [two measures](../proofs/Invariants.antt) decrease with the remaining slice. The named obligations cover the score of every category, the order of two entries, the position of one entry, visibility and the bounds of the window. [`board` and `rank`](../src/lib.rt), which count the players and put a page together, have no such clauses. That each position is used once, that no row is missing and that the page shows the right window rests on the [unit tests](../src/tests.rt) and the comparisons above. Nothing here proves that every campaign is summarized correctly or that the browser shows the correct player. All sixteen new deliberate faults were refused, ten of them with at least one concrete example from the solver.

## Measured cost

The measured build took 417.84 seconds with the existing compiler and cache and reached 7,050,624 KiB. All 685 tests across 50 targets passed, including 236 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 2,711,232-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 824 inputs and the records of the [rankings](rank_replay.json), [private game](rank_restart.json) and [earlier path](arrival_compare.json) checks.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 43 parts and ran up to 3 at once. They finished in 1,870.00 seconds. Added together, the parts ran for 5,555.13 seconds. The largest process reached 1,576,528 KiB. Together they rejected all 361 deliberate faults across the native game and completed the historical replays with the same executable.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/standings_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Party level Top 25 (ms) | 128 | 0.9040 | 1.1142 | 0.9159 | 1.2149 |
| Party XP Top 25 (ms) | 128 | 0.9108 | 1.1428 | 0.9331 | 1.1528 |
| Party XP My Rank (ms) | 128 | 0.9226 | 1.2103 | 0.8902 | 1.1403 |
| Friends XP Top 25 (ms) | 128 | 0.8757 | 1.0889 | 0.9082 | 1.1521 |
| Friend's XP My Rank (ms) | 128 | 0.8963 | 1.1054 | 0.8948 | 1.1904 |
| Party kills (empty) (ms) | 128 | 0.8753 | 1.0954 | 0.8869 | 1.0740 |
| Ready (ms) | 8 | 22.7275 | 29.6176 | 23.6529 | 24.9753 |
| First login page (ms) | 8 | 23.1123 | 31.4580 | 24.0772 | 26.4572 |
| Process elapsed (ms) | 8 | 644.5443 | 680.3970 | 655.3780 | 674.8644 |
| Server peak (KiB) | 8 | 2874.0 | 2884 | 2874.0 | 2876 |

The workload uses 64 supplied members with display names in a different order from member keys. Six authenticated read modes exercise the different windows and filters. Each process omits four warmups and records sixteen cycles. A separate gather, repeated stale form and restart check the saved change outside the timed reads. These are private, serialized local requests. They do not predict a public leaderboard's refresh cost.
