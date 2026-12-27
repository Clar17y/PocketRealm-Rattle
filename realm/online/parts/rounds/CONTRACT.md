# World events, world bosses and guild expeditions

## Implemented surface

The part owns the 31 method and path pairs in the server plan. `handles` identifies that ownership.
This checkpoint implements 23 handlers. Authentication, administrator access and season checks belong to the app.

* Read events by zone or identifier. List templates and active events for administration, spawn or cancel
  an event, and read the scheduler status. The shared events service owns effect and capacity checks.
* Spawn a boss, read a player's boss history, and read saved rounds ranked by damage. Participants can
  see the full round. Other players see numbered aliases in place of both identifiers, zero private
  counters and no automatic signup flag. The history response includes only the caller's rewards.
* List expedition gear, purchase gear, inspect cooldowns and history, launch a run, sign up, choose a
  target or healing target, start early, recover, and abandon. Administrators can fill a recruiting run
  and reset the guild's between-run timer.

The request seed determines the layout. The run row is locked before discovering its roster, and the
transaction locks players and turn banks together. Launch checks the guild balance under its lock.
Signup checks admission before debiting and inserting a member. Abandonment archives the attempt and
sets a cooldown for each member. Shop debits and issued equipment share one transaction and receipt.
The PostgreSQL trial checks duplicate purchases, admission and recovery, a lost commit during launch,
and the creation and cleanup of five temporary fighters. It checks public and private boss round reads.

The combat adapters currently build in the test target. Recorded seeds exercise a boss kill and wipe,
a forced expedition turn, a five-round wipe and all five rooms of Bandit Camp. These checks cover
damage and selected log fields. They do not exercise database settlement or clock races.

## Open differences

The full list of events, active boss list, individual boss status, signup, active expedition and detail,
forced round and automatic resolution need the shared combat and settlement services on the integrated
server. The corresponding routes and clock jobs are absent from this checkpoint. Subsequent history,
cooldowns, logs and rewards can differ when those earlier steps are missing. These are implementation gaps.

A nonparticipating administrator currently sees the public round. The app needs to convey trusted viewer
privileges for public boss reads. A role supplied in a token cannot grant this access.
The earlier base also lacks the deferred validation input for a malformed history request without a guild.

The agreed upper limit is 64 fighters per boss round. The intended refusal for a new 65th fighter is HTTP
409 with code `ROUND_FULL`. It must precede the turn debit and allow an existing fighter to change the
automatic signup flag. This limit still needs an integrated signup test.
