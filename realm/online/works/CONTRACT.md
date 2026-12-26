# Worker contract

One board key runs at a time. The worker invokes the result callback before releasing its keys.
A hash collision can delay unrelated actions. Consistency across processes depends on PostgreSQL locks.

Each attempt starts its draw stream at the admission seed. The reducer gets its time after all locks.
Only a successful write or an explicitly saved refusal commits. All other results discard live events.
The unique receipt insert resolves an uncertain commit even if the roster is empty. A probe always rolls back.
Probe errors leave the outcome unknown. A retry needs evidence that the previous attempt did not commit.
The admission budget includes queueing, retries and receipt recovery. SQL calls reserve their socket timeout.

A header in `Done.headers` reaches the client and replaces the server's own header of that name:
`done.headers.push(("cache-control".to_string(), "private, max-age=60".to_string()))`. An action that
sends something else than JSON names its `content-type`, and then the answer has no entity tag.

A failure carries its kind, the SQLSTATE and the first 120 characters of the last statement. Values
never stand in a statement, so this text can go to a log. Without a refusal of the database the
state is a word: `lost`, `unsent`, `replan`, `row` (a row that no rule expects), `late` or `full`. For a
connection that nobody could open the statement is `connect`.

The scheduling and retry rules live in `desk`. The database protocol, callback ordering and timing are
system boundaries exercised by the trials. There is no deduplication of a new request or delivery after process death.
