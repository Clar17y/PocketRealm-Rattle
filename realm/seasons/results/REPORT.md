# Weekly crowns that depend on two minutes

This is a draft. It describes a local build that has not been released or measured.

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

The proofs cover the order of refusals, who may join, switch and act, the places and the limit of five crowns, the week and its fourteen days, the order of the collectors and their page, the places of a reward, and the sums and levels of a merge. The order of the files, the pages and the forms are tested, not proved. All 42 new deliberate faults were refused, each with a printed counterexample.

The [benchmark](../../checks/season_bench.py) for groups of 2, 8 and 32 members is ready, but its timings have not been recorded.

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
