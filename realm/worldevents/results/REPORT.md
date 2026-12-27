# Drop events are shown and do nothing

The original has 68 event templates. Ten of them change drop rates, two in one zone and eight everywhere. It works out a factor for them and never reads it. A player who sees **Lucky Finds · +30%** gets the same loot as on any other day. The native game keeps this, and the [guide](../README.md) says so.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Event library](../src/lib.rt) · [A character's record](../../app/src/event_log.rt) · [A party's record](../../app/src/calendar.rt) · [Page](../../app/src/event_page.rt)

## A clock without a timer

In the original no timer starts events. The events page, a login, a session refresh and the start of an exploration each run the scheduler, at most once a minute, and the server only remembers the last run while it is up. A server that nobody visits has no events.

The native game behaves as if such a request came at every full minute. What is going on therefore follows from the saved record, the time, the record's own random stream and where the characters stand. Reading a page works out the missed minutes and writes nothing. The next stored action works out the same minutes, however the time was cut into visits. We replayed 691,200 minutes this way against the original scheduler, including three months in one step. In a party the game itself works out each minute as it passes, whether or not a page is open, and stores it if the check drew a random number. With shared chat it also saves an expiry before announcing it, even if a recent boss prevented a draw. This keeps a restart from announcing the end twice.

A player can notice three differences:

- An event stops at its last millisecond. In the original it kept working until somebody ran the scheduler.
- A character who plays alone starts the events once, so older saves stay as they are. A party's events begin on their own when its game has been running for five minutes.
- The original announces every start and end in its chat. A private group reads both in its [chat](../../chat/README.md) as well, except for an event that came and went while the game was closed. A character who plays alone has no chat.

A year away leaves 525,600 minutes to work out. A character who plays alone waits for that at every look until the next stored action. A party waits once, when its game starts. The times for both are [below](#measured-cost).

## One find, two files

A find in a party changes the finder's file and the shared `events.save`. The game first saves its decision there, together with the finder's file as it was. Then it writes the finder's file and at last the new events. If it stops in between, the next start works out the same journey from the saved decision and writes what is missing.

We killed the game 9 times, four times during such a journey and five times in a start that was finishing one. Each kill came just before a file was replaced or right after it. A kill before the decision was saved left everything as it had been. After all others the next start ended with exactly the files of a game that nobody had disturbed. These tests stop the game, not the computer. We did not test a power failure.

A find also happens between two full minutes. If the computer's clock then goes back by one millisecond, the running game keeps the time of the find. The test sets the clock back, reads the pages as another member and explores. This leaves exactly the files of a game whose clock stood still. A start with the earlier clock is refused. An earlier build accepted another find at such a moment and could then never be started again. A review noticed this, and the rule against it is proved.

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

The [formal rules](../specs/Lib.antt) state when an event is over, that it leaves then and the others keep their order, which free place a new event takes and when it begins, when the clock waits, that nothing happens before the latest find, which effects and percentages the templates have, how factors multiply and round, and which badge concerns whom. The [library](../src/lib.rt) carried 66 clauses for them when world events were released, and more were added since. That a page sees the same land as the next action rests on the unit tests and the comparison, not on a proof. The same is true of the rule that an event starts whenever it fits. Nothing here proves the pages or the files.

All 34 new deliberate faults were refused, 13 of them with a printed counterexample. For the other 21 the checker names the broken rule. Fifteen more came later, five for the host's desk and ten for the clauses of 27 December 2026. The present rules refuse all 49, 11 of them with a printed counterexample.

## Measured cost

Four areas were released together. They share one program, one build and one full check. The other three areas are the accounts, the casino and the trophy exchange.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/078a20c834fbecd4ee990aec7f3e1f1d50b0c900) and its tests took 296.51 seconds with the existing compiler and cache and reached 11,089,692 KiB. No other build ran at that time. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/5532619652eabd4b50cf123b57d611c8b01245af) took 7.78 seconds, mostly from the cache, and gave the same binary. All 916 tests across 59 targets passed, including 355 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 3,147,248-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 966 inputs and the records of all four comparisons and game runs above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 51 parts and ran up to 4 at once. They finished in 2,634.65 seconds. Added together, the parts ran for 10,470.69 seconds. The largest process reached 2,558,284 KiB. Together they rejected all 559 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. The comparison of the two binaries, the use of the cache, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

[First run](timing.json) · [Repeat](repeat.json) · [Workload](../../checks/event_bench.py) · [Recompute the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| World Events page, nothing missed (ms) | 100 | 0.3595 | 0.4680 | 0.3565 | 0.4823 |
| World Events page, 30 days missed (ms) | 100 | 1.7295 | 1.9264 | 1.7217 | 1.9873 |
| World Events page, 365 days missed (ms) | 100 | 16.5616 | 18.4045 | 16.4902 | 17.8356 |
| Next action, nothing missed (ms) | 20 | 3.6613 | 6.3026 | 3.2398 | 3.8631 |
| Next action, 30 days missed (ms) | 20 | 5.0069 | 5.2805 | 5.0804 | 5.3058 |
| Next action, 365 days missed (ms) | 20 | 24.2140 | 28.6671 | 20.7204 | 21.3265 |
| Start of a party's game, nothing missed (ms) | 20 | 2.1972 | 2.6504 | 2.1619 | 2.3474 |
| Start of a party's game, 30 days missed (ms) | 20 | 6.1437 | 7.5057 | 6.2575 | 6.4557 |
| Start of a party's game, 365 days missed (ms) | 20 | 21.7295 | 23.5668 | 21.7317 | 23.0949 |
| Journey that finds an event (ms) | 20 | 8.3900 | 13.3180 | 8.4184 | 8.6916 |
| Same journey without room for one (ms) | 20 | 3.3457 | 5.3529 | 3.2211 | 3.3787 |

A character who plays alone returns to a land with four events after 0, 30 or 365 days, and a party of three returns to a land of its own. Nothing is saved while they are away, and reading a page saves nothing for the character either, so every page works out the missed minutes again. In each of the 20 repeats the character opens **World Events** five times and then spends five attribute points. That action also stores the events. A party's game stores them when it starts. This is measured from launching the program until it has printed its address and been stopped again. The last two rows compare one journey of a party member in a zone with room for an event and in a full one. With a find the game also replaces the file that the party shares. These are local requests, one after another. They say nothing about a public server.

## Limits

The game notices that `events.save` is missing only while a member's file still shows an event. Otherwise the events begin again. A party that starts while the computer's clock is far ahead gets the events of that day and stays closed until it comes. The [guided first exploration](../../tutorial/README.md#your-first-exploration) ignores events, as in the original. An agent opened the events page of an earlier build in a real browser, 390 and 1,280 pixels wide, and found nothing cut off. That is not among the recorded checks.
