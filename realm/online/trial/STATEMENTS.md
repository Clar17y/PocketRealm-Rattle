# SQL per request

The two tables below count the statements of single requests, and how often the server waits for the database.
[Statements that travel together](../works/CONTRACT.md#packets-of-an-action) have one wait.
The [release trials](../../../scripts/verify-server.sh) run [statements.py](statements.py)
in a fresh PostgreSQL 16 database. A release needs exactly the counts of this page, because the
[hosting guide](../HOSTING.md) builds on them. Whoever changes the statements of a request
measures again and changes both. Each case restores its own public rows for player `a`.
The clock is fixed. The measured HTTP requests reuse their recorded IDs. The defeat uses
one HP in the recorded danger zone. The rounds add seeded bots in ID order.
The boss survives the first round. Chat measures a send through receipt of the live message.
The database also has the [shared numbers](../numbers.sql). Two statements read them, for the start of the website, a fight, a room, a trip,
gathering, crafting, a journey, putting gear on, a contribution to a guild, a place at a boss, and a round of a boss or a raid.
It has the tables of the [scenes on the road](../road_scenes.sql), too, without a scene in them. Because of them one more statement
reads the player's own effects in the zone, for the start of the website, a fight, a room, a trip, gathering and a journey.
And it has the two tables for the [reactions and targets of templates](../ANNOUNCED.md). The server looks for them with one statement
before the first measured request. From then on they cost none, because it reads a template with both at once. Without these tables
it would look again for every template.

The server connection requests PostgreSQL's statement log with parameter values disabled.
Count executions, including transaction control, and check against completions. A rejected
read-only write can return 25006 before the execution notice. Count that attempt once.
A wait ends with PostgreSQL's ReadyForQuery message.
After lock counts later statements through commit or rollback in the same transaction,
excluding the first explicit row or advisory lock itself. Rows read counts DataRow messages
including RETURNING, independent of the database query plan. Fixture loading, startup,
first visit, socket sign-in and the board's dedicated health connection are excluded.

The bet locks a running wheel before the player. Chat waits for the socket sign-in's
asynchronous room lookup to finish before counting the send's own lookup. The trial measures an
uncached `character_level` leaderboard. Even with the page cached, the server ranks the players
to find the viewer's place and reads the viewer's crown counts separately.

| Request | Statements | Waits | After lock | Rows read |
|---|---:|---:|---:|---:|
| bootstrap | 35 | 34 | 0 | 670 |
| explore | 70 | 4 | 68 | 268 |
| won fight | 56 | 39 | 54 | 116 |
| lost fight | 64 | 47 | 62 | 120 |
| room | 52 | 37 | 50 | 112 |
| clear site | 66 | 51 | 64 | 140 |
| gather | 58 | 44 | 56 | 228 |
| craft | 59 | 43 | 57 | 111 |
| repair | 12 | 8 | 10 | 7 |
| equip | 16 | 13 | 14 | 80 |
| buy | 11 | 10 | 9 | 9 |
| quest board | 4 | 3 | 0 | 5 |
| travel | 78 | 44 | 76 | 257 |
| guild | 5 | 4 | 0 | 3 |
| contribute | 16 | 11 | 14 | 74 |
| boss signup | 22 | 20 | 20 | 63 |
| boss 5 | 54 | 51 | 48 | 97 |
| boss 40 | 264 | 261 | 258 | 431 |
| expedition 5 | 97 | 96 | 94 | 178 |
| chat | 7 | 6 | 4 | 4 |
| leaderboard | 6 | 5 | 0 | 5 |
| bet | 15 | 13 | 13 | 10 |

## Full rosters and season transfers

The [hosting trial](../../../online/server/near.py) runs in another fresh database during
`bash scripts/verify-server.sh trials`. It uses the same meter, warms one worker and disables
Nagle's algorithm on both sides of the measuring proxy. It repeats boss 40 as a cross-check.
In the renewed rounds every fighter survives and automatically pays for a place in the next round.
The 64-member expedition clears the first room in one forced round, including its rewards.
The rounds and the expedition find the shared numbers and the tables of the templates in their database, the merge needs neither.
These are samples of particular fights. The counts depend on the outcome.

The merge starts with an evaluated season. Each seasonal character has a permanent recipient,
three gold and no items. Each request finishes the season. The differences between successive
totals give 21 statements per additional character, with 22 for the rest of the request.
Larger inventories or a missing ranking board can change the cost.

| Request | Statements | Waits | After lock | Rows read |
|---|---:|---:|---:|---:|
| merge 1 | 43 | 43 | 36 | 11 |
| merge 2 | 64 | 64 | 55 | 15 |
| merge 3 | 85 | 85 | 74 | 19 |
| boss 64 | 408 | 405 | 402 | 731 |
| boss 40 renewed | 386 | 342 | 380 | 591 |
| boss 64 renewed | 602 | 534 | 596 | 987 |
| expedition 64 | 1430 | 1429 | 1427 | 1756 |
