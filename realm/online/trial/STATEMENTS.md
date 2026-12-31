# SQL per request

The two tables below count the statements of single requests.
The [release trials](../../../scripts/verify-server.sh) run [statements.py](statements.py)
in a fresh PostgreSQL 16 database. A release needs exactly the counts of this page, because the
[hosting guide](../HOSTING.md) builds on them. Whoever changes the statements of a request
measures again and changes both. Each case restores its own public rows for player `a`.
The clock is fixed. The measured HTTP requests reuse their recorded IDs. The defeat uses
one HP in the recorded danger zone. The rounds add seeded bots in ID order.
The boss survives the first round. Chat measures a send through receipt of the live message.
The database also has the [shared numbers](../numbers.sql). A journey, putting gear on and a round of a raid read them with two statements.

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
| bootstrap | 32 | 0 | 619 |
| explore | 89 | 87 | 202 |
| won fight | 60 | 58 | 66 |
| lost fight | 63 | 61 | 67 |
| room | 47 | 45 | 53 |
| clear site | 63 | 61 | 71 |
| gather | 58 | 56 | 176 |
| craft | 60 | 58 | 58 |
| repair | 12 | 10 | 6 |
| equip | 17 | 15 | 44 |
| buy | 11 | 9 | 9 |
| quest board | 4 | 0 | 5 |
| travel | 77 | 75 | 177 |
| guild | 5 | 0 | 3 |
| contribute | 14 | 12 | 23 |
| boss signup | 20 | 18 | 12 |
| boss 5 | 57 | 51 | 52 |
| boss 40 | 302 | 296 | 475 |
| expedition 5 | 102 | 99 | 146 |
| chat | 7 | 4 | 4 |
| leaderboard | 6 | 0 | 5 |
| bet | 15 | 13 | 10 |

## Full rosters and season transfers

The [hosting trial](../../../online/server/near.py) runs in another fresh database during
`bash scripts/verify-server.sh trials`. It uses the same meter, warms one worker and disables
Nagle's algorithm on both sides of the measuring proxy. It repeats boss 40 as a cross-check.
In the renewed rounds every fighter survives and automatically pays for a place in the next round.
The 64-member expedition clears the first room in one forced round, including its rewards.
This database has no shared numbers. With them the round needs one statement more.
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
| boss 64 | 470 | 464 | 907 |
| boss 40 renewed | 424 | 418 | 595 |
| boss 64 renewed | 664 | 658 | 1099 |
| expedition 64 | 1493 | 1490 | 1932 |
