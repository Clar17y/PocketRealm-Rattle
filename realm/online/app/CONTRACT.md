# Server entry

The door handles client addresses, HTTP limits and upgrades. The live transport handles polling and WebSocket frames.
A route checks its guards in order, then its fields. Season and administrator reads resume at the next guard.
Unknown paths under /admin return 404 for everyone. The original checks access first and can return 401 or 403.
Of the 36 routers mounted after JSON parsing in the original, 32 check the session before matching the route.
Administrator routes check the account role on every request. A missing account or a revoked
role returns 403. A failed role lookup returns 500. A token alone cannot grant this access.
When an administrator spawns an event or a boss or creates a season, the change and its audit commit together.
If the administrator's character is gone, the audit fails and the server returns 500. The original keeps the change.
For season actions, the audit can name the permanent character after a merge.
A merge writes its audit with the final report. A failed audit leaves earlier rankings and transfers intact.
If the worker gives up after a partial commit, the server returns 500 `RESULT_UNKNOWN`.
Nine routes pass field errors to the handler as `Input::Refused`. It can check game state first.
By default boss detail and signup return the error without checking due rounds.
With browser push, the app runs the [due jobs](../parts/rounds/CONTRACT.md) before selected
pages. They share the original admission time. A callback resumes the request after each job.
The season guard skips tokens without a season ID. It accepts `active` and returns 403 for `ending` or `ended`.
Other states and missing season rows return 503.
The app decodes query names and values separately. If decoding fails, it keeps escapes but replaces `+` with a space.
It ignores empty names and `__proto__`.
The first `=` splits each field, even if `]=` comes later. Repeated values stay in a list even after the twentieth.
The original uses Express. Whether it splits at `]=` first or turns more than twenty
values of one name into an object is unverified.
An undecodable path parameter returns 500 after router guards, even on public rankings and the hall of fame.
Router guards include sign-in, the administrator role, the PvP limit and the season check for quests and combat.
The app reports decoding errors before it checks route-specific guards.
Each route has one owner. The app handles health and sends the entry routes to `onlineentry`.
A bot request uses the trimmed bot header alone. Entry compares fixed-size digests before checking fields.
If a part returns no action, the app returns the deferred refusal or 404.

Some buttons become available again when the reply arrives. In single trials, second clicks counted on more buttons
on the Rattle server than on the original. In group play, 19 of 282 counted on Rattle and 17 of 98 on the original.
PostgreSQL can return tied rows or unordered lists in different orders on the two servers.
The start page's bag, buffs, guild members, skills and worn pieces can come in a different order.
So can sites on the combat screen, skills in replies, the stash, guilds of equal level and wear reports in a fight.
A draw can pick another event family or party member. Even with a live clock, starting skills share a reset time.
Both servers let the ID decide between equal scores, and for some lists between equal times: places in a ranking, the
targets of Vex, the news that an NPC mentions. Each server draws its own IDs, so the winner can differ.
When exploration starts, this server checks recovery before weight. The original's `assertCanAct` checks both at once.
A recovering player carrying too much can then get `OVER_ENCUMBERED` instead of `IS_RECOVERING`.
Both servers check recovery first for travel.

Each process tries to record one visit per player per minute across routes that require sign-in and rankings
with a signed-in viewer. A full map or queue can skip it. The visit can run while a password change is still
in preparation. The update keeps the later of the stored time and the visit time,
even across servers. Repeating it is harmless, so it needs no receipt. A failed update clears its reservation.
After a successful login or refresh the server tries to queue an event check. The job expires stale events.
It checks for new events at most once a minute across all players.
With mail enabled the server tries to queue a password reset. It gives the same reply for every address
without waiting for the lookup. Failures go to the log. Without `RESEND_API_KEY`, resend and forgot-password
return 503 `EMAIL_NOT_CONFIGURED` before any visit or account lookup.
The production seed comes from system randomness.
Only standstill uses the request ID as seed and a fixed clock for the door and actions.

The password pool (`PASSWORD_THREADS`, default 2) allows 32 jobs, with 8 places reserved for sign-in.
Each key allows one running job and one waiting job. Sign-in and registration use the email address.
A reset uses the token. A password change uses the account ID. Workers release their connections before bcrypt
and send results back to the door. Board admission includes preparation time. Overload gets a busy answer.

`CONNECTIONS` defaults to 4,096. At startup the server lowers this limit if there are too few file descriptors.
It reports any reduction and refuses to start with fewer than eight slots.
The server reserves one slot for every full group of eight. That leaves up to 3,584 live sessions by default.
This limits connected pages, not open ones, because a page can stay open while disconnected.

PER_ADDRESS (default 256) limits the connections of one address. It stays the same with fewer CONNECTIONS, so
lower it too if one address may not take them all. See the door and the live part for the other limits of
connections and events.

Before releasing board keys, a committed action normally queues its reply and live messages.
In a shared world, after deleting a refresh token for logout or changing a password, the worker
queues the local revocation and tries each Redis publication in order for up to half a second before replying.
If the link cannot start a write, the sending thread gets the notice for up to five seconds.
It never repeats a possible write. A Redis failure does not undo the change.
A crash after commit can still prevent notification.
Payment confirmation queues a status read after the grant and replies later. The bridge
handles upgrades, heartbeats and session revocation. Membership reads and chat commands run on
the board. A message for the room of a zone or a guild waits for a read of the players who listen
there. Each room has its own queue, and one read serves all that waited when it began. Everything
else goes out at once. After a failed read or without a place on the board nobody sees the message,
and the server retries after 250 ms. Between reads it drops messages aged 30 seconds or more.
A successful read releases its batch regardless of age. A room with 256 waiting messages drops new arrivals.
The live event limit runs before any lookup. The channel cooldown follows a database membership check.
It lasts two seconds for world chat and one for other channels. Pins read only the role, without a lock or receipt.
The people part saves admitted sends and reads the current title. The end of a season can remove a hero whose page is
still open. The page can still count in its old zone until checks clear its cached zone
and guild. The hero can still speak in the world room without a title.
After a sign-in or detach,
the bridge supplies the distinct player IDs for friends lists and profiles in this process.
This update is independent of the one-second delay on chat presence broadcasts.

One production thread schedules boss and expedition rounds and roulette every second.
With the bot key set, the production scheduler runs `Slot::Discord` at startup and every five minutes.
It removes up to 10,000 unlocked notices delivered more than 30 days ago and checks full turn banks for players with the preference enabled.
Each preference has its own transaction. The next scan picks up missed work.
It schedules spawns, latency writes and weekly jobs every minute, private cleanup hourly and latency retention daily.
After a gap it scans each due slot once.
Each cleanup pass removes up to 10,000 unlocked receipts older than an hour. It needs the index on `made`.
The rounds service supplies the boss, expedition and spawn actions. Office
settles expired roulette rounds. All four jobs publish their messages only after the board reports success.
The weekly plan schedules just one category at a time by completion callback. Each commit can
publish its events. Failure of a piece still lets its siblings run. A full board leaves the rest for
the next scan. Each piece rechecks the week and completion marker under the same database slot.
Each sweep retries failed or full batches on the next tick. A locked session waits for a later sweep.
Sessions expire on read regardless of the sweep. Standstill disables the timer.
The disposable fixture with `ONLINE_TRIAL=1` runs only cleanup to isolate its `COMMIT` tests.

For routes selected by Office, timing stops when the app has its answer, before the door builds the HTTP reply.
This includes guard waits, queueing and worker time. Each action, method and route pattern has a bucket of durations
and three status counts (below 400, 400 to 499, 500 and above). Each minute the app tries to queue a nonempty batch
independently of spawning. A failed submission or write loses the batch. Stopping can lose a partial minute.
Standstill and the contention fixture record samples but never save them.

## One line for each failure

`LOG_LEVEL` accepts trace, debug, info, warn, error, fatal and silent in that order.
Startup rejects other values. Diagnostics for a failed start and operator commands stay visible.
The first info line gives the release from `APP_VERSION` or the program version if the setting is absent or blank.
The listener, disabled mail and shutdown notices use info.
At info a confirmed disband reports just the guild and leader IDs, also after receipt recovery. A reduced connection limit uses warn.
For status 500 and above, the app writes an error trace to stderr. It lists time, request ID, method, route pattern,
status, error code and SQLSTATE or worker state. It includes up to 120 characters of the last SQL statement
when available. Without a worker failure, `-` fills both state and statement. An empty
statement after a state is omitted.
With error logging on, the door logs `499 CLIENT_LEFT` once if it sees a half-close before taking the reply.
The number is for the log only. The action can still commit or fail. Health and live connections are excluded.
Background traces use `background` and the job name. The door uses `door` and the cause for up to 1,024 faults per pass.
Repeated board refusals for one room share a trace. Round retries log `background`, kind, public ID, status and delay.
Logs can include a client request ID. They omit bodies and bound values. A full stderr pipe can block the writer.

    2026-12-26T21:00:00.000Z 49b2bb4e-... GET /api/v1/turns 500 INTERNAL_ERROR 42703 SELECT t.current_turns, ...

## Stopping

SIGTERM and SIGINT close the listener and end all live sessions at once, a waiting poll with its last
packet. The board closes once no HTTP request is pending and the main thread has collected and
handled every payment pool reply, including those for disconnected buyers. In a shared world it also waits
for accepted chat and pin jobs, their questions to other websites and their membership reads. Traffic
from other websites alone does not hold the board open. An action that still waits on the board then, such as
one of a player who has left, is done if a worker gets a connection before its 8 seconds are over. If the player has
left an action of several steps, the closed board refuses the steps that are not on it yet. The loop exits when board workers,
push and the [mail sender](../mail/CONTRACT.md) finish and all clients disconnect, or after 20 seconds.
Timeouts and shutdown can cut replies short. The sender drops queued letters and shares the deadline for its delivery.

## In the comparison

The original starts anew for each suite, with an empty Redis. The candidate gets all suites of one run in one
process. Each suite starts with empty private tables, including both event cooldowns.
In `online/reference/storage.mjs`, `reset` handles the game tables differently.
Local replay truncates and reloads game tables. External replay applies the differences and resets the spin sequence.
What else lives in memory outlasts a suite, such as the pause between two chat messages of a player.
Only a new process for each suite would be exactly like the original.

## Health and startup

Startup checks the private schema and the generated game table descriptions before listening.
The application installs absent private tables and the receipts index in one PL/pgSQL block under
a transaction advisory lock, including weekly jobs and scores, seasonal ranks, pending loot, both fight sessions,
attempts, cooldowns, the season merge failure queue and the roulette phase.
The block builds two nonunique indexes for season merges, skipping each one that exists.
If both exist, the server need not own either game table.
Building a missing index can wait for writes. If the role cannot act for the owner, startup names the index and stops.
The merge budget starts before the role check.
Existing rows survive. Startup plans inserts with `ON CONFLICT` for every private key.
It checks both keys of `rattle.week_jobs` and `rattle.season_board`. The private tables have no references to public rows.
The same script serves live and frozen clocks. Liveness is independent of the database.
Readiness requires a connected worker and a board heartbeat less than three seconds old.
Draining takes precedence.
The full health view stays informational.

Replay degraded and draining separately. Only standstill reads REFERENCE_DEGRADED=1 and
REFERENCE_DRAINING=1. The first checks the fixture schema, then connects workers to a closed
loopback port. Ready reports 503 error and full health reports 200 degraded. The second
keeps the database connected and ready reports 503 shutting_down. Live stays 200 in both.
The probes trial also disconnects a running server and checks that it recovers.

Hosted startup requires `NODE_ENV=production`, a list of origins and a signing key.
Set `TRUST_PROXY` to the number of trusted proxies, from 1 to 8.
The database requires TLS unless `ALLOW_INSECURE_DATABASE=1`. A [shared world](../SHARED.md) needs a `REDIS_URL` that answers
before the first change of the database, and TLS unless `ALLOW_INSECURE_REDIS=1`. Only a shared server checks for near
spellings of `REDIS_URL`. Failure to start the Redis sender, question thread or listener exits with code 2 before
serving requests. The listener subscribes in the background and retries if Redis refuses it.
With a mail or Stripe API key, hosted startup also requires a valid `APP_URL`.
`EMAIL_FROM` defaults to `noreply@pocketrealm.gg`. Hosted servers with mail enabled reject
a blank value. The door compares origins literally.
Use lowercase and omit default ports. The signing key `JWT_SECRET` needs at least 32 characters without the spaces
around it. The original asks for at least 32 UTF-16 code units and trusts one proxy.
See [hosting](../HOSTING.md) for the network boundary and settings. Standstill allows development defaults.
So does the live loopback fixture on port zero. Both read positive decimal prefixes for token lifetimes.
Out-of-range values use the defaults. Standstill accepts the passwordless local replay database.

## Optional services

Empty settings count as absent. The Discord API key and link secret each need 32 characters.
Each Unicode scalar value counts once. Trimming those secrets retains U+FEFF, so a lone byte-order
mark fails the length check instead of selecting a fallback.
The link secret defaults to the internal Discord key. Startup checks both web addresses if set. It uses
POCKETREALM_WEB_BASE_URL, then PUBLIC_WEB_URL, then the local website. The triage webhook needs HTTPS.
Set the three VAPID values together. Only standstill permits push to local addresses.
The [push service](../push/CONTRACT.md) checks the key pair before listening. The app takes private
boss notifications out of each committed batch before passing it to the socket bridge.
An internal scheduler request starts the usual boss jobs after commit and never reaches a socket.
Stopping discards waiting work and gives active sends the remaining shutdown time.
Stripe uses STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET and the optional HTTPS base STRIPE_URL.
Both secrets must be single visible tokens. Hosted checkout requires APP_URL, the same website origin as mail.
With warnings enabled, an API key without a webhook secret gives one startup warning.
Customers who never return need someone to confirm the session.
Payment logs omit provider text. A failed checkout email lookup logs `database`. A failed connection
or unusable Stripe reply can log `answer`. Other causes include `signature`, `timeout` and `refused`.
A dash means no cause was supplied.
Either secret exposes the webhook and administrator purchase history. Processing a webhook delivery needs both secrets.
With neither secret, both routes stay absent. Without a bot key the bot
routes and DELETE link stay absent. The prior website routes remain available in both cases.

Four payment workers handle checkout and retrieval, one call per player at a time.
The pool admits 32 jobs in total, including at most two per player in arrival order.
The checkout email read ends before HTTPS starts. A single create keeps the same random
idempotency key through retries. Retrieval has none. Broken connections, 409 and server
errors get up to two retries. The delays are fixed at half a second and one second.
The original leaves the timeout to Stripe's library. Here all attempts share nine seconds from admission.
By default the grant and status read share eight seconds of queue time starting when the main thread collects Stripe's answer.
Both still have to fit within the original 15 seconds from admission. Each database call reserves
5.5 seconds of them, so the last one must start within about 9.5 seconds. A buyer can therefore get
503 before anything is saved, or after the grant is saved when only the status read comes too late.
Confirming the same session again or the webhook settles both cases without a second grant.
A client disconnect does not cancel a verified grant.

## Operator commands

The [account commands](../parts/entry/CONTRACT.md#email-links) `online link verify NAME` and
`online link reset NAME` print a private link after commit. The reset command also confirms the address.
Both check APP_URL first and change nothing without a valid one.

Only the live executable accepts commands. The health command connects to the configured
listener and checks the HTTP status of GET /health/live. The check command needs the database
settings and, in a shared world, checks Redis too. It checks the original columns, keys and enums first. One read-only snapshot at `REPEATABLE READ`
covers all checks. SQL checks the [numeric and structural bounds](src/sql/check.sql) and equipment bonuses.
The check reports negative recipe and journey prices as `crafting_recipes.turn_cost` and `zones.travel_cost`.
Zero is a valid price.
The command checks content against the rule catalogues and combat slots with `onlinefighters`.
It reports every failing key it finds without dumping row contents. A schema mismatch stops
the row checks. It rolls back, never creates private tables, and never starts game jobs.
Exit codes are 0 for clean, 1 for incompatible data or schema even if Redis also failed, 2 for incomplete inspection or Redis failure alone.
This checks stored inputs. It cannot predict every combination of future actions or draws.
