# PocketRealm online reference

The lab runs the compiled [PocketRealm API at 49b2bb4e](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31).
It records HTTP replies, Socket.IO messages and changes across 87 PostgreSQL tables.
Replay sends the saved requests to a test server and reports differences.

In one full replay, the original matched the recordings exactly on 2,648
of 2,684 steps across 55 suites. The [replay report](verification/README.md)
explains the 36 differing steps and why the count varies. It also covers the 65 steps
recorded since, 40 of them in a 56th suite, `outside`, and 4 in a 57th, `ranks`, the 2,966 steps in 14 suites
of [random walks](#random-walks) and of what they found, and a replay of the first 57 suites in the
image for speed tests. See the [route matrix](COVERAGE.md) for outcomes and the
[contract](CONTRACT.md) for scenario checks. The [speed tests](measurements/README.md)
use a separate workload and can compare two servers.
A rule that this version of the original lacks was recorded with [a later one](later/README.md).

## Run from the Rattle repository root

Use Python 3.12+, Git, and local Linux containers in Docker. The lab expects local images
`node:24-alpine`, `postgres:16-alpine`, `redis:7-alpine` and `swift:6.2-noble` with the digest below. The last
image provides Clang to compile the clock shim without installing a compiler. Leave `DOCKER_HOST` unset.
Supply a local Git repository containing the original commit, in any checkout state. The default is
`game`. Pull any missing images before building.

```sh
docker pull node:24-alpine
docker pull postgres:16-alpine
docker pull redis:7-alpine
docker pull swift:6.2-noble@sha256:27e5cc21c07d96c69772d5ac5051c96fbb5c0ea4732ffcc598f173d8a29e4670
python -B -m online.reference.lab --game /path/to/PocketRealm build
python -B -m online.reference.lab --game /path/to/PocketRealm replay journey
python -B -m online.reference.lab --game /path/to/PocketRealm test
python -B -m online.reference.lab --game /path/to/PocketRealm replay
```

On the lab host Docker Desktop went idle after five minutes without a running container. Then
`replay --server` and private `bench` runs could report `No such image` on a digest lookup.
Start any container first, for example with `docker run --rm --network none postgres:16-alpine true`.

The build reads the exact Git object. It leaves the checkout alone and ignores local
environment files. It checks registry hosts and integrity fields in the original lockfile,
runs `npm ci --ignore-scripts` and then `build:api` with the pinned Prisma generator.
All installation happens inside the build.

It makes two images. `pocketrealm-reference:49b2bb4e` serves recordings and replays.
`pocketrealm-hosted:49b2bb4e` has the same files on a system with glibc for the
[speed tests](measurements/README.md#the-system-under-the-servers). The build fetches its two base images by
their digests if they are missing, and Prisma's query engine for Debian from `binaries.prisma.sh`, whose
SHA-256 it checks. With `--original-image pocketrealm-hosted:49b2bb4e` a replay runs the original in this image.

Local runs use a new network namespace with only loopback. PostgreSQL 16, Redis 7,
the original API and the client share it. No host mounts or published ports are used.
Both stores use tmpfs. `bench --storage disk` moves only PostgreSQL to disk. The launcher removes its
containers and volumes when the command exits or is stopped with Ctrl-C. After a forced kill, use
`docker rm -fv ID` only for containers you have verified belong to your run. All runs share the label
key `pocketrealm.reference.run`. Docker keeps the images for later runs.
The original API has only fixture credentials. Email cannot leave the namespace.
The [schema loader](../postgres/README.md) reads the original migrations and checks the resulting tables.
The original seed supplies game data and Arena bots.

### Test the lab

Run the offline checks from the repository root with Node 24 and Python 3.12+.

```sh
node --test online/reference/test_offline.mjs
python -B -m unittest online.reference.test_lab online.test_sandbox online.postgres.test_schema
```

The `journey` suite registers a player, signs in and uses the issued token and socket.
The player visits town, returns, explores and fights a Field Mouse. Refusals cover
duplicate registration, a wrong password, an unseen zone, exploration in town and
an invalid mob.

Before the journey, the `test` command submits a duplicate account email
through replay setup. It checks that the diagnostic includes `accounts`,
`P2010`, `23505` and the uncompared step count.

The command then injects two faults during the journey. It changes the name in
the HTTP reply and adds one HP directly in PostgreSQL after combat. The test passes
only if replay reports exactly those two differences.

| Fault | Reported location |
| --- | --- |
| Changed player name | `/profile/responses/0/json/player/username` |
| HP increased from 68 to 69 | `/fight/rows/7/after/current_hp` in `players` |

The command also checks late writes and events, fixture identities, headers, socket
reconnections and refusals, token signatures and password hashes. It verifies that
reset restores the roulette sequence after a transaction advances it and rolls back.
Private resets also clear the server's own tables. External runs check only `rattle` for such tables and
refuse to start if any hold rows. The test fills Redis and flushes it.
Redis must use less than half a CPU second in the next second. At the end three people click for two seconds in a
thread of their own, as in `bench --people`.

### Payments, push messages and Discord

Without keys the original refuses checkout, confirmation and link claims. Link status, purchase history
and push subscriptions still work. It can still try to send pushes. The option `--services` gives it
keys and leads the names of the payment service, a push service and Discord to [stand-ins](services.mjs)
in the client's container. A certificate made for this run lets the original use its own libraries unchanged.
Nothing leaves the lab. The recordings are 12 suites of payments (342 steps), 35 of push messages (497) and 25 of
Discord (525), 1,364 steps in all. On 28 December 2026 the original at `49b2bb4e` matched 1,358 of them with
the lab at `a10226fc`. Six more [searches](cases/discord-search.mjs) came later and matched too.

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm --services replay
python -B -m online.reference.lab --game /path/to/PocketRealm --services record pay-checkout
python -B -m online.reference.lab --game /path/to/PocketRealm --services test
```

The option runs only suites whose names start with `pay-`, `push-` or `discord-`. All others run without it.
The stand-in records calls under `outside:stripe`, `outside:push` or `outside:discord` and errors
reading them under `outside:error`. Replay compares calls to Stripe and Discord in arrival order within
each service, except in steps with several requests. It sorts pushes in every step. It does not compare timing or order across services.

For Stripe the lab keeps the content type and the decoded form fields in order, including repeated names.
Different encodings of the same pairs compare equal. Each step numbers distinct nonempty idempotency
keys from 1. An empty key gives `null`. A missing key stays absent. A retry with the same key keeps its
number. The lab does not compare the key text or detect reuse across steps. It checks selected headers only.

The push stand-in checks the VAPID signature and decrypts the message. It checks the final record marker
but discards the padding without recording its length. The lab compares the parsed payload.

A case prepares the next answer of a service
with `answer('stripe', 'GET /v1/checkout/sessions/x', { status: 200, body })`. Without a status the connection breaks.
The answer belongs to the recorded step (`replies`), so a replay gives the same one.
A native server gets the service keys and the certificate path in `SSL_CERT_FILE`. To match the
original's return URLs, pass `--server-env APP_URL=http://127.0.0.1:3002`.

### Export of support tickets

`tickets` compares a command and not requests, so it runs alone and stands outside the list of suites.

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm record tickets
python -B -m online.reference.lab --game /path/to/PocketRealm --server /path/to/online replay tickets
```

The original's script loops over the whole answer of its service and not over the tickets in it, so it ends with an
error after every successful query. [The recording](recordings/tickets.cli.gz) keeps this and also the lines that the
same service gives for each ticket. A native export must give these lines. One that stops after its first 128
rows differs in the step `large`. For wrong options and failed connections the exit code and the output
of the script count. Dates are ISO dates only.

## Compare another server

### Run a native program in the private lab

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm replay journey --server ./server
python -B -m online.reference.lab --game /path/to/PocketRealm --output compare bench 10 --server ./server
```

Supply a dynamically linked Linux x86-64 executable and a local runtime image (`--server-image`). The default is
the `swift:6.2-noble` on which `pocketrealm-hosted` is built. The launcher copies the program and clock shim into a separate
container. It runs as UID and GID 65534 on the private loopback network. It receives
`DATABASE_URL`, `REDIS_URL`, `PORT=4000`, `TZ=UTC`, the test `JWT_SECRET` and the
clock preload. Repeat `--server-env NAME=VALUE` or `--server-arg=VALUE` as needed.
For the fixed clock to work, the program must read wall time through
`gettimeofday` or `clock_gettime(CLOCK_REALTIME)` in the dynamic runtime.
Static binaries bypass the preload. It leaves `time()` and `CLOCK_REALTIME_COARSE` alone.
The lab retries `GET /health/live` on port 4000 for up to 30 seconds. One probe must get a 2xx status
within 750 ms.
One process serves the selected suites. Before each, the lab resets Redis and the database,
including tables that the program keeps in schemas of its own. Keep any in-process state in
mind. The program must implement the random stream below.

`bench` measures the original and the program in turns, each trial with a fresh process and a
fresh copy of the same data in memory or on disk. It also records the CPU time and memory that
each of them needs. Redis counts for a server that connects to it. With `bench --people 100,500`
the lab tests 100 and then 500 players who pause between clicks. Run `timings.py` on the results to find
the highest tested load that meets both the response rate and latency limits.
If one server breaks down, its result says why, and the other one goes on.
[The measurement guide](measurements/README.md) explains the options.

Run `degraded` and `draining` separately from the ordinary suites. A single healthy
process cannot match all three conditions. Use `--server-env` with the program's own
settings to simulate a database outage or shutdown while keeping the live probe available.

### Use an external deployment

Use a **disposable, isolated test deployment**. Install the same schema in
`pocketrealm_parity` and dedicate an empty Redis 7 database to the run.
Leave all tables empty or keep exactly the backpack recipes and item templates
from the migrations. Keep other clients and scheduled tasks out.

The runner **writes and resets fixtures** between suites, including the roulette
spin sequence. Give its test role data and sequence privileges. A server that keeps
state of its own in the database, like the original does in Redis, puts it into the
schema `rattle`. The runner refuses to start while a table there holds rows, and
empties these tables with every reset. It also resets the game tables in `public` and leaves other
schemas alone.

Use the [clock, random stream and session settings](#clock-and-randomness-contract) below.
The client container must be able to reach all three URLs.

```sh
python -B -m online.reference.lab --network parity replay journey \
  --url http://candidate:4000 \
  --database postgresql://postgres@db:5432/pocketrealm_parity \
  --redis redis://cache:6379/0
```

List several suites or omit `journey` for all 73 ordinary suites. External replay excludes service
suites and cannot change server settings for `degraded` or `draining`. Set `--network` before
the command. Docker's default bridge can reach the internet. Use `host.docker.internal` for a host listener.
The client image contains its dependencies, so an external replay does not need `--game`.
Before loading fixtures, the runner creates a random account and player and signs in
through the target. It checks the returned player, restores the initial rows and spin
sequence and clears the supplied Redis database, even on a failed login. The probe
uses `198.51.100.254` for the server's in-memory IP limit. Keep that address separate
from test traffic and honor `X-Forwarded-For`.

The public fixture password is `Sample-Only-4567`, including for the admin.
An external run leaves the last fixture and its changes, including accounts, sessions,
game rows, the server's own rows, sequence values and Redis keys. A failed suite can
leave partial changes. Discard both stores and restart the process after use. The `closed`
suite needs Redis for a specific betting boundary, a held resolution lock and a malformed
loot session.
The `interruptions` suite also uses Redis to exercise an unreadable combat session.
The `degraded` and `draining` suites expect the target to be in those states.
The runner cannot put a candidate into shutdown or disconnect its database.
An external target that cannot sign in cannot pass the database check.

### Read replay results

Every difference is a JSON line on stdout, with the suite, path, expected and actual values.
Paths start with the case name, except for opening events under `/connect` and late changes before the
first step under `/opening/late`. Path components use JSON Pointer escaping.
Differences for recorded rows and late writes include `table` and `primaryKey`.
Extra rows appear in `actual` without those top-level fields. A simultaneous step gives its batch size.
On later single requests, `previousBatch` names the last multi-request group. The `bankWriters`
and `interleave` fields identify additional database clients on the step itself.
Replay continues after a differing answer, failed connection or mismatched row.
If the native server fails to start, replay stops before the first suite.
An error setting up a suite, starting the original, loading a recording or observing a step stops only that suite.
The diagnostic names the suite, step (or opening), phase and number of steps
still uncompared. This includes the current step until comparison finishes.
If the recording cannot be read, the count is `unknown`. A failure to count
steps preserves the original setup or startup error. A rejected row setup
lists the tables in the submitted changes and the available database codes and
detail. For example, Prisma can report `P2010` and PostgreSQL `23505` with
only the duplicate key columns and values. Other suites still run. A fixture or
observer failure takes precedence over differences and returns exit 2.
Diagnostics and summaries go to stderr.

| Exit | Meaning |
| --- | --- |
| 0 | All selected observations matched within the [observation limits](#observation-limits). |
| 1 | Replay completed with differences. |
| 2 | An error occurred or a suite did not finish. |

Check both the reply and the writes when a request fails. The original sometimes returns a 500
after committing changes. [Findings](FINDINGS.md) describes these cases and scheduling effects.

## Inspect or regenerate

```sh
python -B -m online.reference.report --show journey/fight
python -B -m online.reference.report --route 'POST /api/v1/friends/mail'
python -B -m online.reference.report --check
python -B -m online.reference.lab --game /path/to/PocketRealm record journey
python -B -m online.reference.lab --game /path/to/PocketRealm record --fresh
python -B -m online.reference.report --write
```

For the source checklist and its gaps, follow the [refusal audit](REFUSALS.md#source-checklist).

Each `recordings/<suite>.json.gz` is gzip-compressed JSON. A suite starts with per-recipient
`opening` events. No row changes while the first sockets connect: a recording stops
if one does, and a replay reports it as `/opening/late`. Each step has a name,
optional fixture changes (`setup`, `cacheSetup`), an ordered request list,
replies in the same order, live event arrays keyed by recipient,
and all inserted, updated or deleted rows with `before` and `after` values. Null denotes
absence on that side. A group of simultaneous requests has one combined database delta.
There is no unique attribution of a shared final row to one racing caller.
A non-JSON wire response, including a multi-line support export, is retained as text.
HTTP replies include CORS, Vary, content type and disposition, cache control,
retry and rate limits, cookies, redirects and request IDs when present.
The [header list](session.mjs) also retains the security headers set by Helmet,
including their values, and detects an exposed `X-Powered-By`.
When the launcher exports recordings, it writes the run's image IDs and PostgreSQL, Redis and Node versions
to `recordings/environment.json` by default. Earlier suites in the same directory can come from other runs.
The actor in `who` selects the Bearer token. `bind` reuses a session returned by the server.

The case modules run **only during recording**. Replay uses the saved requests and
prerequisite rows. `world.json.gz` contains the seeded database.
`players.json.gz` contains the four registered fixture accounts, their setup and actor IDs.
Each character and all 15 skills start at level 20 with 40,000 XP.
The admin is `d`. The aligned account and player IDs in `spar`, the closed season in `guards`
and the bare player in `unseeded` are described in [fixtures.mjs](fixtures.mjs).
`migrated.json.gz` is the unseeded migration fingerprint. A full `record --fresh` reruns the seed and
replaces the fixtures and ordinary recordings. Follow it with `--services record` to replace the service
recordings too. Keep all files from the same generation.
Plain `record` reuses fixture IDs and records only ordinary suites. Put `--output DIR`
before `record` to keep another run separate.

To split a refresh across several labs, run `record world players` once. This regenerates
the two starting snapshots together and runs no cases. Give every lab the same pair.
Record all ordinary suites first, then make their recordings available before recording
`versions` and `versions-missing`, which read earlier steps. With `--output`, copy back
only the files requested from each lab. Other files in the output may be older copies.
Run the coverage check and replay after assembling the complete set.

If a suite fails, the launcher returns exit 2 and names the failed suites.
If the run fails before its first suite, it copies nothing.
A partial `record --fresh` **copies nothing** to the default directory.
With `--output DIR` or without `--fresh`, the launcher copies completed suites
and the route and environment files if any suite finished. A fresh run with
explicit output also copies the new starting snapshots. Use an empty output
directory because files for failed suites stay untouched. Retry failed suites
with the same starting pair before publishing. Both bank suites reject a
source that failed earlier in the same run.

### Concurrent state changes

Most overlapping batches issue all requests together. A request with `delayMs` starts
that many real milliseconds later. The `rechecks` suite also holds one database row lock
to create a repeatable precondition change between two reads. When the challenge blocks
on its turn bank the other transaction changes the defender's rating. When expedition
resolution blocks on the expedition row the other transaction advances its round.
The observer checks a 2.5-second deadline before each poll for contention. A poll can finish later.
The transaction releases the lock on commit or rollback.

`versions` reuses 26 existing pre-request states. It replenishes the acting player's
turns where necessary. With `bankWriters`, four database sessions keep committing
increments of `turn_banks.regen_progress` modulo 100 until the request is answered.
The observer has a ten-connection pool so the four writers, lock holder and
activity query can run together. The request starts once all four writers run.
Each stops after a multiple of 100 increments. These cancel out unless the server also writes the field.
The original refuses after three failed conditional updates.
An update can still succeed if the value cycles back between the read and the write.
If that happens, the recorder restores the starting rows and tries again.
The Arena challenge can also get past the debit and return 500 `INTERNAL_ERROR`
when the original tries to update `pvpWins`. That reply is saved and retried too.
The recorder allows up to 12 attempts per operation. Each attempt
keeps its own request ID, response and changes. Replay plays the saved attempts
once each, regardless of which ones succeed. See the [recording results](REFUSALS.md#competing-writes).
The `versions-missing` suite removes the acting character's turn bank instead. Only
generation reads the source cases. Each resulting recording contains its full setup and
requests. Replay rebuilds each independent probe's starting rows from these deltas.
It reports any unexpected writes before resetting them, so a successful guild creation
cannot block the next probe with a duplicate name.

Other targeted races retry the **whole suite**, up to 12 attempts total.
These include a missed bank conflict in `rooms` or `spar`, a missed interleaving
or abandonment in `rechecks`, an early treasury check in the delayed `guild` batch,
and missing paired outcomes in `baglimits`, `craftlimits` or `recovery`.
For those pairs the recorder requires one 200 and one specified 409, except
for `recovery/resolve-twice`, which requires one 200 and one 500. That suite
then stops without a retry unless the bank fell by exactly 50 turns.
Each attempt restores the starting rows, flushes Redis and restarts the original.
Only the successful attempt is saved. Retry notices go to stderr. Ordinary
assertions and setup failures stop the suite immediately. Replay never retries a suite.

### Random walks

After setup, [walk.mjs](walk.mjs) uses a seed to choose moves by weight.
Each module in [walks](walks) defines moves for one area. Setup can include fixed requests.
The original's replies can affect what a player does next. Most walks have about 300 steps.

| Suite | Who does what |
| --- | --- |
| `walk-roads-8` | One player travels, explores, abandons two sites, rests and claims quest rewards and badges. |
| `walk-fights-1` | Four players duel in the Arena and spar with friends. |
| `walk-fights-5` | Four players hunt with weapons, skills, plans and potions. |
| `walk-trade-2` | Four players craft, forge, mine, wear and store their gear and buy from the shops. |
| `walk-crowd-5`, `walk-crowd-9` | Seven players make friends, send mail, file tickets, chat, bet and read rankings. |
| `walk-guild-26` | Two guilds take in members, build, fight bosses and send expeditions. It has 150 steps, because the log of a raid is long. |
| `walk-odd-6` | Players and an administrator call 169 routes in changing states, mostly with wrong fields, bodies, paths or sessions. It has 400 steps. |
| `walk-office-1` | An administrator grants, spawns and cancels, and the players look at the result. |

In each crowd walk, three players register and join four existing players.
Setup for `walk-crowd-9` also adds nine crowns.

The number identifies a walk within its area. The case file gives the seed. For example, `walk-roads-8` uses `7993`.
A new recording can take a different path with the same seed. The database draws new IDs each time,
and those IDs can affect which item a player picks from a list. We recorded 218
walks, 38 of them only for the guilds, and publish these. They were chosen because the original repeats them and the
Rattle server answered them without a difference, so they cannot show how often a walk differs. The
[report of that server](../server/REPORT.md#random-steps) says how many did and why, and which of these do since a later repair. Some moves avoid input on which
the servers are known to differ or where chance decides the original's answer. Comments in the modules name these places.

`walk-odd-limits` has no dice. Its 285 steps are a list that asks which checks come before a request limit, what counts
for it and which answer wins when it is used up.

The `found-*` suites reproduce problems that walks uncovered. A reading of the original's history led to `found-old`
and a review to `found-twins`. Each guards repairs of the Rattle server.

| Suite | What it keeps |
| --- | --- |
| `found-roads` | An elite monster on a journey and in an exploration. It is announced as elite, but the log of the blows leaves the word out. |
| `found-fights` | The same for a hunted family and a fight plan. Then a spar of two players whose IDs are also those of other people's accounts. Only the original fights it, because the Rattle server [goes by the accounts of both](../../realm/online/REPAIRS.md#friends-can-spar). |
| `found-odd` | What is checked before an address that cannot be decoded, and before a place in a fight plan above 2,147,483,647. |
| `found-trade` | The order of nodes that were found at the same moment. |
| `found-old` | A world that was seeded in April 2026. Fights, a room and expeditions with stamina potions of 30, 60 and 100, families led by a `boss`, and talents from before the prices of March. It also has players with equal crowns whose names differ only in case or an underscore. |
| `found-twins` | A stamina potion and a copy of it under another ID, as every season has one. In a fight, on walks, in a room and in an expedition the heroes drink one after the other, and each leaves the bag. |

## Clock and randomness contract

* Set the game clock to **2026-06-17 12:00:00 UTC**, Unix milliseconds **1781697600000**.
  Use UTC for JS, SQL and stored timestamps. [clock.c](clock.c) intercepts realtime clock
  reads in Node (including Prisma), PostgreSQL backends and Redis. The postmaster and
  monotonic interval clocks keep running. The launcher checks PostgreSQL `now()` and Redis `TIME`. The
  original checks Node `Date.now()` at startup. Real sleeps, network timeouts and the benchmark use
  elapsed time.
  On glibc Prisma loads its engine with the flag `RTLD_DEEPBIND`, which would give it the real clock.
  [determinism.cjs](determinism.cjs) takes this flag away.
* Each HTTP request with a nonempty `x-request-id` starts its own stream of random numbers.
  Parse the last eight hex characters of the ID as an unsigned 32-bit state. For each draw, multiply the state
  by 1664525, add 1013904223 and keep the low 32 bits. Return the new state divided by
  4294967296. The [Rattle rules](../../realm/wilds/src/lib.rt) use the same generator, so a
  request can be compared draw for draw. Outside a request stream the main thread uses seed `0x49b2bb4e`.
  Each worker thread has its own seed. For a state of 0, the first five states are 1013904223, 1196435762,
  3519870697, 2868466484 and 1649599747. [determinism.cjs](determinism.cjs) uses async-local request state.
  Recording and replay set `ACTIVITY_WORKER_MODE=off` on the original so travel and exploration use the
  request stream. Benchmarks of the original use activity workers by default.
* The synthetic HS256 key is `reference-fixture-only-do-not-use-outside-lab`.
  [session.mjs](session.mjs) specifies the actor claims, token lifetime, request headers and
  connection handshake. Seed template UUIDs come from a sequence during seeding only.
  Database-generated UUIDs, CUIDs, session tokens, email validators and password salts
  remain opaque at runtime. [compare.mjs](compare.mjs) binds new identities one-to-one
  and reuses the bindings in later URLs, bodies, rows and messages. It verifies JWT claims
  and signatures, the linked refresh-token hash, and the submitted password against bcrypt.
  Email and reset link hashes are checked for format and identity because no inbox is attached.
* HTTP and live observations use the original `createApp`, Socket.IO authentication and
  handlers, Redis adapter, season cache and realtime bridge. The functional entry point skips recurring jobs,
  including premium expiry and the Discord sweep for players with full turns. Neither job is recorded.
  `degraded` directs only the API to an unavailable loopback database,
  leaving the observer connected. `draining` calls the original shutdown marker.
  Measurements start the original compiled `index.js` with its normal startup work.

## Observation limits

The database reader uses a single PostgreSQL snapshot for all public game tables and
compares complete rows by primary key, including composite keys. It reuses unchanged
table snapshots only while the complete tuple-location and transaction-ID lists agree.
It takes two quiet samples after a response and waits longer for sign-in, disconnection,
presence and asynchronous mail. With fixture users, recording and replay wait 1.25 seconds after the
last opening connection. Replay waits up to two seconds more while opening messages differ. Replay
compares their content and order as usual, but does not report the delay. Replay checks
again before each setup and after the last step, allowing another 100 ms. Extra rows and
messages appear under the preceding step's `late` path. Recording stops on drift before
it can become fixture data.
The original starts after fixture setup. A native server starts before setup, so the reset can erase its
startup writes. An external run can reject an occupied database before setup. Replay takes its baseline
from the public game tables just before the first sockets connect.
Timers beyond the final check, outgoing mail, Redis contents, key lifetimes and the
tables that a server keeps in schemas of its own are outside the comparison. The sign-in probe checks the database. It cannot establish
whether the candidate uses the supplied Redis instance.
Replay compares parsed JSON values, so number spellings such as `1` and `1.0` agree.
Only selected headers are compared. For `ETag` the comparison distinguishes weak,
strong and absent tags and ignores the opaque value.
Replay preserves array order, including SQL ties, and event order within each socket. Only the new and
changed items of a reply can come in any order, because the original asks for them without one.
It ignores order across sockets. Writes that cancel out within a step leave no row delta.

An observed result applies to the recorded input and state. The [refusal audit](REFUSALS.md)
explains which other failures may be possible.

## Clean up

Remove the locally built `pocketrealm-hosted:49b2bb4e` and `pocketrealm-reference:49b2bb4e`
images when they are no longer in use. Keep the shared base images and unrelated build data.
