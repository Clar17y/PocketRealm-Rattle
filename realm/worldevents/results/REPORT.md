# Drop events are shown and do nothing

The original has 68 event templates. Ten of them change drop rates, two in one zone and eight everywhere. It works out a factor for them and never reads it. A player who sees **Lucky Finds · +30%** gets the same loot as on any other day. The native game keeps this, and the [guide](../README.md) says so.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Event library](../src/lib.rt) · [A character's record](../../app/src/event_log.rt) · [A party's record](../../app/src/calendar.rt) · [Page](../../app/src/event_page.rt)

## A clock without a timer

In the original no timer starts events. The events page, a login, a session refresh and the start of an exploration each run the scheduler, at most once a minute, and the server only remembers the last run while it is up. A server that nobody visits has no events.

The native game behaves as if such a request came at every full minute. What is going on therefore follows from the saved record, the time, the record's own random stream and where the characters stand. Reading a page works out the missed minutes and writes nothing. The next stored action works out the same minutes, however the time was cut into visits. We replayed 691,200 minutes this way against the original scheduler, including three months in one step.

A player can notice three differences. In the original an event that was over kept working until somebody ran the scheduler. Here it stops at its last millisecond. A character who plays alone starts the events once, so older saves stay as they are. A party's events begin on their own five minutes after the start of its game. The original also announces every start and end in its chat, and this game has no chat yet.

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
| [Scheduler](event_replay.json) | 125 worlds over 691,200 minutes with 4,377 events, all 68 templates, 19 families and 24 resources. Each visit compares the last check, the random stream and every event with its zone, target and start |
| [Finds](event_replay.json) | 1,683 accepted. 36,889 refused in a full land, in a full zone or because of the same effect |
| [Factors and badges](event_replay.json) | 36,387 combinations of zone events with one that is everywhere, with the exact bits of the encounter rate |
| [Time on a card](event_replay.json) | 2,416 moments, before and at every change of a digit |
| [Exploring](event_effects.json) | 540 encounter rolls, 3,600 ambushes and 1,350 encounter sites under events |
| [Enemies in rooms](event_effects.json) | 17,655 enemies with every prefix and role |
| [Gathering](event_effects.json) | 3,000 deposits, 150 of them handed out more than they held |
| [Private games](event_restart.json) | 180 journeys with room for an event, without room and without any events, 3 finished interruptions and 14 refused folders |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The [reference script](../../checks/event-reference.mjs) runs the pinned scheduler, event service and routes with tables held in memory. We supplied the clock, the random words, the positions and the boss fights. PostgreSQL did not run. The [first comparison](../../checks/event_replay.mjs) and the [second](../../checks/event_effects.mjs) fix their inputs and the original's answers before the native program sees them. Twenty changed answers were all noticed.

The second comparison was wrong three times before it passed, always on our side. It numbered the first enemy family zero, which the original takes for no family. It asked for a set of known zones that no character can have. It read the damage of a room enemy from the wrong place.

The [HTTP driver](../../checks/event_restart.py) plays the real pages. The original scheduler first forecasts five hours for one character and for a party of three. After a restart the pages show its events with the same names, effects and remaining minutes, and the saved record is the same too. Sixty characters make the same journey in three lands. Four find an event. It starts where there is room, stays unmentioned where there is none and is only noted without world events. The rewards are the same each time. A party finds an event too. We also start the game from folders as they are before and after the finder's file is written. The random words and most of the starting files in these games are ours.

The first version of that driver was wrong three times. It sent too few characters to meet enough events, forgot the limit of 64,800 turns and gave a new character a random word that no new character has.

## Proof coverage

The [formal rules](../specs/Lib.antt) state when an event is over, when the clock waits, which effects and percentages the templates have, how factors multiply and round, and which badge concerns whom. The [library](../src/lib.rt) carries 64 clauses for them. That a page sees the same land as the next action rests on the unit tests and the comparison, not on a proof. Nothing here proves the pages or the files. All 32 deliberate faults were refused.

There are no timings yet, and we did not play this in a browser.
