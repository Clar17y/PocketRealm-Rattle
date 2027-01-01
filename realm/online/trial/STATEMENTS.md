# SQL per request

The two tables below count the statements of single requests.
The [release trials](../../../scripts/verify-server.sh) run [statements.py](statements.py)
in a fresh PostgreSQL 16 database. A release needs exactly the counts of this page, because the
[hosting guide](../HOSTING.md) builds on them. Whoever changes the statements of a request
measures again and changes both. Each case restores its own public rows for player `a`.
The clock is fixed. The measured HTTP requests reuse their recorded IDs. The defeat uses
one HP in the recorded danger zone. The rounds add seeded bots in ID order.
The boss survives the first round. Chat measures a send through receipt of the live message.
The database also has the [shared numbers](../numbers.sql). Two statements read them, for a fight, a room, a trip, gathering, a journey,
putting gear on, a place at a boss and a round of a raid.
And it has the tables of the [scenes on the road](../road_scenes.sql), without a scene in them. Because of them one more statement
reads the player's own effects in the zone, for the start of the website, a fight, a room, a trip, gathering and a journey.

The server connection requests PostgreSQL's statement log with parameter values disabled.
Count executions, including transaction control, and check against completions. A rejected
read-only write can return 25006 before the execution notice. Count that attempt once.
After lock counts later statements through commit or rollback in the same transaction,
excluding the first explicit row or advisory lock itself. Rows read counts DataRow messages
including RETURNING, independent of the database query plan. Fixture loading, startup,
first visit, socket sign-in and the board's dedicated health connection are excluded.

The bet locks a running wheel before the player. Chat waits for the socket sign-in's
asynchronous room lookup to finish before counting the send's own lookup. The trial measures an
uncached `character_level` leaderboard. Even with the page cached, the server ranks the players
to find the viewer's place and reads the viewer's crown counts separately.

| Request | Statements | After lock | Rows read |
|---|---:|---:|---:|
| bootstrap | 33 | 0 | 620 |
| explore | 91 | 89 | 230 |
| won fight | 62 | 60 | 94 |
| lost fight | 65 | 63 | 95 |
| room | 49 | 47 | 81 |
| clear site | 65 | 63 | 99 |
| gather | 61 | 59 | 205 |
| craft | 60 | 58 | 58 |
| repair | 12 | 10 | 6 |
| equip | 17 | 15 | 59 |
| buy | 11 | 9 | 9 |
| quest board | 4 | 0 | 5 |
| travel | 77 | 75 | 192 |
| guild | 5 | 0 | 3 |
| contribute | 14 | 12 | 23 |
| boss signup | 22 | 20 | 40 |
| boss 5 | 52 | 46 | 47 |
| boss 40 | 262 | 256 | 381 |
| expedition 5 | 97 | 94 | 156 |
| chat | 7 | 4 | 4 |
| leaderboard | 6 | 0 | 5 |
| bet | 15 | 13 | 10 |

## Full rosters and season transfers

The [hosting trial](../../../online/server/near.py) runs in another fresh database during
`bash scripts/verify-server.sh trials`. It uses the same meter, warms one worker and disables
Nagle's algorithm on both sides of the measuring proxy. It repeats boss 40 as a cross-check.
In the renewed rounds every fighter survives and automatically pays for a place in the next round.
The 64-member expedition clears the first room in one forced round, including its rewards.
The rounds and the expedition find the shared numbers in their database, the merge does not need them.
These are samples of particular fights. The counts depend on the outcome.

The merge starts with an evaluated season. Each seasonal character has a permanent recipient,
three gold and no items. Each request finishes the season. The differences between successive
totals give 21 statements per additional character, with 22 for the rest of the request.
Larger inventories or a missing ranking board can change the cost.

| Request | Statements | After lock | Rows read |
|---|---:|---:|---:|
| merge 1 | 43 | 36 | 11 |
| merge 2 | 64 | 55 | 15 |
| merge 3 | 85 | 74 | 19 |
| boss 64 | 406 | 400 | 681 |
| boss 40 renewed | 386 | 380 | 529 |
| boss 64 renewed | 602 | 596 | 901 |
| expedition 64 | 1430 | 1427 | 1734 |
