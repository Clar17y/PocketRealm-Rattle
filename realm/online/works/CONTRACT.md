# Worker contract

At most 2,048 actions wait, and 32 requests of one player or one account (`account/...`). A player in
an action of somebody else counts too. Shared keys of other kinds and actions that the server puts by
itself have only the common limit. Whatever gets no place has not begun.

One board key runs at a time. The worker invokes the result callback before releasing its keys.
A hash collision can delay unrelated actions. Consistency across processes depends on PostgreSQL locks.

After advisory slots, a write locks each nonempty set of seasons, bosses, expeditions and roulette
rounds in that order, one statement per table with IDs in byte order. A timer skips the entire attempt
if any requested row is absent or already locked. Ordinary actions handle missing rows themselves.

Each attempt starts its draw stream at the admission seed. The reducer gets its time after all locks.
Only a successful write or an explicitly saved refusal commits. All other results discard live events.
`Tx::after_commit` is called when a success is saved, also if only the receipt shows it. `Tx::if_undone` is called
when nothing of the transaction can have been saved, and always before the next try. Without that call its changes
are saved or could be. An action of the mode `One` has no transaction, so it can't ask for that call.
The unique receipt insert resolves an uncertain commit even if the roster is empty. A probe always rolls back.
A `View` runs in a read-only snapshot without locks and without a receipt. If the database refuses a write there
(SQLSTATE 25006), the snapshot ends and the same action starts again as `Write`, with the same draws and a new time.
Such an action has to look before it writes, because the database refuses even an UPDATE that finds no row.
If a lock or a statement then takes too long, a page that knows `as_saved` shows what is saved instead of 503 `BUSY`.
Its try is rolled back, and it starts again in the read-only snapshot, once. If that takes too long too, the
failure names the first cause.
Probe errors leave the outcome unknown. A retry needs evidence that the previous attempt did not commit.
The admission budget includes queueing, retries and receipt recovery. SQL calls reserve their socket timeout.
After a deadlock (40P01) the worker rolls back and waits up to 20 ms before retrying, within the same
budget. The other transaction can take the released row. There are at most three attempts in total.

A header in `Done.headers` reaches the client and replaces the server's own header of that name:
`done.headers.push(("cache-control".to_string(), "private, max-age=60".to_string()))`. An action that
sends something else than JSON names its `content-type`, and then the answer has no entity tag.

A failure carries its kind, the SQLSTATE and the first 120 characters of the last statement. Values
never stand in a statement, so this text can go to a log. Without a refusal of the database the
state is a word: `lost`, `unsent`, `replan`, `row` (a row that no rule expects), `late` or `full`. For a
connection that nobody could open the statement is `connect`.

The scheduling and retry rules live in `desk`. The database protocol, callback ordering and timing are
system boundaries exercised by the trials. There is no deduplication of a new request or delivery after process death.
