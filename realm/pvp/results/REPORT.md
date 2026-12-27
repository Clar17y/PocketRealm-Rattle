# A won attack that the game reports as an error

In the original, a player who wins their own attack in the Arena gets an error. The fight, both ratings, the turns and the wear are already saved at that moment. Everything after it is lost. The win is checked against no achievement and counts for no assignment, nobody's damage counts, and the opponent gets no push message. The [challenge service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/challenge.ts#L257-L261) adds one to a column that the [database schema](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma#L1052) does not have. We ran the unchanged service with a stand-in that refuses unknown columns. We did not run the original with a real database.

The native game shows the result instead of the error and otherwise keeps that outcome. A fight that you win as the defender counts as intended.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Proved rules](../src/lib.rt) · [Fight](../src/fight.rt) · [Decisions](../../app/src/pvp_ledger.rt) · [Shared record](../../app/src/pvp_store.rt)

## One challenge changes three files

A challenge changes the saves of both fighters, and one of them is often offline. It also changes the group's record of ratings, fights and alerts. The game writes that record first, with the unfinished decision and both saves as they were. Then it writes the attacker's save, the defender's save and the finished record. If it stops in between, the next start works out the same decision again and finishes it. It accepts each save only as it was before or after the fight. Anything else stops the start, and nothing is written. A friendly fight does the same with the attacker's save and the group's mail.

The [campaign](../../checks/pvp_restart.py) builds each of these states itself and opens it. All 68 ended with the same campaigns, letters and Arena record as an undisturbed game. These tests stop between two files, never inside a write, and do not simulate a loss of power.

## An attack in the middle of a room

A player can stop in the middle of [a fight in a site](../../siteplay/README.md) and come back days later. During that time this player can attack nobody, and hears so before any other reason. Others can still attack. The campaign attacks a member who has a room open. The page of the room stays the same, a form for the next round that was open before the attack is refused as out of date, and the room is then played to its end after a restart.

A program test stops the game at each file of such an attack. It also attacks a member whose save is full. The save then gives up empty sites, but keeps the one with the open room. If that is not enough, the attack is refused and costs nothing. An action can fill a save up to 65,536 bytes, and no space is kept free for the Arena yet.

Apart from an attack, only a world boss and the [host](../../operations/README.md) can reach a player in the middle of a room. The campaign lets one knock such a member out. The [report on rooms](../../siteplay/results/REPORT.md#a-world-boss-in-the-middle-of-a-room) tells what happens to the room.

## The replay is fought again

The record keeps what both fighters brought and the random word before the fight, not the log. A page that shows a fight computes it again. So does every start, for all kept fights. Each must give the stored result, and the ratings must follow from one fight to the next up to the present ones.

An earlier build had no answer to very long rotations. A rotation can have hundreds of steps, and a group that fights with them could have filled the record. After that, every further challenge would have been refused. Now the group's oldest fights give way. Waiting times and revenge do not depend on them.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Comparison with the original](pvp_replay.json) | 20,908 equal replies with 2,374 fights and 50,423 rounds, and 23 altered replies that were refused |
| [Goods from Vex](pvp_replay.json) | 90 of these fights, with both of his stones and both of his shields |
| [Refusals and prices](pvp_replay.json) | 8,316 challenges, 64 scoutings and 32 friendly fights, 702 ladders |
| [Saved health, pools and wear](pvp_replay.json) | 289 challenges: 143 victories, 127 defeats and 19 draws |
| [Private games](pvp_restart.json) | 23 decisions, 18 of them in rounds of three challenges |
| [Interrupted saves](pvp_restart.json) | 68 states between two files, all finished |
| [Refused starts](pvp_restart.json) | 115 with a changed, missing or second unfinished file, 18 with an altered folder and 1 with an earlier clock |
| [Files replaced while the game runs](pvp_restart.json) | 9 cases, each of which stops the game |
| [An attack during a room](pvp_restart.json) | 8 rounds by hand, with one scouting, one attack and one friendly fight in between |
| [A room under a world boss](pvp_restart.json) | Knocked out after 13 hours, and the same round goes on after the recovery |

The [comparison](../../checks/pvp_replay.mjs) runs the pinned services and the pinned engine on members held in memory. Expected replies are fixed before the native program starts. Of the equal ones, 13 ask about kept fights, where the limit of 100 is our own rule. Ten more replies are refusals of malformed questions, which only our probe has. Some compared fights end with both fighters down, but none of the compared challenges does, so what such a draw leaves in the save was not compared. The [HTTP driver](../../checks/pvp_restart.py) plays three members with a fixed clock and works out prices, ratings and records itself. It also sends stale, repeated and altered forms, another member's form, two copies of one form at the same moment and a form whose sender does not wait. The experience of the first levels is supplied. Members, equipment and clocks in all checks are synthetic.

The proofs cover the range of opponents, how far the ladder looks, the order of the refusals, prices, waiting time and revenge, ratings, records, the escape, the arithmetic behind the health, stamina and mana that an attacker keeps and behind the wear on both sides, and the single steps of a round. What goes into that arithmetic, when an attacker has to escape, the last random word, the order of the steps in a whole fight, the pages, the forms and the files are tested, not proved. All 49 new deliberate faults were refused, 31 of them with a printed counterexample. For the other 18 the checker names the broken rule. The [fault checks](../../checks/controls.py) also alter each failure log in four ways, and every altered copy was refused.

The times for groups of 2, 8 and 32 members are [below](#measured-cost). We looked at every page in a browser window as narrow as a phone, not on a real phone.

## What a player would notice

- The Arena exists only in a private group. Its ladder and its four boards in [Rankings](../../standings/README.md) list every member from level 10, not only those who have opened it before.
- After an attack that you win, you see the result instead of an error.
- Alerts stay until a button puts away the fights that the page lists. The original clears all of them when the page opens. Notices that somebody scouted you stand beside them. The original sends those only to a phone.
- Your last scouting report about a player stands on the ladder with its date. It is hidden while that player is not on your ladder, and gone after 50 newer scoutings of the same player.
- An attack changes the defender's save. A form that was open there is refused as out of date and costs nothing.
- Assignments for the Arena come to a quest board only after the first scouting, attack or defense. A defense that is not lost counts on the board of its day (UTC), even if the defender has done nothing else that day. The original counts it there only once the defender has opened that board. This changed in the release with the guilds. The build measured below still asks for another change of the defender's save on that day.
- Each side keeps its last 100 fights, or fewer if very long rotations fill the record.
- Players with the same rating always stand in the same order. The original leaves that open.
- A player whose save is full can't be attacked.
- The letter after a friendly fight obeys the limit of 100 received letters at once. The replay of your last friendly fight stays until you dismiss or replace it.
- The game reads the clock once for a whole decision. It does not start while the computer's clock stands before the last change in the Arena.
- The friends list opens a friend's profile with level and equipment, and each request shows its age.
- Administrators have no mark, because the host of a group has no character.
- There are no push messages and no computer opponents. [Seasons](../../seasons/README.md) came later. Each has an Arena of its own, and the four boards of the Arena count for the [weekly crowns](../../seasons/README.md#weekly-crowns).

## What else we found in the original

- The ladder can show opponents whom a challenge then refuses. It looks further than a challenge accepts when it finds fewer than ten.
- Revenge follows any attack of the last seven days, even one that you won. It halves the price but does not shorten the six hours.
- The button asks for 500 turns and stays closed below that, although a revenge costs 250.
- Near a rating of zero the attacker's page shows a larger loss than the real one.
- A weapon attack with a magic weapon does magic damage, but Counter stops it and Ward does not.
- The letter after a friendly fight calls a draw a loss.
- The service lets somebody below level 10 scout anybody, also themselves. Only the page prevents it.

We kept all of these. The price on the button, the text of the letter and the missing check for scouting were read in the code. The comparison ran the code behind the others.

## Measured cost

The Arena and the fights in sites were released together. They share one program, one build and one full check.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/482ceffbdf25785cfbc2c8ff68cedaa08b27af04) and its tests took 740.21 seconds with the existing compiler and cache and reached 13,367,072 KiB. Other builds shared the machine at that time. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/9fd02f8a83dea8df16674a31368e4bc48f7025d9) took 20.34 seconds, mostly from the cache, and gave the same binary. All 999 tests across 61 targets passed, including 403 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 3,518,904-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 1006 inputs and the two records above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 53 parts and ran up to 4 at once. They finished in 3,299.54 seconds. Added together, the parts ran for 13,133.29 seconds. The largest process reached 2,509,420 KiB. Together they rejected all 642 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. An earlier run, on the [revision before](https://github.com/Clar17y/PocketRealm-Rattle/tree/205f31045ee03ec0cbdc988f713336942b92abbf), refused the same faults but stopped at a stored result of the room campaign that was out of date. The comparison of the binaries, the use of the cache, the other builds, the earlier run, the build used for the timings and their conditions, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/pvp_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Start of the game, 2 members (ms) | 20 | 5.1931 | 5.9645 | 4.7438 | 5.1141 |
| Start of the game, 8 members (ms) | 20 | 9.2889 | 10.9837 | 9.1393 | 10.4159 |
| Start of the game, 32 members (ms) | 20 | 29.2164 | 31.6167 | 30.0145 | 32.1835 |
| Arena with its ladder, 2 members (ms) | 20 | 0.4978 | 0.6092 | 0.4063 | 0.4625 |
| Arena with its ladder, 8 members (ms) | 20 | 0.6223 | 0.6693 | 0.6068 | 0.7708 |
| Arena with its ladder, 32 members (ms) | 20 | 1.1607 | 1.4398 | 1.1493 | 1.4021 |
| First page of the fight history, 2 members (ms) | 20 | 0.4554 | 0.5130 | 0.3853 | 0.4659 |
| First page of the fight history, 8 members (ms) | 20 | 0.4617 | 0.5634 | 0.4499 | 0.5354 |
| First page of the fight history, 32 members (ms) | 20 | 0.5944 | 0.6934 | 0.6207 | 0.7028 |
| Replay of one fight, 2 members (ms) | 20 | 0.5887 | 0.8384 | 0.5683 | 0.6564 |
| Replay of one fight, 8 members (ms) | 20 | 0.4251 | 0.5616 | 0.4311 | 0.4895 |
| Replay of one fight, 32 members (ms) | 20 | 0.5816 | 0.6800 | 0.5769 | 0.7042 |
| Challenge, 2 members (ms) | 20 | 16.1380 | 18.6557 | 14.3148 | 14.8203 |
| Challenge, 8 members (ms) | 20 | 21.1009 | 25.1420 | 19.2971 | 20.6939 |
| Challenge, 32 members (ms) | 20 | 37.7301 | 45.1515 | 37.9987 | 40.9849 |

We took these times with a build of the revision before, which gave the same binary. No other build or test used the machine then, and the game and its driver ran on processors 14 and 15. In each run, each group first plays until everybody has a hundred fights in the record. Then the game starts 20 times with these files and computes every kept fight again. This is measured from launching the program until it has printed its address and been stopped again. After each start one member opens the ladder, the history and one fight and challenges another member. These are local requests, one after another. They say nothing about a public server.
