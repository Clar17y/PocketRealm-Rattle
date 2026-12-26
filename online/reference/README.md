# PocketRealm online reference

This is a black-box test of the API at [49b2bb4e](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31).
It runs the compiled original, records its HTTP and Socket.IO traffic, and compares changes to all
87 PostgreSQL tables. The [route matrix](COVERAGE.md) lists observed outcomes.
[Measurements](measurements/README.md) use a separate load generator. See the
[original-against-original control](verification/README.md) before interpreting a nonzero replay exit.

## Run from the Rattle repository root

Use Python 3.12+, Git, and local Linux containers in Docker. The lab expects local images
`node:24-alpine`, `postgres:16-alpine`, `redis:7-alpine` and `swift:6.2-noble`. The last image
provides Clang to compile the clock shim without installing a compiler. Leave `DOCKER_HOST`
unset. Supply a local Git repository containing the original commit, in any checkout state.
The default is `game`.

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm build
python -B -m online.reference.lab --game /path/to/PocketRealm replay journey
python -B -m online.reference.lab --game /path/to/PocketRealm test
python -B -m online.reference.lab --game /path/to/PocketRealm replay
```

The build takes a filtered archive from the exact Git object. It neither switches branches
nor reads local environment files. The Docker build runs `npm ci --ignore-scripts` against
the original lockfile, checks its registry hosts and integrity fields first, then runs the
original `build:api`, including the pinned Prisma generator. This is the only installation
step. No host npm install is needed.

Local runs use a new network namespace with only loopback. PostgreSQL 16, Redis 7,
the original API and the client share it. No host mounts or published ports are used.
The data directories are tmpfs. The launcher removes its labeled containers and volumes
when the command exits. Docker retains the build image for repeated runs.
The original API has only fixture credentials. Email cannot leave the namespace.
The existing [schema loader](../postgres/schema.py) reads all 107 migrations from Git
and checks the migrated catalog. The original seed supplies game data and Arena bots.

The `journey` suite registers an account, signs in, uses the issued token and socket, visits
the player page, travels to town and back, explores and fights a Field Mouse. Its refusals
include a duplicate, a wrong password, an unseen zone, exploring in town and an invalid mob.
The `test` command runs comparison checks and plays this journey through a deliberately faulty
client. It changes the returned username and independently increments HP in PostgreSQL after a fight.
It fails unless exactly those two differences are found. The checked-in journey produced
the following control results on a fresh cluster.

| Observation | Original | Injected | Reported location |
| --- | --- | --- | --- |
| Player name | FirstTraveller | WrongAnswer | `/profile/responses/0/json/player/username` |
| HP after combat | 72 | 73 | `/fight/rows/6/after/current_hp` in `players` |

The same suite without the faults matched all 15 steps. A second client container also
matched the 16-step roulette and loot error suite followed by the journey against an
explicit server address, PostgreSQL URL and Redis URL. That run started after a rolled-back
roulette insert. Reusing the now populated database was refused.

## Compare another server

Use a **disposable, isolated test deployment** with the same 87 tables, no application data
and a dedicated empty Redis 7 database. Keep other clients and scheduled tasks out of it.
The runner **writes and resets fixtures** between suites, including the roulette spin sequence. It refuses populated targets,
allowing the exact migration-only backpack recipes and item templates. It does not install
a schema into an external database. Use a test role with data and sequence privileges. The target must use the test clock, random stream and
session convention below. The URLs must be reachable from the client container.

```sh
python -B -m online.reference.lab --network parity replay journey \
  --url http://candidate:4000 \
  --database postgresql://postgres@db:5432/pocketrealm_parity \
  --redis redis://cache:6379/0
```

Omit `journey` for the full corpus or list several suite names. Set `--network` before
the command. It defaults to Docker's bridge. Use `host.docker.internal` for a host listener.
The client image contains its dependencies, so an external replay does not need `--game`.
Pass only synthetic test URLs. The runner never requires a production key or an account.
Providing `--redis` authorizes clearing that dedicated empty database between suites.
It is optional for individual cases that need no Redis prerequisites. The `closed` suite
needs Redis for a specific betting boundary, a held resolution lock and a malformed loot session.
The `interruptions` suite also uses Redis to exercise an unreadable combat session.
The `degraded` and `draining` suites expect the target to be in those states. A remote
runner cannot put another process into shutdown or disconnect its database. Run those suites
separately against an appropriately configured test process. Recreate fresh stores before
a new external invocation.

Every difference is a JSON line on stdout, with the suite, path, expected and actual values.
A path starts with the case name. The remaining components use JSON Pointer escaping.
Row differences include the table and primary key. A simultaneous step gives its batch size.
For later steps, `previousBatch` identifies the last multi-request group. The `bankWriters`
and `interleave` fields identify additional database clients on the step itself.
The runner keeps going after differences. Exit 0 means the selected observations matched,
1 means differences and 2 indicates an incomplete suite. Error diagnostics and summaries go to stderr.
Check both the reply and the writes when a request fails. The original sometimes returns a 500
after committing changes. [Findings](FINDINGS.md) describes these cases and scheduling effects.

## Inspect or regenerate

```sh
python -B -m online.reference.report --show journey/fight
python -B -m online.reference.report --route 'POST /api/v1/friends/mail'
python -B -m online.reference.report --check
python -B -m online.reference.lab audit > refusal-candidates.json
python -B -m online.reference.report --gaps refusal-candidates.json
python -B -m online.reference.lab --game /path/to/PocketRealm record journey
python -B -m online.reference.lab --game /path/to/PocketRealm record --fresh
python -B -m online.reference.report --write
```

Each `recordings/<suite>.json.gz` is gzip-compressed JSON. A suite starts with per-recipient
`opening` events. Each step has a name, optional fixture changes (`setup`, `cacheSetup`),
an ordered request list, replies in the same order, live event arrays keyed by recipient,
and all inserted, updated or deleted rows with `before` and `after` values. Null denotes
absence on that side. A group of simultaneous requests has one combined database delta.
There is no unique attribution of a shared final row to one racing caller.
A non-JSON wire response, including a multi-line support export, is retained as text.
The actor in `who` selects the Bearer token. `bind` reuses a session returned by the server.

The case modules are used **only to record**. Replay consumes the saved requests and prerequisite
rows, without invoking the case logic. `world.json.gz` contains the seeded database.
`players.json.gz` contains the four registered fixture accounts, their setup and actor IDs.
The admin is `d`. The aligned account and player IDs in `spar`, the closed season in `guards`
and the bare player in `unseeded` are described in [fixtures.mjs](fixtures.mjs).
`migrated.json.gz` is the unseeded migration fingerprint. A full `record --fresh` reruns
the original seed and regenerates all recordings together. Keep all files from the same generation.
Use plain `record` to reuse existing fixture IDs and re-record all cases. Put `--output DIR`
before `record` to keep another run separate.

### Concurrent state changes

Most overlapping batches issue all requests together. A request with `delayMs` starts
that many real milliseconds later. The `rechecks` suite also holds one database row lock
to create a repeatable precondition change between two reads. When the challenge blocks
on its turn bank the other transaction changes the defender's rating. When expedition
resolution blocks on the expedition row the other transaction advances its round.
The lock is released on commit or error, with a maximum 2.5-second wait for contention.

`versions` reuses 26 existing pre-request states. It replenishes the acting player's
turns where necessary. With `bankWriters`, two concurrent clients each make 425 committed
increments of `turn_banks.regen_progress` modulo 100. The original retries a failed
conditional update three times in total. The recordings include the competing writes
in the same row delta. The `versions-missing` suite removes the same account's turn bank
instead. Only generation reads the source cases. Each resulting recording contains
its full setup and requests. The contention setup is also used for sparring and
manual combat. Empty, missing and moving balances therefore have separate evidence.

## Clock and randomness contract

* Set the game clock to **2026-06-17 12:00:00 UTC**, Unix milliseconds **1781697600000**.
  Use UTC for JS, SQL and stored timestamps. [clock.c](clock.c) intercepts realtime clock
  reads in Node (including Prisma), PostgreSQL backends and Redis. The postmaster and
  monotonic interval clocks keep running. The launcher checks PostgreSQL `now()`, Redis
  `TIME` and Node `Date.now()`. Real sleeps, network timeouts and the benchmark use elapsed time.
* Each HTTP request starts its own xorshift32 stream. Parse the last eight hex characters of
  `x-request-id` as an unsigned 32-bit integer. Replace zero with one. For each draw, XOR
  the state with itself shifted left 13, then with itself shifted right 17 (logical),
  then with itself shifted left 5, truncating to 32 bits after **each** operation.
  Return the unsigned state divided by 4294967296. The seed outside HTTP is hex
  `49b2bb4e`. For a state of 1, the first five unsigned results are 270369, 67634689,
  2647435461, 307599695 and 2398689233. [determinism.cjs](determinism.cjs) uses async-local request state.
  The original's activity worker mode is `off` so inline travel and exploration inherit
  that stream. It uses the original inline services.
* The synthetic HS256 key is `reference-fixture-only-do-not-use-outside-lab`.
  [session.mjs](session.mjs) specifies the actor claims, token lifetime, request headers and
  connection handshake. Seed template UUIDs come from a sequence during seeding only.
  Database-generated UUIDs, CUIDs, session tokens, email validators and password salts
  remain opaque at runtime. [compare.mjs](compare.mjs) binds new identities one-to-one
  and reuses the bindings in later URLs, bodies, rows and messages. It verifies JWT claims
  and signatures, the linked refresh-token hash, and the submitted password against bcrypt.
  Email and reset link hashes are checked for format and identity because no inbox is attached.
* HTTP and live observations use the original `createApp`, Socket.IO authentication and
  handlers, Redis adapter, season cache and realtime bridge. The functional entry point omits
  unrelated recurring jobs. `degraded` directs only the API to an unavailable loopback database,
  leaving the observer connected. `draining` calls the original shutdown marker.
  Measurements start the original compiled `index.js` with its normal startup work.

## Observation limits

The database reader uses a single PostgreSQL snapshot for all public game tables and
compares complete rows by primary key, including composite keys. It reuses unchanged
table snapshots only while the complete tuple-location and transaction-ID lists agree.
It takes two quiet samples after a response and waits longer for sign-in, disconnection,
presence and asynchronous mail. Later independent timers are outside the observation window.
The comparison preserves array order and per-recipient event order, including unordered SQL ties.
It compares final committed changes, not transient writes that cancel out within a step.
It does not assert an ordering between different clients' sockets.

Once a merged feature no longer needs this lab, remove the locally built
`pocketrealm-reference:49b2bb4e` image if it is unused. Keep the shared base images
and unrelated build data. No Rattle compiler workspace or Linux source clone is needed.

The [contract](CONTRACT.md) lists the checks. An observed route or error code is evidence
for the corresponding input and state. It does not prove every failing input, internal failure
branch, lock ordering or network interleaving is covered.
