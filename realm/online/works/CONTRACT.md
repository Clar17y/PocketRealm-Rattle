# Worker contract

`PLACES` defaults to 2,048 waiting actions. Up to 32 requests may wait per account (`account/...`) or player
named at admission. Players first found by `roster` do not count. Other keys and server jobs have only the
queue limit. An action refused a place has not begun.

Each job reserves all its keys together. Jobs sharing any key run one after the other.
Jobs with no keys in common can run together.
The worker invokes the result callback before releasing its keys.
A hash collision can delay unrelated actions. Consistency across processes depends on PostgreSQL locks.

`Board::close` refuses new actions. Those that wait are still done, also if the database comes back only then.
Without a connection nobody takes them, and `sweep` refuses them as `late` after 8 seconds. The app calls it four times
a second until the end. `Board::beat` says how long ago the database answered. Refusing a late action does not count.

Writes lock advisory slots, seasons, bosses, expeditions and roulette rounds in order.
Each requested table takes one statement with IDs in byte order. A due job skips the attempt if a slot is
busy or any of these rows is missing or has a conflicting lock. It can wait for player, bank and guild locks.
Ordinary actions handle missing rows themselves.

Each attempt starts its draw stream at the admission seed. The reducer gets its time after
the worker's planned locks. Locks taken inside `run` do not change it.
Only a successful write or an explicitly saved refusal commits. All other results discard live events.
For a successful worker-managed write, `Tx::after_commit` callbacks run once in order,
even if only the receipt confirms the commit. Without a worker receipt they are discarded.
A refused optional step discards just its own callbacks. `Tx::if_undone` is called
when nothing of the transaction can have been saved, and always before the next try. Without that call its changes
are saved or could be. In `One` the action manages any transactions itself and cannot register `Tx::if_undone`.
The unique receipt insert resolves an uncertain commit even if the roster is empty. A probe always rolls back.
`Tx::aside` runs an optional step inside a savepoint. A permanent statement refusal logs the state and fixed SQL,
undoes that step and returns `None`. Only a successful step returns messages or settlement entries for the caller
to append. Undoing a step drops its delivery and calls its undo callback, preserving earlier callbacks.
Lost connections, conflicts, timeouts, read-only writes, unsent statements and errors managing the savepoint
still fail the attempt. `One` cannot run an optional step. The outer receipt covers all surviving steps.
`Tx::refused` writes the same kind of line for a refused read that the answer hides.
A `View` runs in a read-only snapshot without locks and without a receipt. If the database refuses a write there
(SQLSTATE 25006), the snapshot ends and the same action starts again as `Write`, with the same draws and a new time.
Such an action has to look before it writes, because the database refuses even an UPDATE that finds no row.
If a lock or a statement then takes too long, a page that knows `as_saved` shows what is saved instead of 503 `BUSY`.
Its try is rolled back, and it starts again in the read-only snapshot, once. If that takes too long too, the
failure names the first cause.
Probe errors leave the outcome unknown. Retrying a `Write` requires proof it did not commit.
A season merge keeps its transfer count and checks any pending receipt before resuming.
The admission budget includes queueing, retries and receipt recovery. SQL calls reserve their socket timeout.
After a deadlock (40P01) the worker rolls back and waits up to 20 ms before retrying, within the same
budget. The other transaction can take the released row. There are at most three attempts in total.

The door drops invalid or reserved `Done.headers` entries. The rest override defaults such as
`cache-control`. A response with a custom `content-type` gets no automatic entity tag.
Responses with status 204 or 304 omit `content-type`.

A failure reports its kind, state and up to 120 characters of SQL without parameter values.
If opening a connection fails, `connect` replaces the SQL. The state can be a SQLSTATE, `lost`, `unsent`,
`replan`, `row` (unexpected data), `late`, `full` or `random` (seed failure).
The worker can report `57014` before sending SQL if too little time remains.

## Packets of an action

In a `Write` statements can wait for the next packet of [the database boundary](../base/CONTRACT.md#packets).
In all other modes `Tx::tell` and `Tx::one` are sent at once, and `Tx::soon` does nothing.

- `Tx::tell` is for a change of which nobody needs the answer. A statement that the database can refuse for a reason the
  rules expect needs `ask`, because the refusal of a `tell` comes out of a later call.
  Nothing may wait when it is asked, or the refusal could be that of an earlier change. `aside` sees to that.
- `Tx::one` is for an UPDATE or DELETE that has to hit exactly one row. Otherwise somebody has changed what the action has read,
  and it starts again from its beginning, like after every `replan`.
- `Tx::soon` runs a step that comes later up to its first question without an answer. This question travels with the next
  packet, and the step stops there. It may compute and draw before it, but do nothing else: its draws are put back, and a
  change, a callback, an optional step or a lock ends it. Its failures do not count, because the real call says them again.
- `Act::ahead` does this for the first questions of `run`. They travel behind the statement that locks the players, so they see
  what the previous holder has saved. What others may change without this lock, such as a guild's bonus or a world event,
  counts as it was at that moment. `Tx::now` is 0 there, because the time is taken after the lock.

The beginning of each transaction waits for its first question. A refused action throws away what waits, also a statement that
would have failed. What waits goes out with the savepoint of an optional step, and what the step says goes out before its end.
So a failure of an earlier change is never taken for its own, and the other way round. Changes travel with COMMIT, and a lost
answer is settled by the receipt as before. Only a `View` that has become a `Write` sends them before it, because it can still
show what is saved if one of them takes too long.

## A shared world

All of this rests while `onlinelink::shared()` is `None`: a server alone sends the same statements in the same order.

`Act::enter` runs once before the first transaction and `Act::leave` once after the last one. A lock from `enter` therefore
covers every try and the question about a lost COMMIT. `enter` can end the action before the database hears of it.
`leave(false)` says that nobody knows whether the change is saved. Such a lock has to stay until its time is over.
An action has `BUDGET` (15 seconds) from its admission, and no statement or COMMIT is sent that could last longer.

After a saved write the worker deletes what an original remembers of a player: `equipment:stats`, `guild:member`,
`guild:modifiers` and `player:zone`, in one `DEL` for all locked players and all members of the locked guilds.
The members are read when the guilds are locked, before `run`. So whoever leaves is among them, and whoever joins is a locked player.
`Tx::forget` adds one more key, and `Tx::shared` says whether it is worth a question to find it.
The command goes out after the COMMIT and before the callbacks and the answer.
It waits at most 250 ms. After that it stays in the queue of `onlinelink`, because deleting twice does no harm.
If the outcome of the COMMIT stays unknown, the copies are deleted too. A server that read the old row just before the COMMIT can
still write its copy afterwards. Two originals have the same gap, and the copies end after 60 to 600 seconds.

`Tx::strict` makes the transaction `SERIALIZABLE`. PostgreSQL allows this only before the first read and refuses it later with
25001. Then the same try starts again, strict from its BEGIN on and with the same draws. If another strict transaction was
first, 40001 costs a try, and the next one sees what the other has saved. An action of the kind `One` cannot be strict.

`src/act/tests.rt` plays these orders on a small PostgreSQL and a small Redis of its own: a lock that is taken, Redis away,
a lost answer, an outcome that stays unknown, and a server alone.

The scheduling and retry rules live in `desk`. The database protocol, callback ordering and timing are
system boundaries exercised by the trials. There is no deduplication of a new request or delivery after process death.
