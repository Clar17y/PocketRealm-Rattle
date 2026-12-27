# SQL per request

Run `try statements.py` in the disposable PostgreSQL 16 lab. These are the counts before
simplifying shared services, on 8da52ade. The fixed clock, recorded request IDs and restored
public rows give one player the same starting conditions for each request. The defeat uses
one HP in the recorded danger zone. The rounds add seeded bots in ID order and enough enemy
health to keep the first round open. Chat measures a send through receipt of the live message.

The server connection requests PostgreSQL's statement log with parameter values disabled.
Count executions, including transaction control, and check against completions. A rejected
read-only write can return 25006 before the execution notice. Count that attempt once.
After lock counts later statements through commit or rollback in the same transaction,
excluding the first explicit row or advisory lock itself. Rows read counts DataRow messages
including RETURNING, independent of the database query plan. Fixture loading, startup,
first visit, socket sign-in and the board's dedicated health connection are excluded.

The original meter reported 15 statements after the first lock for the bet. The recorded
round is open, so its FOR SHARE returns a row before the player lock. Counting that next
statement gives 16. This correction is derived from the request and lock order on 8da52ade.

The original chat count of 8 statements and 5 rows included socket sign-in's asynchronous
room lookup. The meter now waits for that single statement and row before measuring the
send. The send has its own room lookup, which remains in the count.

| Request | Statements | After lock | Rows read |
|---|---:|---:|---:|
| bootstrap | 34 | 0 | 621 |
| explore | 108 | 106 | 231 |
| won fight | 71 | 69 | 89 |
| lost fight | 72 | 70 | 90 |
| room | 53 | 51 | 74 |
| clear site | 84 | 82 | 105 |
| gather | 61 | 59 | 178 |
| craft | 62 | 60 | 60 |
| repair | 12 | 10 | 6 |
| equip | 15 | 13 | 31 |
| buy | 11 | 9 | 9 |
| quest board | 4 | 0 | 5 |
| travel | 85 | 83 | 189 |
| guild | 5 | 0 | 3 |
| contribute | 16 | 14 | 25 |
| boss signup | 23 | 21 | 15 |
| boss 5 | 74 | 68 | 67 |
| boss 40 | 459 | 453 | 595 |
| expedition 5 | 109 | 106 | 222 |
| chat | 7 | 4 | 4 |
| leaderboard | 4 | 0 | 4 |
| bet | 18 | 16 | 11 |
