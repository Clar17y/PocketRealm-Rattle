# Database boundary

One worker owns each connection. The extended protocol binds text or null. PostgreSQL infers parameter types.
A refusal describes a known failure. A lost reply ends the connection and may hide a successful commit.
Only an open transaction ending with the COMMIT tag counts as confirmed.
Both read-write and repeatable read-only starts must leave the connection in a transaction.

Each new connection sets the session time zone to UTC and extra_float_digits to 3.
A deadline spans statements. Socket timeouts track the time left for each query.
A call is refused early if its full timeout no longer fits. A shortened recovery connection is discarded.
This layer trusts the database, driver and system clock. It never logs credentials or database error text.
`last` is the beginning of the last statement, without its values.

## Packets

Every answer costs the way to the database and back. So a statement can wait until somebody needs an answer, and then
everything that waits goes out as one packet, with one `Sync` at its end.

| Call | What it does |
|---|---|
| `ask` | Sends what waits and then this statement, and returns its answer |
| `tell` | Lets a statement wait. Nobody needs its answer |
| `one` | The same for an UPDATE or DELETE without RETURNING that has to hit exactly one row. If it does not, the packet fails with `Missed` |
| `keep` | The same as `tell`, and `kept` returns the answer after the packet |
| `note` | Lets a question wait that somebody will ask soon. Anything but a plain SELECT is left out |
| `send` | Sends what waits |
| `undo` | Throws away what waits and rolls back an open transaction |

1. **Order.** The database runs the statements in the order in which they were said. Each one sees what the ones before it
   have done, and takes its snapshot after them.
2. **Failure.** After the first failure the database skips the rest, also a COMMIT. The failure comes out of the call that sent
   the packet, and `last` names the statement that failed.
3. **Answers that came ahead.** `ask` returns the answer of an earlier `note` without a packet, as often as somebody asks, unless a
   statement said since then can have changed it. An INSERT or UPDATE drops each answer whose text contains the name of its
   table, here or on its way. A DELETE, a lock, a start or end of a transaction or savepoint and every statement of another
   kind drop all of them. So the text of a question has to name every table that it reads. It must not reach one through a
   function or a view of our own, and there is none. The rule doesn't see what a trigger changes in another table. Some raise
   the revision of the content, and `leave_road_scene` deletes the [scene that waits](../ROADS.md#who-meets-a-scene) when a player
   changes the zone. So never ask for `player_road_scenes` ahead of such a change. Nobody does.
   The rule sees only what this action does. If a decision needs the newest state of a row that others can change, lock the
   row before the question about it, because a statement in between can wait for them.
4. **COMMIT.** It travels with the changes before it. Without its answer nobody knows whether any of them is saved.
5. **Nothing is sent twice.** A packet without an answer ends the connection.
6. **Limits.** We take no answer before we have written everything, and the server reads nothing while it waits for us to take one.
   So at most 32 KiB may follow the first statement that can have a long answer. Changes without RETURNING have short ones, so
   many long changes still are one packet, for example 195 with ten values each. More goes out in parts with one wait each, and
   no part follows a failure. All parts together have the time of one statement. So two slow ones can fail together although each
   alone would be in time. New texts in one packet can take the number of prepared statements over `kept`, by less than their
   number.

With `AGAIN` every answer that came ahead is asked once more when somebody takes it, and a difference is refused with the code
`ahead`. Only the order of rows may differ if the question doesn't name one. Only the comparison program and the trials switch it on.
