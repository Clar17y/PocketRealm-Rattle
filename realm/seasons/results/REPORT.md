# Weekly crowns that depend on two minutes

In the original, the best players of a week win crowns. The server awards them [in the first two minutes of a Monday](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/jobs/weeklyLeaderboardJob.ts#L37-L39) and at no other time. If it is down or restarting just then, nobody gets the crowns of that week. The gains can still count a week later. If the server misses that Monday too, they are lost.

A game on somebody's own computer is usually off at midnight. The native game therefore awards the crowns when it first runs in a new week, once, no matter how often it is started. It keeps the limit of fourteen days from the original: after a longer break the gains since the last values give no crowns.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Proved rules](../src/lib.rt) · [Steps of a season](../../app/src/realms.rt) · [Shared record](../../app/src/season_store.rt)

## A season is a second folder

The original marks each character, item and fight with the season it belongs to. Here a season is a folder inside the folder of the group, with its own characters, Arena, casino table and world events. No rule of the game had to learn about seasons. What belongs to a person, such as friends, letters and the password, stays in the group's own folder.

One small file next to it lists all seasons. It holds who plays which character, the values at the start of the week, the crowns, the final boards and the characters that have come home.

## Every step can stop after each file

Weekly crowns, rewards and the way home change several files, up to one for each member. The game has no undo record for that. Each step is a row of writes in a fixed order, and what a write adds to a character is noted in the same file. So a step that was cut off can simply run again, and gives nothing twice.

The [campaign](../../checks/season_restart.py) kills the game after each file that a step of the host puts in place, and a member's join between its two files. Then it starts the game again. All 49 interrupted steps ended with the same game state as a step without a stop, and in 12 of them the notice about the week was lost. The same stops can lose the announcement of an achievement that was already saved. The game saves the crowns and achievements first and then tells the chat about them, so a stop in between costs news and nothing else. A stop inside a write or a loss of power is not simulated.

While writing this check we found a case that we had missed. A stop in the very first write of a new season left a temporary file. The game then took the folder for somebody else's and refused to prepare that season forever. Now it goes on, and the campaign prepares a season with such a file in its folder.

## Two full stores do not hold up the group

Coming home can fail for one member. The sum of both purses may exceed what the original's column holds, or the save file may have no room for one more record. The original reports such a member, brings the others home and tries again later. The native game does the same. The campaign fills one purse to the last coin and one save to the last byte. The other member comes home, the season stays open, and the second attempt brings the rest.

A reward for the hall of fame waits in the same way. Once the save has room again, the winner gets it at the next start.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Comparison with the original](season_replay.json) | 2,344 cases, and 12 altered answers that were refused |
| [Weekly crowns](season_replay.json) | 405 sets of gains, 90 of them with a tie that the limit of five cuts, and 315 times of a week |
| [Coming home](season_replay.json) | 200 merges, and 40 at a limit |
| [Order and places](season_replay.json) | 300 pairs of names, 123 pages of collectors and 68 rewards |
| [A season played over HTTP](season_restart.json) | 22 steps of the host with 28 crowns, 2 merged characters and 3 seasons |
| [Interrupted steps](season_restart.json) | 49 stops, one after each file, all finished |
| [Refused steps](season_restart.json) | 32, each without a changed file |
| [Refused starts](season_restart.json) | 22 folders with a changed, missing or foreign file |

The [comparison](../../checks/season_replay.mjs) runs the pinned services with members held in memory. Expected answers are fixed before the native program starts. The [campaign](../../checks/season_restart.py) is the host at the command line and three members over HTTP, with a fixed clock. It keeps a season file of its own and compares every byte after every step. Once it merges a season before its rewards are given out. The question warns of that, and afterwards the rewards are refused. It also sends stale and foreign forms, uses the address of a character that is not played, and asks for pages without signing in. Experience, mined ore and gold are supplied between two starts. Members and clocks in all checks are synthetic.

The proofs cover the order of refusals, who may join, switch and act, the places and the limit of five crowns, the week and its fourteen days, the order of the collectors and their page, the places of a reward, and the sums and levels of a merge. The order of the files, the pages and the forms are tested, not proved. All 40 new deliberate faults were refused, each with a printed counterexample.

The times for groups of 2, 8 and 32 members are [below](#measured-cost).

## What a player would notice

- Each season has its own characters, boards, bosses, events, Arena and casino table. Friends and letters are the same in both realms.
- The host can plan rewards for a season. The original has a table for them, but no screen or request that fills it. An item can't be a reward here.
- Postage always comes from the first character. In the original the character pays that you play.
- A seasonal character has no button for a friendly fight. The original shows one that always fails.
- All recipes learned in a season come home. In the original about half of them are lost by chance, because each season has its own copy of every recipe.
- Enemies fought in a season add to one number in the bestiary. The original shows such an enemy twice.
- Rankings, crowns and past winners can be read without signing in, as in the original. Here the name on a board is also the name for signing in. That matters once a group can be reached from outside the computer.
- The host uses the command line for now. The game has to be stopped for each step.

## What else we found in the original

- No reward of a season ever appears in its archive. The reward is noted on the archive entry of the character, which is written later, by the merge, and after that no reward can be given.
- Five crowns are the limit of a board. If six members share the best gain, five get gold and one gets nothing.
- Character Level and Total XP crown the same members every week, because both compare experience.
- The final boards can be up to fifteen minutes old. Here they are taken at the end of the season.
- Ending a season twice, or merging one that still runs, answers with a server error instead of a reason.
- The code that would bring home discovered zones never finds any.
- An account can keep the character of a season that waits for its merge and already join the next one.

We kept the order of crowns, the cut tie, the two equal boards, the zones and the last point. A host who repeats a step reads the reason instead of a server error, and takes the final boards at the moment of the end.

## Checking the merged release

A later release changed how the pages explain the game and repaired what [real play](../../PROGRESS.md#played-by-automated-players) had shown. It added no rule and no measurement. Of the 1,427 inputs behind the figures above, 98 changed. 14 of them belong to the [online server](../../../online/README.md), and the local game does not contain them. The others are pages, saving code, contracts, and the scripts and tests that build and check the game.

Building the [merged game](https://github.com/Clar17y/PocketRealm-Rattle/tree/d051865bef85ccd1a80f647885c9b85318989658) and every test program took 913.37 seconds and reached 30,943,096 KiB. The shared cache supplied 2151 of its 2750 steps. These figures belong to the [commit before](https://github.com/Clar17y/PocketRealm-Rattle/tree/7c2fc853d802e2e3826f795c17fd8c2b41b15d5d), which differs in one [file test](../../save/test_localsave.py) only. The build of the merged game took every step from there and gave the same program, byte for byte. All 954 application tests passed, and the program equals its verification output, with no outstanding axiom file. We ran the full verification again in 67 parts. It took 5,121.18 seconds and rejected all 1,101 deliberate faults. A first run had stopped after a minute at that file test, which still expected the old words of an error message. The program was right. We corrected the test and started again from the beginning. Then the packaged game repeated all 70 campaign comparisons, and every output equals its recorded file byte for byte. One of these records is new in this release. The [walk through the first pages](../../chat/results/arrival_compare.json) hashes each page that it opens, so its digest changed with the pages.

The [release record](release.json) lists the changed files, the rebuilt program and the digest of every campaign. The [checker](check.py) compares its figures, file names and revisions with this section, and its campaigns with the recorded ones. The digests of the rebuilt program and of the changed files come from the build, so it cannot check them. We did not repeat the timings. They describe the program at the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/092502c739f8d2ae15faf7ad4b1f38c6c76e85cf).

<details>
<summary>The 98 changed inputs</summary>

`realm/api/CONTRACT.md`, `realm/api/probe/src/main.rt`, `realm/api/probe/src/values.rt`, `realm/api/src/heads.rt`, `realm/api/src/heads/support.rt`, `realm/api/src/input.rt`, `realm/api/src/lib.rt`, `realm/api/src/routes.rt`, `realm/api/src/tests.rt`, `realm/app/src/api.rt`, `realm/app/src/boss_log.rt`, `realm/app/src/boss_page.rt`, `realm/app/src/boss_store.rt`, `realm/app/src/bosses.rt`, `realm/app/src/calendar.rt`, `realm/app/src/cargo.rt`, `realm/app/src/casino_page.rt`, `realm/app/src/characters.rt`, `realm/app/src/circle.rt`, `realm/app/src/crown_page.rt`, `realm/app/src/direct.rt`, `realm/app/src/discipline.rt`, `realm/app/src/event_page.rt`, `realm/app/src/expeditions.rt`, `realm/app/src/fight_log.rt`, `realm/app/src/fight_page.rt`, `realm/app/src/figures_page.rt`, `realm/app/src/finds_page.rt`, `realm/app/src/forge_page.rt`, `realm/app/src/friend_page.rt`, `realm/app/src/guide_page.rt`, `realm/app/src/guide_store.rt`, `realm/app/src/guild.rt`, `realm/app/src/guild_page.rt`, `realm/app/src/guild_store.rt`, `realm/app/src/host.rt`, `realm/app/src/host_page.rt`, `realm/app/src/main.rt`, `realm/app/src/news.rt`, `realm/app/src/notices.rt`, `realm/app/src/page.rt`, `realm/app/src/party.rt`, `realm/app/src/production_page.rt`, `realm/app/src/pvp_ledger.rt`, `realm/app/src/pvp_page.rt`, `realm/app/src/pvp_store.rt`, `realm/app/src/quest_page.rt`, `realm/app/src/raid_log.rt`, `realm/app/src/raid_page.rt`, `realm/app/src/raid_store.rt`, `realm/app/src/rank_page.rt`, `realm/app/src/realms.rt`, `realm/app/src/report_page.rt`, `realm/app/src/report_store.rt`, `realm/app/src/scrap_page.rt`, `realm/app/src/scroll_page.rt`, `realm/app/src/season_host.rt`, `realm/app/src/season_page.rt`, `realm/app/src/season_store.rt`, `realm/app/src/session.rt`, `realm/app/src/settings.rt`, `realm/app/src/sign_in.rt`, `realm/app/src/site_fight.rt`, `realm/app/src/site_page.rt`, `realm/app/src/state.rt`, `realm/app/src/templates_page.rt`, `realm/app/src/training_page.rt`, `realm/app/src/vex_page.rt`, `realm/checks/account_restart.py`, `realm/checks/api_boundaries.mjs`, `realm/checks/api_replay.mjs`, `realm/checks/api_routes.txt`, `realm/checks/api_schemas.mjs`, `realm/checks/arrival_compare.py`, `realm/checks/artisan_restart.py`, `realm/checks/boss_restart.py`, `realm/checks/friend_restart.py`, `realm/checks/guild_restart.py`, `realm/checks/lifecycle.py`, `realm/checks/live_compare.mjs`, `realm/checks/mail-reference.mjs`, `realm/checks/operations_restart.py`, `realm/checks/pack_restart.py`, `realm/checks/raid_restart.py`, `realm/checks/salvage_restart.py`, `realm/checks/season_restart.py`, `realm/checks/training_restart.py`, `realm/checks/tutorial_restart.py`, `realm/guilds/CONTRACT.md`, `realm/operations/CONTRACT.md`, `realm/raids/CONTRACT.md`, `realm/save/src/lib.rt`, `realm/save/test_localsave.py`, `realm/seasons/CONTRACT.md`, `realm/standings/CONTRACT.md`, `realm/style.css`, `realm/tutorial/CONTRACT.md`, `scripts/build-realm.sh`

</details>

## Measured cost

Eleven areas were released together: the bestiary, chat, the connections, journeys, the host's desk, training, salvage, seasons, the token shop, the first steps and the wiki. They share one program, one build and one full check.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/2f9708266b5e7b236d260957f03269ed55730c9c) and its tests took 1,374.41 seconds with the existing compiler and cache and reached 27,985,560 KiB. That covers the game with the tests of the application and of the wiki, and 729 steps came from the cache. Other work may have shared the machine at that time. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/7cd8d2b5ba4aa90f2d8775b553954e4f18158d92) took 9.57 seconds, with every test program from the cache, and gave the same binary. Between the two, only documents, records and their tests and checks changed. All 1666 tests across 78 targets passed, including 848 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 7,115,240-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 1427 inputs and the two records above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 67 parts and ran up to 4 at once. They finished in 9,145.29 seconds. Added together, the parts ran for 32,811.55 seconds. The largest process reached 2,557,732 KiB. Together they rejected all 1101 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. The part with everything except the deliberate faults stopped in its first run, because a request of one comparison got no answer within five seconds on the busy machine. It passed when we ran it again with the same executable. The times include both runs. The comparison of the binaries, the use of the cache, the conditions of the timings, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/season_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Start of the game, 2 members (ms) | 20 | 3.2074 | 3.3505 | 3.1868 | 3.3715 |
| Start of the game, 8 members (ms) | 20 | 4.2990 | 4.6295 | 4.3864 | 4.6172 |
| Start of the game, 32 members (ms) | 20 | 8.4713 | 9.6781 | 8.3362 | 8.6422 |
| Page with all seasons, 2 members (ms) | 20 | 0.3131 | 0.4053 | 0.3226 | 0.4142 |
| Page with all seasons, 8 members (ms) | 20 | 0.3432 | 0.3926 | 0.3288 | 0.3706 |
| Page with all seasons, 32 members (ms) | 20 | 0.3377 | 0.4402 | 0.3256 | 0.3888 |
| One board, 2 members (ms) | 20 | 0.4204 | 0.6890 | 0.4216 | 0.5256 |
| One board, 8 members (ms) | 20 | 0.5053 | 0.6387 | 0.5233 | 0.6117 |
| One board, 32 members (ms) | 20 | 1.1510 | 1.9920 | 1.1549 | 1.2570 |
| Change of the character, 2 members (ms) | 20 | 3.2406 | 3.5182 | 3.5761 | 3.7718 |
| Change of the character, 8 members (ms) | 20 | 3.5074 | 4.8459 | 3.5333 | 6.5431 |
| Change of the character, 32 members (ms) | 20 | 3.9793 | 4.8777 | 64.2792 | 77.2420 |
| First start in a new week, 2 members (ms) | 20 | 59.8474 | 67.3067 | 60.0643 | 66.0174 |
| First start in a new week, 8 members (ms) | 20 | 68.3197 | 73.7245 | 134.4878 | 144.3987 |
| First start in a new week, 32 members (ms) | 20 | 72.3350 | 81.3884 | 127.0625 | 165.0720 |
| Merge of the season, 2 members (ms) | 20 | 56.5560 | 60.7198 | 56.6297 | 60.8136 |
| Merge of the season, 8 members (ms) | 20 | 94.3283 | 99.5170 | 132.1684 | 142.1310 |
| Merge of the season, 32 members (ms) | 20 | 259.7048 | 320.2716 | 628.9793 | 923.8165 |

We took these times with the second of the two builds. No other build or test used the machine then, and the game and its driver ran on processors 14 and 15. In each run a group of 2, 8 or 32 members goes through the same steps 20 times, from the same files. Everybody has a character in both realms. The game starts, one member opens the page with all seasons and a board and changes to the other character. Then a new week gives its crowns, and a season that has ended brings everybody home. Starts and steps of the host are measured from launching the program until it has printed its address or its result. Steps that write files varied between the two runs. We do not know why. These are local requests, one after another. They say nothing about a public server.
