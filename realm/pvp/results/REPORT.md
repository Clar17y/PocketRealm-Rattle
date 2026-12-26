# A won attack that the game reports as an error

This is a draft. It describes a local build that has not been released or measured.

In the original, a player who wins their own attack in the Arena gets an error. The fight, both ratings, the turns and the wear are already saved at that moment. Everything after it is lost. The win is checked against no achievement and counts for no assignment, nobody's damage counts, and the opponent gets no push message. The [challenge service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/challenge.ts#L257-L261) adds one to a column that the [database schema](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma#L1052) does not have. We ran the unchanged service with a stand-in that refuses unknown columns. We did not run the original with a real database.

The native game shows the result instead of the error and otherwise keeps that outcome. A fight that you win as the defender counts as intended.

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Proved rules](../src/lib.rt) · [Fight](../src/fight.rt) · [Decisions](../../app/src/pvp_ledger.rt) · [Shared record](../../app/src/pvp_store.rt)

## One challenge changes three files

A challenge changes the saves of both fighters, and one of them is often offline. It also changes the group's record of ratings, fights and alerts. The game writes that record first, with the unfinished decision and both saves as they were. Then it writes the attacker's save, the defender's save and the finished record. If it stops in between, the next start works out the same decision again and finishes it. It accepts each save only as it was before or after the fight. Anything else stops the start, and nothing is written. A friendly fight does the same with the attacker's save and the group's mail.

The [campaign](../../checks/pvp_restart.py) builds each of these states itself and opens it. All 68 ended with the same campaigns, letters and Arena record as an undisturbed game. These tests stop between two files, never inside a write, and do not simulate a loss of power.

## An attack in the middle of a room

A player can stop in the middle of [a fight in a site](../../siteplay/README.md) and come back days later. During that time this player can attack nobody, and hears so before any other reason. Others can still attack. The campaign attacks a member who has a room open. The page of the room stays the same, a form for the next round that was open before the attack is refused as out of date, and the room is then played to its end after a restart.

A program test stops the game at each file of such an attack. It also attacks a member whose save is full. The save then gives up empty sites, but keeps the one with the open room. If that is not enough, the attack is refused and costs nothing. A save holds at most 65,536 bytes, and no space is kept free for the Arena yet.

Apart from an attack, only a world boss can reach a player in the middle of a room. The campaign lets one knock such a member out. The [report on rooms](../../siteplay/results/REPORT.md#a-world-boss-in-the-middle-of-a-room) tells what happens to the room.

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

The proofs cover the range of opponents, how far the ladder looks, the order of the refusals, prices, waiting time and revenge, ratings, records, the escape, the arithmetic behind the health, stamina and mana that an attacker keeps and behind the wear on both sides, and the single steps of a round. What goes into that arithmetic, when an attacker has to escape, the last random word, the order of the steps in a whole fight, the pages, the forms and the files are tested, not proved. All 47 new deliberate faults were refused, 31 of them with a printed counterexample. For the other 16 the checker names the broken rule. The [fault checks](../../checks/controls.py) also alter each failure log in four ways, and every altered copy was refused.

The [benchmark](../../checks/pvp_bench.py) for groups of 2, 8 and 32 members is ready, but its timings have not been recorded. We looked at every page in a browser window as narrow as a phone, not on a real phone.

## What a player would notice

- The Arena exists only in a private group. Its ladder and its four boards in [Rankings](../../standings/README.md) list every member from level 10, not only those who have opened it before.
- After an attack that you win, you see the result instead of an error.
- Alerts stay until a button puts away the fights that the page lists. The original clears all of them when the page opens. Notices that somebody scouted you stand beside them. The original sends those only to a phone.
- Your last scouting report about a player stands on the ladder with its date. It is hidden while that player is not on your ladder, and gone after 50 newer scoutings of the same player.
- An attack changes the defender's save. A form that was open there is refused as out of date and costs nothing.
- Assignments for the Arena come to a quest board only after the first scouting, attack or defense.
- Each side keeps its last 100 fights, or fewer if very long rotations fill the record.
- Players with the same rating always stand in the same order. The original leaves that open.
- A player whose save is full can't be attacked.
- The letter after a friendly fight obeys the limit of 100 received letters at once. The replay of your last friendly fight stays until you dismiss or replace it.
- The game reads the clock once for a whole decision. While the clock stands before the last change in the Arena, its forms are refused and the game does not start.
- The friends list opens a friend's profile with level and equipment, and each request shows its age.
- Titles have no color. Administrators have no mark, because the host of a group has no character.
- There are no push messages, seasons, crowns or computer opponents.

## What else we found in the original

- The ladder can show opponents whom a challenge then refuses. It looks further than a challenge accepts when it finds fewer than ten.
- Revenge follows any attack of the last seven days, even one that you won. It halves the price but does not shorten the six hours.
- The button asks for 500 turns and stays closed below that, although a revenge costs 250.
- Near a rating of zero the attacker's page shows a larger loss than the real one.
- A weapon attack with a magic weapon does magic damage, but Counter stops it and Ward does not.
- The letter after a friendly fight calls a draw a loss.
- The service lets somebody below level 10 scout anybody, also themselves. Only the page prevents it.

We kept all of these. The price on the button, the text of the letter and the missing check for scouting were read in the code. The comparison ran the code behind the others.
