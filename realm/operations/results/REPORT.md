# Administration by the host

[Guide for the host](../README.md) · [Contract](../CONTRACT.md) · [Rules](../src/lib.rt) · [Desk](../../app/src/host.rt) · [Saved desk](../../app/src/host_store.rt) · [Response times](../../app/src/figures.rt)

## One host instead of a role

The original stores a role with each account. A private group already trusts the person who runs the game, so here the host is the only administrator. The terminal prints a new code at every start, and only that code opens the desk. Member sessions, invitations and passwords never do.

## The record comes first

The original changes a character and writes its log entry afterwards. If the server stops in between, the change has no record. Here the desk first saves the decision, then the character, then the finished entry. The next start finishes whatever was interrupted, exactly once.

A character's save explains everything in it, and the game replays much of it when it opens. That decides what the host can give. A gift the save can't explain would make the character unreadable, so the desk doesn't offer it.

## The original's administration page, function by function

"Covered" keeps the original's rule. "Adapted" keeps its purpose and changes a detail. "Missing" means that the host has neither a form nor a command for it.

| Original | Here | What is different, or why it is missing |
|---|---|---|
| **Player:** grant turns | Covered | The bank takes what fits, and the log says how many |
| Grant experience | Adapted | At most 1,000,000,000 in all, which is what a save holds |
| Set the level | Adapted | Attribute points follow in both directions. The original leaves them when a level goes down and gives them again when it rises |
| Set skill levels | Covered | One form with all fifteen skills |
| Set attributes and unspent points | Left out | A save holds exactly the points of its level, and every saved fight is checked against them |
| Grant quest tokens | Covered | Once the member has opened the quests |
| Grant Champion days | Covered | The end of the time is kept at the desk and compared at each start |
| List of purchases | Adapted | The log of these grants. Nobody buys anything here |
| **Items:** search by name and kind | Covered | Shows every match, not only the first 100 |
| Grant with rarity and quantity | Adapted | Only what is found or bought, and equipment comes unidentified. A save explains crafted, starting, award and Vex pieces by their origin |
| **World:** start an event | Adapted | It lasts as long as its template says. The save keeps a start and no end |
| Active events, end one | Covered | |
| Call a boss | Adapted | The zone's own boss. A boss fight can't be ended, only won |
| **Zones:** discover all | Covered | After the first journey |
| Move to a zone | Adapted | Only to a zone the member knows, and not during recovery, a guild expedition or a shared fight |
| Spawn an encounter site | Left out | Each site belongs to the journey that found it, and that journey is replayed |
| **Resources:** spawn a node | Left out | The same reason |
| **Guild:** fill the treasury | Missing | The guild fills it with its tax |
| Reset the waiting times of expeditions | Missing | The guild waits, as after every expedition |
| Fill an expedition with bots | Left out | The game never invents players |
| **Seasons:** list, create, prepare, start, end, evaluate rewards, merge | Adapted | One [command](../../seasons/README.md#host-a-season) for each step while the game is stopped. The desk has no form for it, and its log gets no entry |
| **Support:** list by status | Covered | |
| Status, staff note, duplicates, flags | Covered | Duplicates have to be reports that exist |
| Paste many decisions | Adapted | All lines are checked first and applied in one write, or none is |
| Export for somebody else | Covered | Addresses, tokens and passwords are replaced by the original's rules |
| Issue link, attachments, tracker numbers | Left out | There is no tracker and no upload |
| **Analytics:** response times | Covered | Same ten groups, five periods, four measures, chart and table |
| Skills, levels, turns, defeats, guide step | Adapted | Taken from the saves of all members at this moment |
| Active players, onboarding, retention, friction | Left out | Nobody registers in a private group |
| Experience for each turn, activity by zone | Left out | A save keeps totals and no history of every action |
| **Diagnostics:** scheduler status | Adapted | Each job with its next time. There is no second list that could disagree |

Only this desk can ban a member, pause the game, take back its last change and keep a private reason. It also copies the save folder once a day and shows how full each file is.

## Compared with the original

The [comparison](../../checks/operations_replay.mjs) runs the pinned guard, schemas, services and texts of the original and asks the native rules the same questions.

| Recorded check | Coverage |
|---|---|
| [Who may act, and limits](operations_replay.json) | 4 answers of the original's guard and 64 values on both sides of each limit |
| Levels and Champion time | 29 changes of a level or of experience, 8 moments around the end and 32 grants of days |
| Reports | 136 changes of a state, 89 questions about lists and pages, 57 texts and privacy marks |
| Texts for the export | 6,363, of which the original changes 2,688 |
| Response times | 10,109 status classes, limits of a bucket and places of a percentile, 6,048 percentiles of merged minutes, 4,028 averages and rates, all 5 periods. 21 averages exactly in the middle are left out |
| Health and notices | 20 combinations |
| Altered answers | 21, all noticed by the comparison itself |
| [Played over HTTP](operations_restart.json) | 522 requests without the host's session or from a foreign page, all refused, and 8 kinds of gifts, each taken back again |
| Interrupted decisions | 112 kills just before or right after a file was replaced. The next start finished each decision or knew nothing of it |
| Damaged desks | 22 folders, all refused |
| [Copies, orders and report numbers](desk_restart.json) | 1 copy of an idle game, 7 dates kept after an interrupted clean-up, 12 orders for a season of which only the confirmed ones changed a file, and 3 reports told apart after an older folder was put back |

An average that lies exactly in the middle between two hundredths of a millisecond is left out of the comparison. The original rounds some of these down, and here each goes up. The [contract](../CONTRACT.md#findings-about-the-original) names this difference.

We supplied the database rows, the clock, the roles and the texts. PostgreSQL did not run. The form token, the refusal of an outdated page, the way a crash is resumed and the serial numbers are ours, so there was nothing to compare them with.

The [HTTP driver](../../checks/operations_restart.py) plays the host and three members, reads every page like a browser and compares the save folder before and after each decision. It kills the game around each file of a decision and starts it again. It also asks for the pages, downloads and forms of the desk as a stranger, as a member, with an old session of the host and with a member's session under the host's name. The answer is the same page each time, whether the member or the report exists or not. None of the codes, passwords, cookies and form tokens of the host and the member is in any file of the save folder or its copies, or on a page of the desk.

The first run of this driver found what all application tests had missed. The game refused **Leave the desk**, **Mark all as read** and a member's report when they came from the real page. Our tests had written the report by hand, a little differently from the page, and had never sent the other two. Two refusals had the status 422 where the original answers 409. All five are repaired. The driver takes these forms from the page.

## A change to an earlier campaign

The notice about a full turn bank comes once, until turns are spent. A reward that adds no turns therefore leaves the time at which the bank was full. The [achievement campaign](badge_restart.json) expects such saves now, and only their digest changes. Its older record stays [in its own area](../../badges/results/badge_restart.json).

## What is proved

The [formal rules](../specs/Lib.antt) state who may act, what a changed level or a gift of experience or Champion time gives, how an interrupted decision goes on, when a report closes and what an export withholds, in which group, bucket and period a response time counts, what a percentile of a histogram is, and when the notice about a full turn bank comes. The [library](../src/lib.rt) carries more than 80 clauses for them.

We put 44 deliberate faults into the rules, each into a copy of its own. The checker refused all of them, 33 with a printed counterexample. For the other 11 it names the broken clause. Fifteen more faults in the [rules of world events](../../worldevents/src/lib.rt) concern what the host may start and end, which events stay, their order and when a new one begins. They were refused too.

The proved build of the game also checks that every call of these functions meets their conditions. It stopped at three calls for the figures, where nothing showed that a percentage, a step in time and two levels keep to their limits. Every value that can occur did, so no test had noticed. The calls now set the limits themselves.

No proof covers the pages, the forms, the order of the writes, the replacement of private words or the copies. The comparison, the driver and the unit tests check them.

## Limits

- The desk changes permanent characters only. It can't help a character of a running season. The seasons themselves have commands and no page.
- Guild treasuries, the waiting times of expeditions and pinned chat messages are not on the desk yet. A boss fight can't be ended.
- A copy of the save folder is complete. It holds the members' letters and the salted check values of their passwords, because nobody could play on from it without them. No page of the desk shows either. Only the user who runs the game can open the files.
- The export replaces addresses, tokens and passwords by the original's rules. As in the original, the summary and the page of a private report stay in it. No rule finds every private word, so read the file before you pass it on.
- Nobody is locked out after wrong codes. A code has 256 random bits and changes with every start, so guessing it is hopeless.
- The game answers nobody while it makes the copy of the day, because it waits for the disk after each file. The wait grows with the number of members. We did not time it.
- We didn't measure what else the desk costs. Each request is counted for the response times, and the counts are written once a minute.
