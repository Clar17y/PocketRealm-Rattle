# The player in position 26 still has a rank

We opened a private game with 26 supplied characters in a browser window 360 pixels wide and signed in as the player in last place. Top 25 left that player out of the list but showed **Your rank #26** above it. View my rank moved the list so that the player appeared in it. On the Total Kills board for friends the same character was **Unranked**, because they had no bestiary entry yet. A player with an entry and zero kills does get a position. We did not record this browser session. The [private HTTP check](rank_restart.json) repeats the case with 26 supplied characters.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Ranking library](../src/lib.rt) · [Committed scores](../../app/src/rankings.rt) · [Page](../../app/src/rank_page.rt) · [Build record](build.json)

## What a tie means

The [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.ts) keeps scores in Redis, which gives players with equal scores different positions. It orders them by player ID, and the leaderboard reads that order backwards. Players in a private game are numbered in the order they were listed when it was created. The same rule therefore puts the later player first. The native game compares the scores as exact whole numbers. Character Level gets no extra tie-break by experience or name.

With at most 25 visible players, both views fit in one window. With more players, the centered view aims to place twelve rows above the viewer and twelve below. At either end it moves the window back onto the list. Without a recorded score, the viewer gets the top window and no invented position.

## Scores and privacy

The [original creation service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts#L160-L167) starts all fifteen skills at level one. The original leaderboard gives fourteen of them a separate category. Jewelcrafting contributes to the sum. The first three boards are Character Level, Total XP and Total Skill Level. Total Kills completes this release's eighteen categories.

Total Kills adds the kills in the bestiary for every monster, with and without a name prefix, and counts none of them twice. Losing a direct encounter can create an entry with zero kills. A lost ambush alone cannot. Training fights do not count, and neither do room defeats that earn no bestiary credit.

Every page is built for the signed-in player. If either of two players has blocked the other, neither appears in the other's rankings, and the positions are counted without them. The Friends view keeps only accepted friends and the player. A pending request does not make anyone visible as a friend. The original leaderboard has no blocking and no Friends view. We added both for private groups, so the comparison with the original cannot test them. Our own tests do. Whoever controls the game's files can still read and change everything in them. Only local accounts exist. The page reads the current saves, while the original refreshes its leaderboard in the background. These results contain no past seasons, weekly awards, crowns, bots, guild totals or arena ratings. Two rankings for finished bets came later with the [casino](../../casino/results/REPORT.md#goals-quests-and-rankings), and one for boss damage with the [trophy exchange](../../vex/results/REPORT.md). Their own reports describe them.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Service comparison](rank_replay.json) | 18 metrics, 1,151 personal scores and 1,288 boards including 52 with supplied visibility |
| [Exact integer model](rank_replay.json) | 11 scores and 180 boards |
| [Combined windows](rank_replay.json) | 734 Top 25 and 734 My Rank, 245 off-screen viewers and 25 absent viewers |
| [Probe comparison](rank_replay.json) | 2,683 rows including 3 invalid metrics and 50 invalid rosters, 18 negative controls |
| [Private forecasts](rank_restart.json) | 216 views with 1,602 rows across 28 checkpoints and 17 page corruption checks |
| [Private HTTP](rank_restart.json) | 246 rankings pages, 13 committed writes and 57 refusals |
| [Levels and letters](rank_restart.json) | 15 Friends pages and searches, and the unread count beside the rankings after 8 mailbox changes |
| [Changed files](rank_restart.json) | 8 conflicts that stop the game, each followed by a restart from the last saved files |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The [reference script](../../checks/rank-reference.mjs) runs the pinned original ranking code on data held in memory. No Redis server ran, so the order of equal scores comes from our model of it. The [comparison](../../checks/rank_replay.mjs) counts four kinds of cases separately: calls to that original code, very large scores checked against an exact whole-number model, invalid input, and blocks or friendships that we supplied.

The [HTTP driver](../../checks/rank_restart.py) starts a game with three new players, earns experience through real actions and checks what the players see. It covers a completed action, an old form, friendship, blocking, private sessions, a supplied larger group, a title change and a restart. It checks the rows, the number of ranked players, the player's own rank and score above the list, and that reading a page or refusing a request leaves the saves unchanged. Every kill in the HTTP checks happened at Forest Edge. The same code adds the kills from other zones, but no test of the Total Kills board includes any.

The Friends page now reads levels from the same data as the rankings. We therefore check that page and its search with three supplied players at levels 1, 10 and 100, before and after one of them reaches level 2, and again after a restart. Two of them then exchange letters. After every letter sent, opened or deleted, both read the rankings, and the number of unread letters in the Mail link has to be right.

One conflict got past the first version. The game refused to show rankings after somebody replaced a campaign or the group file, but with an unexpected mailbox file it still showed a page with the old unread count. It now checks that file too. We tried eight such changes, including a player's file replaced by another with the same revision, an older group file, and a damaged or missing file of another player. Each gives a signed-in request the status 503 and then **stops the game for everyone in the group**, because the running game can no longer trust what it holds in memory. With a damaged or missing file it does not start again either. Once the last saved file is back, or the unexpected mailbox file is gone, it starts and shows the same page as before. A request without a session gets 403 before any private data is read. These checks assume a single server process that holds the directory lock.

Another undamaged file of the same player or group is different, such as an older copy. The game refuses to start if a character's last sent letter does not match the mailbox, which the [mail test](../../checks/mail_restart.py) covers. Otherwise it may not notice the change. From our reading of the code, it would accept an older character file from after that player's last letter, as long as no letter was still being sent. We did not test that case.

For the layout we opened the real private page with its credentials and live form targets removed. Nothing overflowed sideways. We did not record that check either, and it says nothing about access control. The private HTTP tests cover the real actions.

## Proof coverage

The first rule build needed termination measures for adding skill levels and counting higher-scoring players. The [two measures](../proofs/Invariants.antt) decrease with the remaining slice. The named obligations cover the score of every category, the order of two entries, the position of one entry, visibility and the bounds of the window. [`board` and `rank`](../src/lib.rt), which count the players and put a page together, have no such clauses. That each position is used once, that no row is missing and that the page shows the right window rests on the [unit tests](../src/tests.rt) and the comparisons above. Nothing here proves that every campaign is summarized correctly or that the browser shows the correct player. All 16 new deliberate faults were refused, 10 of them with at least one concrete example from the solver.

## Measured cost

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/a9b9cf3f5f517610e75411b74285d4b4d9b344e5) with the two test targets that our last change affects took 209.58 seconds with the existing compiler and cache and reached 7,288,536 KiB. The [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/9ad27579c0eb39093feb0daea004fbc675754614) differs only in the private-game driver, the guide, the recorded results and their checks. Building it took 14.08 seconds, all from the cache, and gave the same binary. All 690 tests across 50 targets passed, including 241 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 2,711,176-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 824 inputs and the records of the [rankings](rank_replay.json), [private game](rank_restart.json) and [earlier path](arrival_compare.json) checks.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 43 parts and ran up to 3 at once. They finished in 1,674.01 seconds. Added together, the parts ran for 4,993.78 seconds. The largest process reached 1,620,972 KiB. Together they rejected all 362 deliberate faults across the native game and completed the historical replays with the same executable. The limit of 3 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs. They replace an earlier complete measurement.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/standings_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Party level Top 25 (ms) | 128 | 0.9438 | 1.1314 | 0.9108 | 1.1557 |
| Party XP Top 25 (ms) | 128 | 0.9259 | 1.2265 | 0.9134 | 1.0596 |
| Party XP My Rank (ms) | 128 | 0.9202 | 1.2166 | 0.9158 | 1.0450 |
| Friends XP Top 25 (ms) | 128 | 0.9204 | 1.1348 | 0.8706 | 0.9956 |
| Friend's XP My Rank (ms) | 128 | 0.9175 | 1.1957 | 0.8902 | 1.0755 |
| Party kills (empty) (ms) | 128 | 0.8744 | 1.2415 | 0.8621 | 1.0437 |
| Ready (ms) | 8 | 22.8255 | 25.4595 | 22.5460 | 27.2448 |
| First login page (ms) | 8 | 23.2032 | 26.9571 | 22.8469 | 28.7237 |
| Process elapsed (ms) | 8 | 658.0749 | 715.1359 | 637.7900 | 658.5930 |
| Server peak (KiB) | 8 | 2872.0 | 2880 | 2876.0 | 2880 |

The workload uses 64 supplied members with display names in a different order from member keys. Six authenticated read modes exercise the different windows and filters. Each process omits four warmups and records sixteen cycles. A separate gather, repeated stale form and restart check the saved change outside the timed reads. These are private, serialized local requests. They do not predict a public leaderboard's refresh cost. First login page is the sign-in form that anyone can open, not a completed login. Process elapsed and Server peak are taken after the last timed read, before the gather and the restart.
