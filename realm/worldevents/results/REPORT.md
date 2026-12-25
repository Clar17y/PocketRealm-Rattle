# Drop events are shown and do nothing

This is a draft. It describes a local build that has not been released or measured.

The original has 68 event templates. Ten of them change drop rates, two in one zone and eight everywhere. It works out a factor for them and never reads it. A player who sees **Lucky Finds · +30%** gets the same loot as on any other day. The native game keeps this, and the [guide](../README.md) says so.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Event library](../src/lib.rt) · [A character's record](../../app/src/event_log.rt) · [A party's record](../../app/src/calendar.rt) · [Page](../../app/src/event_page.rt)

## A clock without a timer

In the original no timer starts events. The events page, a login, a session refresh and the start of an exploration each run the scheduler, at most once a minute, and the server only remembers the last run while it is up. A server that nobody visits has no events.

The native game behaves as if such a request came at every full minute. What is going on therefore follows from the saved record, the time, the record's own random stream and where the characters stand. Reading a page works out the missed minutes and writes nothing. The next stored action works out the same minutes, however the time was cut into visits. We replayed 691,200 minutes this way against the original scheduler, including three months in one step. In a party the game itself works out each minute as it passes, whether or not a page is open, and stores it if the check drew a random number.

A player can notice three differences:

- An event stops at its last millisecond. In the original it kept working until somebody ran the scheduler.
- A character who plays alone starts the events once, so older saves stay as they are. A party's events begin on their own when its game has been running for five minutes.
- The original announces every start and end in its chat. This game has no chat yet.

A year away leaves 525,600 minutes to work out. A character who plays alone waits for that at every look until the next stored action. A party waits once, when its game starts. The [benchmark](../../checks/event_bench.py) measures both, but its timings have not been recorded.

## One find, two files

A find in a party changes the finder's file and the shared `events.save`. The game first saves its decision there, together with the finder's file as it was. Then it writes the finder's file and at last the new events. If it stops in between, the next start works out the same journey from the saved decision and writes what is missing.

We killed the game 9 times, four times during such a journey and five times in a start that was finishing one. Each kill came just before a file was replaced or right after it. A kill before the decision was saved left everything as it had been. After all others the next start ended with exactly the files of a game that nobody had disturbed. These tests stop the game, not the computer. We did not test a power failure.

A find also happens between two full minutes. If the computer's clock then goes back by one millisecond, the game refuses the pages and actions of the party's characters until the time has caught up. Members who are signed in can still open friends and rankings, and other work that falls due is still done. New sign-ins are refused until then. None of this changes the events. An earlier build accepted another find at such a moment and could then never be started again. A review noticed this. The rule against it is now proved, and the test sets the clock back.

## What else we found in the original

- No event changes experience.
- Enemies met while travelling show the event badges and ignore the events.
- An open boss fight takes one of the two places in its zone, blocks events that raise damage there and starts the wait of thirty minutes again. A boss that a journey meets ignores all of these limits.
- An event that is everywhere can name a family or resource that nobody can reach.
- A higher yield can hand out more than the place still held. A lower yield raises the price in turns, and the refusal for too few turns then blames the guild tax.
- Hunts and ambushes apply the event before the prefix, encounter sites after it. Rounding makes the results differ for some enemies.
- A journey that finds an event without a free place for it says nothing. After the first hours four events are nearly always active, so most finds end this way.

## How we tested this

| Recorded check | Coverage |
|---|---|
| [Clock](event_replay.json) | 691,200 minutes with 4,377 events, all 68 templates, 19 enemy families and 24 resources. Each visit compares the last check, the random word and every event with its zone, target and start |
| [Finds](event_replay.json) | 1,683 accepted and 36,889 refused, 36,830 of them because four events were active, 20 in a full zone and 39 because of the same effect |
| [Factors and badges](event_replay.json) | 36,387 comparisons with the exact bits of each factor. They take 12,129 lists of up to three events in a zone, some of them empty, each with three pairs of an enemy family and a resource |
| [Time on a card](event_replay.json) | 2,416 moments, at and just before each change of a digit |
| [Exploring](event_effects.json) | 540 rolls for an encounter, 3,600 ambushes and 1,350 encounter sites |
| [Enemies in rooms](event_effects.json) | 17,655, with every prefix and role |
| [Gathering](event_effects.json) | 3,000 deposits. 150 handed out more than they held |
| [Private games](event_restart.json) | 180 journeys with room for an event, without room and without any events. 4 of the 60 with room find one |
| [Gathering in a party](event_restart.json) | 8 gatherings at 30, 40, 43 and 58 turns per action, half of them by a member who tracks achievements |
| [Interrupted finds](event_restart.json) | 9 kills, just before a file is replaced or right after it |
| [Damaged files](event_restart.json) | 15 folders of a party, all refused |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The [reference script](../../checks/event-reference.mjs) runs the pinned scheduler, event service and routes with tables held in memory. We supplied the clock, the random words, the positions and the boss fights. PostgreSQL did not run. The [first comparison](../../checks/event_replay.mjs) and the [second](../../checks/event_effects.mjs) fix their inputs and the original's answers before the native program sees them. Both comparisons noticed all 20 answers that we changed on purpose.

The second comparison was wrong three times before it passed, always on our side. It numbered the first enemy family zero, which the original takes for no family. It asked for a set of known zones that no character can have. It read the damage of a room enemy from the wrong place.

The [HTTP driver](../../checks/event_restart.py) plays the real pages. The original scheduler first forecasts five hours for one character and for a party of three. After a restart the pages show its events with the same names, effects and remaining minutes, and the saved record is the same too. Sixty characters then make the same journey in three lands. A find starts an event where there is room, stays unmentioned where there is none and is only noted before world events have begun. The rewards are the same each time. For the party the driver moves the clock of the running game. Its events begin after exactly five minutes and not a millisecond earlier. Two members then gather while events lower the yield of at least one resource, and only one of them tracks achievements. Both pay the same turns for the same pieces, and the achievements count what was paid. The random words and most of the starting files in these games are ours.

Agents who played an earlier build found that a character who tracks achievements got an error page instead of gathering while an event lowered the yield, because the counter expected 30 turns per action. It now counts the turns that were paid.

## Proof coverage

The [formal rules](../specs/Lib.antt) state when an event is over, when the clock waits, that nothing happens before the latest find, which effects and percentages the templates have, how factors multiply and round, and which badge concerns whom. The [library](../src/lib.rt) carries 66 clauses for them. That a page sees the same land as the next action rests on the unit tests and the comparison, not on a proof. Nothing here proves the pages or the files.

All 34 new deliberate faults were refused, 13 of them with a printed counterexample. For the other 21 the checker names the broken rule.

## Limits

The game notices that `events.save` is missing only while a member's file still shows an event. Otherwise the events begin again. A party that starts while the computer's clock is far ahead gets the events of that day and stays closed until it comes. The original's guided first journey ignores events, and this version has no such guide yet. An agent opened the events page of an earlier build in a real browser, 390 and 1,280 pixels wide, and found nothing cut off. That is not among the recorded checks.
