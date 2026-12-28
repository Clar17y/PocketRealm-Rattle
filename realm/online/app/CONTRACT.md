# Server entry

The door owns client addresses, HTTP limits, upgrades, polling and WebSocket frames. A route
checks its guards in order and validates fields last. Season and administrator reads resume at the next guard.
Unknown paths under /admin return 404 for everyone. The original checks access first and can return 401 or 403.
The same holds elsewhere: 32 of the original's 36 routers ask for the session before they look for the address.
Administrator routes check the account role on every request. A missing account or a revoked
role returns 403. A failed role lookup returns 500. A token alone cannot grant this access.
The desk writes its note about an action in the transaction of the action. For an administrator whose character is gone the
note fails and the answer is 500, as in the original. Here nothing has happened then. The original keeps the event, the boss
or the season.
For the nine routes marked in the route table the part sees a refusal of the fields as `Input::Refused`
and answers after it has looked at the state. If no part takes such a request, the refusal is the answer.
Only an ended season is refused with 403. Every other state than active is 503, like a missing season.
A query that nobody can decode keeps its raw text, and a field without a name or named `__proto__` doesn't count. The
original also turns more than twenty values of one name into an object and splits a field at `]=` before `=`. Here they
stay a list, and the first `=` splits. A path segment that nobody can decode is a 500, but only for somebody who passes the
sign-in. The role at the administrator's desk, the PvP limiter and the season of the quests and of `/combat` count before it
too, because the original asks for them at the whole router. Every other limiter, season and role comes behind it.
Exactly one registration owns each route. The app handles health and dispatches the other
twenty-four entry routes to the accounts crate. Each remaining route goes to one part. A registered
part that returns no action still gives a 404 or the deferred refusal.

The website locks a button only while its request runs, and these answers come sooner. When double clicks were tried, half of
them came within 13 ms, in the original within 46 ms. So the second click more often counts as an order of its own.
Where rows carry the same time, or a list has no order at all, PostgreSQL decides, and the two servers ask in different ways.
The start page's bag, buffs, sites, members of a guild, skills and worn pieces can come in another order, and so can the
skills in a reply, the stash, guilds of the same level and the wear of two pieces in a fight. A draw from such a list can
meet another entry, such as the family of an event or a member of a party. A real clock seldom gives two rows the same time.
Both servers let the ID decide between equal scores, and for some lists between equal times: places in a ranking, the
targets of Vex, the news that an NPC mentions. Each server draws its own IDs, so the winner can differ.
A player who is knocked out and carries too much is told `IS_RECOVERING`. The original runs both checks at once, and the
faster one answers, sometimes with `OVER_ENCUMBERED`.

A visit writes the time of the last activity at most once a minute per player, for each route with a
sign-in and for the rankings if somebody has signed in. It comes behind the request itself, and because
it can happen twice without harm it has no receipt. A failed update clears its reservation.
After each successful sign-in or refresh the server checks for expired events. It looks for new events
at most once a minute for all players.
With mail enabled the answer about a forgotten password goes out before the work, so its time tells
nothing about the address. A failure of the work is only in the log. Without RESEND_API_KEY the server
refuses resend and forgot-password with 503 EMAIL_NOT_CONFIGURED before any visit or account lookup.
The production seed comes from system randomness.
Only standstill uses the request ID as seed and a fixed clock for the door and actions.

PASSWORD_THREADS (default 2) prepare at most 32 outstanding password jobs, and 8 of these places
are only for a sign-in. An account has one job that runs and one that waits. A sign-in and a
registration count for their e-mail address, a reset for its token. They release their connections
before bcrypt and submit results back to the door. Admission to the board includes time already
spent preparing. Overload gets a busy answer.

CONNECTIONS (default 4096) limits the open connections, and seven eighths of them can be live. An open page of
the website holds one live connection, so by default at most 3,584 pages can be open. The connections to the database
and the letters need open files too. If the system's limit of open files leaves less than CONNECTIONS beside them, the
server says so at its start and takes only what is left. With fewer than 8 left it doesn't start. It can't raise that
limit itself.

PER_ADDRESS (default 256) limits the connections of one address. It stays the same with fewer CONNECTIONS, so
lower it too if one address may not take them all. See the door and the live part for the other limits of
connections and events.

A committed action queues its answer and live batch before releasing the board keys. The bridge
handles upgrades, heartbeats and session revocation. Membership reads and chat commands run on
the board. A message for the room of a zone or a guild waits for a read of the players who listen
there. Each room has its own queue, and one read serves all that waited when it began. Everything
else goes out at once. After a failed read or without a place on the board nobody sees the message,
and it is asked again after 250 ms. It leaves after 30 seconds, and beyond 256 in one room the newest
does. Delivery is best effort.
The send cooldown is two seconds for world and one second for each other channel type. Whoever is
too fast hears so without the database. Pins read the role and nothing else, without a lock or a receipt.
The people part saves admitted sends and reads the current title. The end of a season can remove a hero whose page is
still open. The page then belongs to no zone and no guild, and the hero still speaks in the world room, without a title.
After a sign-in or detach,
the bridge supplies the distinct player IDs for friends lists and profiles in this process.
This update is independent of the one-second delay on chat presence broadcasts.

Production has one periodic thread. Due seconds cover boss and expedition rounds and roulette,
minutes cover spawns, latency writes and weekly jobs, hours cover private cleanup and days cover latency retention. A skipped interval produces one scan per slot.
Cleanup removes receipts older than an hour, 10,000 in each second until none is left. It needs the
index on `made`. The rounds service supplies the boss, expedition and spawn actions. Office
settles expired roulette rounds. All four jobs publish their messages only after the board reports success.
The weekly plan schedules just one category at a time by completion callback. Each commit can
publish its events. Failure of a piece still lets its siblings run. A full board leaves the rest for
the next scan. Each piece rechecks the week and completion marker under the same database slot.
Each sweep retries failed or full batches on the next second. A locked session is skipped until
a later sweep. Sessions expire on read regardless of the sweep. Standstill disables this timer. The disposable contention fixture with
ONLINE_TRIAL=1 runs cleanup alone so that unrelated clock writes cannot take its COMMIT cuts.

For the routes selected by Office, production records one sample when the final response is ready.
This includes guard waits, queueing and worker time, excluding the socket write. Samples use the
matched route pattern and status. A minute tick sends a nonempty batch to the board, independently
of spawning. These measurements are best effort. A failed submission or write loses that batch,
and stopping can lose a partial minute. Standstill and the contention fixture record samples but never save them.

## One line for each failure

Each answer from 500 on and each failed action in the background writes one line to stderr:
time, request ID, method, pattern of the route, status, code, SQLSTATE or a word of the worker,
and the first 120 characters of the last statement. `-` means unknown. Actions in the background
have the method `background` and their name as the pattern, refusals of the door `door` and the cause.
No line has a path, a header, a body, a message or a value. The write blocks if nobody reads stderr.

    2026-12-26T21:00:00.000Z 49b2bb4e-... GET /api/v1/turns 500 INTERNAL_ERROR 42703 SELECT t.current_turns, ...

## Stopping

SIGTERM and SIGINT close the listener and end all live sessions at once, a waiting poll with its last
packet. The board closes when no request is on its way any more, from its first byte to its last check, so
everybody who has asked gets an answer. The process ends when the workers are done and the answers are
written, after 20 seconds at the latest. The [mail sender](../mail/CONTRACT.md) drops waiting letters
and shares this deadline with the other workers for its current delivery.

## In the comparison

The original starts anew for each suite, with an empty Redis. The candidate gets all suites of one run in one
process. The comparison empties the private tables together with those of the game (reset in
online/reference/storage.mjs), including both scheduler cooldowns.
What else lives in memory outlasts a suite, such as the pause between two chat messages of a player.
Only a new process for each suite would be exactly like the original.

## Health and startup

Startup checks the private schema and the generated game table descriptions before listening.
The application installs absent private tables and the receipts index in one PL/pgSQL block under
a transaction advisory lock, including weekly jobs and scores, seasonal ranks, pending loot, both fight sessions,
attempts, cooldowns, the season merge failure queue and the roulette phase.
The same block builds two nonunique indexes on game tables for season merges, each only if it is
missing. So a start beside a running server waits for no open write, and a role that does not own
those tables can start once their owner has built both. Without one the startup names it and stops.
The merge budget starts before the role check. A season that is ending refuses the same actions as one that has ended.
Existing rows survive. Incompatible columns or missing conflict keys fail the startup probes. The private tables have no references to public rows.
The same script serves live and frozen clocks. Liveness is independent of the database.
Readiness requires a connected worker and a recent database response. Draining takes precedence.
The full health view stays informational.

Replay degraded and draining separately. Only standstill reads REFERENCE_DEGRADED=1 and
REFERENCE_DRAINING=1. The first checks the fixture schema, then connects workers to a closed
loopback port. Ready reports 503 error and full health reports 200 degraded. The second
keeps the database connected and ready reports 503 shutting_down. Live stays 200 in both.
The probes trial also disconnects a running server and checks that it recovers.

Hosted startup requires a production origin list, one trusted proxy, a signing key and a secure
database address unless private transport is explicitly enabled. Validate before opening the database.
With a mail key it also requires APP_URL and a nonempty EMAIL_FROM, because the original's default
address leads nowhere on a public site. Origins must have the form that a browser sends, without capital
letters or a default port. The door compares whole texts, so any other form would shut out the website.
The original starts without these checks.
See [hosting](../HOSTING.md) for the network boundary and settings. Only the disposable loopback
fixture with an ephemeral port keeps the development defaults and original lifetime parsing.
The comparison executable accepts the passwordless local replay database.

## Operator commands

The [account commands](../parts/entry/CONTRACT.md#email-links) `online link verify NAME` and
`online link reset NAME` print a private link after commit. The reset command also confirms the address.
Both check APP_URL first and change nothing without a valid one.

Only the live executable accepts commands. The health command connects to the configured
listener and checks the HTTP status of GET /health/live. The check command needs the database
settings alone. It checks the original columns, keys and enums first. In one repeatable read,
read-only snapshot it scans the [numeric and structural bounds](src/sql/check.sql), looks up
content in the rule catalogues, and checks combat slots and bonuses with the play adapters.
It reports every failing key it finds without dumping row contents. A schema mismatch stops
the row checks. It rolls back, never creates private tables, and never starts game jobs.
Exit codes are 0 for clean, 1 for incompatible data or schema, 2 for incomplete inspection.
This checks stored inputs. It cannot predict every combination of future actions or draws.
