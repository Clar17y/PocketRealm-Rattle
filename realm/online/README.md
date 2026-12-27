# Adding an online route

Follow [hero](parts/hero/src/lib.rt) for a read of the turn bank and an administrator's grant.
The latter changes the bank and inserts the audit row together. Both use the same proved rules as the local game.

1. Add a library and tests in `parts/NAME`. Give it a `route` function with the signature in `hero`.
   Register its library in `app/BUILD.bazel` and both `handles(&Route) -> bool` and `route` in
   `app/src/entry.rt`. Use the same selector in dispatch and in the test.
   Match the method and route pattern. The app test counts owners for all 238 table entries.
   A unique owner can still have unfinished handlers. Check the responses in replay.
2. Entry has already found the pattern, checked the token and guards in order, and called `api::routes::check`.
   Match the route with its checked `api::Input`. Copy only the needed fields, claims, request ID and seed
   into the action. Use `onlineparts::refused` with the request ID
   or `onlineparts::json` with a complete JSON value. Never put a secret in an answer or log.
3. Implement `onlineworks::Act`. Choose `One` for one SELECT, `Snapshot` for several consistent reads, and
   `Write` for changes. Use `View` for a page that only occasionally writes. It starts as a snapshot
   and restarts as a write on SQLSTATE 25006. List the known player IDs, possibly none. The board prefixes these with
   `p/`. Add early shared keys such as `boss/ID` in `shared_keys`. Leave late tax credits off the board.
4. For writes, `locks` discovers roots. The worker locks slots, seasons, bosses, expeditions and wheels in that order.
   Use a season lock only for administrative work or a merge. Under those locks, `roster` adds players. Then the worker
   takes players and banks, asks `guilds` and locks those guilds. Recheck tentative targets. Return `Fault::Replan`
   if one moved outside the set. Never acquire an extra player late.
5. In `run`, read through `Tx::ask` with fixed SQL and typed parameters. Calculate from fresh rows, `tx.now` and
   `tx.rng` before writing. Call other rules with this transaction. Never submit a nested job.
   Only a refusal whose writes must survive gets `save_refusal`. Put messages in delivery order in `Done.live`.
   Clock jobs submit the same actions with `Locks.due` and recheck the round, status and deadline under lock.
6. Add cases in `trial/check.py` for both the response and the changed rows. Include a refusal, a retry and any
   shared lock. Compare against the recorded original and run the proved targets before handoff.

[Account routes](parts/entry/CONTRACT.md) also need a signing key. The application dispatches them
separately. A password request goes to the preparation queue first and returns to the same board
as every other write. Socket actions also use the board. Send a committed event to a room, an
individual socket or a session revocation target through `Done.live`.

Apply the original migrations and [private tables](trial/receipts.sql) before starting the server.
For an existing installation, add any missing tables, including `rattle.roulette_phase` and `rattle.season_board`.
The comparison program accepts only the disposable database. The prototype spend endpoint requires that
database and `ONLINE_TRIAL=1`. It exists for the contention and recovery trials.
