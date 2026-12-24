# The player in position 26 still has a rank

We opened a private roster of 26 supplied characters on a 360-pixel browser viewport. The signed-in player was last. Top 25 omitted the player from the rows but showed **Your rank #26** above them. View my rank brought the player into the displayed window. On a Friends view with no recorded bestiary entry the same character was **Unranked**. A player with zero kills and a confirmed entry has a numerical position. This browser session has no checked-in record. The [private HTTP check](rank_restart.json) repeats the case with 26 supplied characters.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Ranking library](../src/lib.rt) · [Committed scores](../../app/src/rankings.rt) · [Page](../../app/src/rank_page.rt) · [Build record](build.json)

## What a tie means

The [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.ts) uses sorted sets. Equal scores still receive distinct positions. The fixture models reverse lexicographic ordering of member IDs for tied scores. Fixed-width private slot keys give the same order as descending numeric slot. The native game compares the unsigned score directly. No experience or name tie-break is added to Character Level.

With at most 25 visible players, both views fit in one window. With more players, the centered view aims to place twelve rows above the viewer and twelve below. At either end it moves the window back onto the list. Without a recorded score, the viewer gets the top window and no invented position.

## Scores and privacy

The [original creation service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts#L160-L167) starts all fifteen skills at level one. The original leaderboard gives fourteen of them a separate category. Jewelcrafting contributes to the sum. The first three boards are Character Level, Total XP and Total Skill Level. Total Kills completes this release's eighteen categories.

The player roster already records wilderness kills by enemy and prefix. The native projection reads each monster once, using the original local area records for the first eleven enemies and the wider world for the rest. A direct defeat can establish a zero-kill bestiary entry. A lost ambush alone cannot. The numeric total does not count every action that looks like combat.

This private adaptation uses the authenticated viewer. It removes people blocked in either direction before counting and ranking. A Friends filter restricts the remaining players to accepted friends and the viewer. A request cannot confer that visibility. Earlier files and operator privileges still define the trust boundary. Only local accounts are present. The game refreshes from committed state rather than the original background leaderboard schedule. There are no historical seasons, weekly awards, crown calculations, bots, guild totals, arena ratings, casino scores or boss damage in these results.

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

The [original fixture](../../checks/rank-reference.mjs) loads the pinned ranking code with in-memory data. The [comparison](../../checks/rank_replay.mjs) distinguishes calls to that service from exact integer tests, invalid inputs and supplied private visibility masks. No Redis server ran. Large integer ordering was checked with a separate integer model. Counts of matched commands are not counts of original live queries.

The [HTTP driver](../../checks/rank_restart.py) starts fresh players, grants experience through actual actions and checks both clients. It exercises a completed action, an old form, friendship, blocking, private sessions, a supplied larger roster, a title change and restart. It checks the actual rows, visible counts, identity and score above the window, and unchanged saves after reads or refusals.

One conflict initially escaped the guard. A replaced campaign or roster stopped the ranking request, but an unexpected mailbox still returned a page with the previous unread count. The corrected request checks that file too. Six directory changes, including an owner file with the same revision and a damaged peer, now produce 503 on an authenticated request. A request without a session returns 403 before consulting private rows. These checks assume a single serialized process and ordinary directory locking.

For the layout test we rendered the actual private HTML after stripping credential fields and replacing live form targets. The display had no horizontal overflow. That layout check has no checked-in record. The private HTTP tests exercised the actual actions. A browser preview does not establish authorization.

## Proof coverage

The first rule build needed termination measures for adding skill levels and counting higher-scoring players. The [two measures](../proofs/Invariants.antt) decrease with the remaining slice. The named obligations cover the sum, rank arithmetic, visibility, ordering and window bounds. They do not prove that every campaign is summarized correctly or that the browser shows the correct player. Fifteen new deliberate faults were refused, nine with at least one concrete solver example. The initial control run expected different branch labels and example flags. Sixty altered diagnostics were refused after correcting those expectations.

## Measured cost

The final game build took 417.84 seconds and reached 7,050,624 KiB. All 685 tests across 50 targets passed, including 236 application tests. The 2,711,232-byte binary matched its verification output with no outstanding axiom file. The [manifest](build.json) binds 824 inputs and the records of the [rankings](rank_replay.json), [private game](rank_restart.json) and [earlier path](arrival_compare.json) checks.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 43 parts and ran up to 3 at once. They finished in 1,870.00 seconds. Added together, the parts ran for 5,555.13 seconds. The largest process reached 1,576,528 KiB. Together they rejected all 361 deliberate faults across the native game and completed the historical replays with the same executable.

Builds used the existing compiler and cache. Time spent on investigation, independent test fixtures, review and repairs is outside the measured build.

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
