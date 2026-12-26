# A completed quest can expire between the page and the click

We opened the board for a fresh character, Rowan_01. **Wanderer** asked for two trips. A free return to Millbrook moved the count from 0/2 to 1/2. Going back to Forest Edge completed it. The **Claim reward** button paid three tokens. After five saves, the private browser game's file matched the independent forecast byte for byte. Collecting the reward left the turn bank and adventure random stream alone.

At midnight the order of operations matters. In a controlled [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questService.ts) example, a completed quest paid **seven tokens after its deadline** when the claim arrived before the lazy reset. The local game checks expiry before paying. With that ordering the old form cannot collect the expired reward or a replacement in the same position. This is a deliberate difference in behavior.

[Play the board](../README.md) · [Frozen rules](../CONTRACT.md) · [Quest calculations](../src/lib.rt) · [Adventure credit](../../app/src/quest_events.rt) · [Saved state](../../app/src/quest_store.rt) · [Build record](build.json)

## Which observations agreed

| Recorded check | Coverage |
|---|---|
| [Original service](quest_replay.json) | 945 commands, 15 quest types, 10 prefixes and 90 reward endpoints |
| [Calendar](quest_calendar.json) | 6,554 commands, 564 visits, 1,670 claims and 502 daily bonuses |
| [Saved campaigns](quest_restart.json) | 12 groups, 54 accepted requests, 89 refusals, 24 boundary checks and 52 damaged files |
| [Character creation](arrival_compare.json) | 16 saved snapshots |

The [first comparison](../../checks/quest_replay.mjs) uses the [pinned service fixture](../../checks/quest-reference.mjs) with scripted clocks, draws and private storage. Its 945 commands include 771 openings. Coverage includes all three level brackets, both reward endpoints for each definition in each bracket, repeated categories, simultaneous progress on several quests and claim refusals. Two denied replacements consumed two draws each in the original service. The persisted native generator rolls back with the refused request.

The [calendar comparison](../../checks/quest_calendar.mjs) adds 6,554 commands. We included consecutive visits, missed days and weeks, all seven starting weekdays, long gaps, paid and unpaid rows, and weekly progress carried across a daily reset. It recorded 1,562 daily claims, 108 weekly claims, 502 bonuses and 76 refusals. Both selection pools were exercised. Seven changes to the first transcript and three changes to the calendar output were detected. The counts above include controlled inputs that the local game cannot produce by itself.

The [HTTP campaign](../../checks/quest_restart.py) checks file contents as well as the replies. Two independently named characters follow playable paths. The other starts supply older formats, levels, existing patrol records or completed objectives. Three races, three lost replies, a conflicting save, clock rollback and the 64 KiB boundary exercise the point at which a local payment becomes durable. The old form and the same form submitted a second time must leave the paid file unchanged.

## Which events earn progress

The original has fifteen quest types. At its first release the local board assigned eleven, because four need the arena or the casino. High Roller and Gambler joined the daily pool with the [casino](../../casino/results/REPORT.md#goals-quests-and-rankings), whose records repeat the campaigns of this report with the larger pool. The two arena types followed with the [Arena](../../pvp/results/REPORT.md#what-a-player-would-notice), for players who have used it. A separate stream seeded from the character name keeps a replacement from choosing the next combat roll. This makes the private experiment reproducible. It gives no guarantee of unpredictable assignments for competitive play.

Opening the board is explicit. A read can show today's assignments without writing them. The next successful action records the refresh and any progress together. The [event collector](../../app/src/quest_events.rt) uses that action's receipt and the corresponding fight or trip. Looking at an old encounter, selling equipment and repairing it cannot replay a kill or a craft. The [original room service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatService.ts#L367-L386) credits only enemies defeated on the attempt that clears a room. An unfinished attempt records which enemies died. Those enemies earn no quest progress then and are absent on a later clear. The native collector follows this rule. Exploration uses the cost after refunds.

The first board can reconstruct its assignments from the initial stream. Later periods retain the unexpired weekly, cumulative earnings, identifiers and timing constraints. The save omits expired draw histories. Validation can reject inconsistent counters and impossible balances, but cannot identify every past assignment from those totals. A confirmed prefix encounter remains known after activation. Old campaigns can combine sightings from multiple sources, so an earlier direct loss may no longer be identifiable.

## Proof boundary and corrections

The native checks cover named obligations for selection, eligibility, capped progress, calendar arithmetic, payment and replacement. The [control suite](../../checks/controls.py) rejected eighteen new deliberately wrong implementations, thirteen with a concrete solver example. Seventy-two altered diagnostic records also failed validation. The proofs do not establish that every event is emitted by the right route or that a filesystem survives a power loss. The comparisons, restarts and browser run address different questions.

The first rule build rejected the multiline syntax of a specification. Keeping each clause on one line fixed it. The first mutation run expected a different set of diagnostics. We corrected the expectations against the actual failed clauses. HTTP form fields are parsed by name, so the tests accept reversed field order while checking the exact controls rendered by the game. The final cleanup shared the initial draw replay, simplified prefix checks and removed duplicated fixture signal mapping.

## Build cost

The first successful library and probe build took 43.14 seconds. The final application build took 342.79 seconds and reached 5,782,296 KiB. All 543 tests across 42 targets passed, including 181 application tests. The 2,132,768-byte program matched its verification output and had no outstanding axiom file. The [build record](build.json) binds 706 inputs, four observation files and the successful build attempts.

The [full verification script](../../../scripts/verify-realm.sh) took 7,262.01 seconds and reached 1,606,924 KiB. It rejected all 262 deliberate faults across the native game and completed the historical replays with the same executable.

Builds used an existing compiler and a shared action cache. Other builds could run at the same time. Separate workers handled the rules, comparisons, campaign checks and player interface. The measured cost includes compilation and verification work, with no controlled estimate of development time or labor savings.

## Opening and claiming a board

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/quests_bench.py) · [Check the tables](check.py)

These timings can't be repeated with later games. The driver expects the daily quests of this release. The casino added two more kinds to them, so the driver stops at the first board.

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Unopened board (ms) | 128 | 0.3538 | 0.5247 | 0.3624 | 0.4531 |
| Open board (ms) | 128 | 3.3808 | 3.9252 | 3.4027 | 4.1176 |
| World map (ms) | 128 | 0.3657 | 0.5052 | 0.3708 | 0.4870 |
| Return to Millbrook (ms) | 128 | 3.3409 | 3.6549 | 3.4345 | 3.9947 |
| One trip (ms) | 128 | 0.3752 | 0.4811 | 0.3944 | 0.4693 |
| Travel to Forest Edge (ms) | 128 | 3.3813 | 3.6114 | 3.4255 | 4.3781 |
| Completed daily (ms) | 128 | 0.3648 | 0.5071 | 0.3798 | 0.4974 |
| Claim Wanderer (ms) | 128 | 3.3620 | 3.5621 | 3.4461 | 3.9857 |
| Reload balance (ms) | 128 | 0.3665 | 0.4925 | 0.3768 | 0.4610 |
| Ready (ms) | 8 | 0.6344 | 0.8888 | 0.6190 | 1.0317 |
| First quest board response (ms) | 8 | 1.0677 | 2.4194 | 1.0670 | 3.0924 |
| Process elapsed (ms) | 8 | 645.6330 | 660.4837 | 655.8447 | 724.8365 |
| Server peak (KiB) | 8 | 2218.0 | 2224 | 2220.0 | 2224 |

Each Linux run used eight processes on CPUs 14 and 15. Each process opened twenty separate boards, took forty trips and collected twenty rewards worth 68 tokens in total. Four warmup characters left sixteen timed cycles per process. An untimed restart reopened all twenty saves. Process elapsed time includes checks between requests. The server peak is the process high-water mark.

The median local claim took 3.3620 ms and 3.4461 ms in the two runs. Opening a board wrote a file and took a similar time. Looking at the unstarted board took 0.3538 ms and 0.3624 ms. The comparison concerns loopback HTTP and local storage. It does not predict online database latency or separate the effect of verification from native compilation.

## Checking the release after review

The preceding Forge release corrected a duplicate listing for transformed starter-region drops. The measured game included both the grouped count and the individual entry. This release includes the [inventory correction](../../forge/results/REPORT.md#checking-the-release-after-review).

The [release record](release.json) identifies the three changed source files and the rebuilt program. The [four-page inventory check](../../forge/results/inventory.py) now reads 4, 3, 2 and 0. All 181 application tests passed. The 7 affected campaign comparisons matched their earlier recordings byte for byte. The rebuild took 632.66 seconds and reached 5,809,848 KiB. The saved timings and full verification above belong to the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/3f8203f7200f26589bec9fa050de2130e1ac9115). The repeated checks used the rebuilt program. No new timing claim is made for the display change.
