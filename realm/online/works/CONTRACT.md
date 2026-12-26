# Worker contract

One board key runs at a time. The worker invokes the result callback before releasing its keys.
A hash collision can delay unrelated actions. Consistency across processes depends on PostgreSQL locks.

Each attempt starts its draw stream at the admission seed. The reducer gets its time after all locks.
Only a successful write or an explicitly saved refusal commits. All other results discard live events.
The unique receipt insert resolves an uncertain commit even if the roster is empty. A probe always rolls back.
Probe errors leave the outcome unknown. A retry needs evidence that the previous attempt did not commit.
The admission budget includes queueing, retries and receipt recovery. SQL calls reserve their socket timeout.

The scheduling and retry rules live in `desk`. The database protocol, callback ordering and timing are
system boundaries exercised by the trials. There is no deduplication of a new request or delivery after process death.
