# Performance of the game server

`bench` sends the same mixed traffic to the original at `49b2bb4e`, to another server, or to
both in turns. Without a pause between the requests it shows
[how much work a server gets done](#compare-both-servers). With `--people` everybody pauses like
somebody who reads the page, and it shows
[how many people a server can bear](#how-many-people-a-server-can-bear).

The numbers below are [earlier results](#earlier-results-of-the-original) of the original alone.
They stay here as history and were made in other surroundings than a comparison today, so don't
set them against new numbers.

## Compare both servers

Run this from the repository root with the [reference image](../README.md) built, while the
machine does nothing else. Numbers at the end select the player counts, for instance `bench 1 10`.
Add `--live` for a [live socket per player](#http-with-a-live-socket-per-player).

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --storage disk --output compare-disk bench
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --storage memory --output compare-memory bench
python -B -m online.reference.timings compare-disk
```

For each player count the lab loads the data once and runs `VACUUM ANALYZE`. Then the servers
take turns: original, candidate, original, candidate, original, candidate. Before each of
these six trials

* PostgreSQL makes a fresh copy of the loaded database and writes a checkpoint. Nothing of the
  trial before is left, neither a row nor an index that a server added.
* Redis is emptied.
* a new container starts a fresh process of the server. It ends with the trial.
* ten players who aren't measured go through the [whole sequence](#workload). A fresh Node
  process compiles its code during the first requests of each kind, and a server that has run
  for a while doesn't wait for that. One of the ten goes first, because the original starts its
  worker threads with the first travel and refuses others who wait for them too long. Whoever is
  refused all the same on a small machine asks again.

With `--storage memory`, the default, PostgreSQL keeps its data in tmpfs. With `--storage disk`
they lie in an unnamed volume on Docker's disk. `fsync`, `synchronous_commit` and
`full_page_writes` are on in both cases, so on disk a commit waits until its log has reached
the disk. The launcher reads the file system and the settings back from the running database.
It stops if the data are in the wrong place.

`original` and `candidate` in the output directory hold the [results](#files). Each `N.json`
also names the server with its program's SHA-256 or commit, its image and its settings, the
storage with PostgreSQL's settings, and the turn of each trial. The [checker](../timings.py)
refuses two results without turns or with different surroundings.

Each server keeps its own defaults, for instance for its threads. The original also gets the
`connection_limit=20` and `pool_timeout=15` that its deployment guide sets for the database.
Its main thread and each of its four workers have a pool of their own, so PostgreSQL allows 200
connections here. Change the settings of a server with `--original-env NAME=VALUE` and `--server-env NAME=VALUE`. The original
answers travel and exploration on up to four worker threads. It refuses them with 503 when more
than 64 wait or one waits for two seconds. `--original-env ACTIVITY_WORKER_MODE=off` does that
work on the main thread, as in the earlier results. Leave `RANKING_SECONDS` of the Rattle server
unset. The 0 for replays calculates every ranking again.

### The system under the servers

Both servers run in containers from the same base image, Ubuntu with glibc. The original was
hosted on Render, in its native environment for Node. That is
[Debian 12](https://render.com/docs/native-runtimes), also with glibc.

The recordings of the original come from another image, Alpine with the C library musl. The
answers are the same there, but not the speed. All threads of a program share one lock for its
memory on musl. Prisma's query engine starts a thread for each logical processor, and with many
requests at once these threads spend their time at that lock. We ran the original with 500
[people](#how-many-people-a-server-can-bear) for a minute on each of the two, with everything else
the same. On Alpine it needed 7.8 processors, refused 693 of 8,272 requests, and its p95 was
2,130 ms. With glibc it needed 1.4 processors and answered every request, with a p95 of 56 ms.
`--original-image pocketrealm-reference:49b2bb4e` runs the original on Alpine again.

`--cpus N` and `--memory MIB` give both servers as little as a small hosted machine has.
PostgreSQL, Redis and the client keep the whole machine, because a hosted database runs on
another one. The two smallest paid plans of Render have
[0.5 CPU with 512 MB and 1 CPU with 2 GB](https://render.com/pricing). These limits stand as
`machine` in the results. A processor of this machine is not a processor of theirs.

### Redis, CPU time and memory

The original runs with Redis. It keeps its rankings, rate limits, fights in progress and pending
loot there, and its live messages pass through it. The Rattle server runs without Redis. It keeps
these data in its own memory and in its own tables in PostgreSQL. This is the one difference in
the surroundings, so what Redis needs counts for the original. The lab doesn't take that from the
name of a server. It counts the connections that Redis receives during a trial.

`use` in each trial names the CPU time that the server, Redis, PostgreSQL and the client spent
while the timer ran, and their memory right after it. Memory means heaps and stacks. It leaves
out cached files and the buffers that PostgreSQL's processes share. `redis` is `null` for a
server that didn't connect to it. The comparison table shows:

| Column | Meaning |
| --- | --- |
| CPU ms/request | CPU time of the server, and of Redis if the server uses it |
| PostgreSQL ms/request | CPU time of PostgreSQL. A server without Redis may leave more work to it, so compare the sum of both columns too. |
| Memory MiB | Memory of the server, and of Redis if the server uses it, in the trial with the most |
| Client CPU | CPU time of the client as a share of the measured time. The client sends all requests from one thread. Close to 100% it is the limit itself, and a faster server can't show it. |

### What still differs

* The clock stands still for all programs. The original still runs its periodic jobs. The Rattle
  server's program for the lab, `standstill`, has none.
* Both servers draw their random numbers per request from [the same generator](../determinism.cjs).
  The original's worker threads don't know the request. They draw other numbers, so a journey
  or an exploration can end differently.

## How many people a server can bear

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --storage disk --output people-disk bench --people 100,250,500,1000,2000
python -B -m online.reference.timings people-disk
```

Each number is a step, and in each step both servers get the same people. A step runs once per
server. Data, warm-up players, fresh copies and fresh processes are the same as
[above](#compare-both-servers), and so are the options for storage and settings. These five steps
take about 20 minutes. If a server breaks down in a step, the results of the steps before it
are still copied to the output directory.

| Option of `bench` | Default | Meaning |
| --- | --- | --- |
| `--people LIST` | none | Rising numbers from 1 to 10,000 |
| `--pause SECONDS` | 5 | Average time between two clicks of one person |
| `--seconds SECONDS` | 60 | Measured time. It begins after a warm-up of two pauses |
| `--timeout-ms MS` | 10000 | A request without an answer fails after this time |

### What the people do

Everybody has a valid session and a live connection before the clicks begin. Nobody types a
password in the run. The first clicks are spread over the first pause. After that each pause is
drawn evenly between 0.4 and 1.6 times the average, so between 2 and 8 seconds. The draws come
from a fixed seed and are the same for every server and every run.

**The 5 seconds are an assumption. Nobody has measured them with real players.** Somebody who
reads the report of a fight pauses longer, and somebody who only travels and explores pauses
shorter. Most of the load comes from the clicks, so with half the pause a server bears little
more than half of the people. Try another `--pause` before you rely on a number.

The clicks are the 12 requests of the [workload](#workload), again and again. Everybody begins at
another one, so at each moment all kinds of requests are on their way. Whoever gets no answer, a
429 or a 5xx clicks the same again at the next moment, as a person would do.

An open page of the original also asks by itself. The people do the same at the same intervals.
Their pages were opened at different times in the last five minutes.

| Every | Requests | Source in `apps/web/src/app/game` |
| --- | --- | --- |
| 60 s | `GET /turns`, `/hp`, `/resources` | `useGameController.ts:503`, `hooks/useGamePolling.ts` |
| 60 s | `GET /achievements/unclaimed-count` | `hooks/useAchievements.ts:44` |
| 300 s | `GET /pvp/notifications/count` | `useGameController.ts:504` |
| 300 s | `GET /friends/requests/incoming`, `/friends/mail/unread-count` | `useGameController.ts:505` |

The page asks for HP and resources only while they aren't full, and it stops asking after two
minutes without a click. Here everybody has fought and nobody rests, so everybody asks. Three
things are left out, because they need a certain screen: the combat screen asks for encounters
every 15 seconds, a guild expedition every 30 seconds, and the roulette table every 3 to 5 seconds.

### What the table shows

| Column | Meaning |
| --- | --- |
| Wanted/s | Requests that the people and their pages wanted to send, per second of the measured time |
| Answered/s | Answers with 200 that arrived in the measured time, per second |
| Answered | Share of the wanted requests that got 200, also when the answer came after the measured time |
| p50, p95, p99 ms | Time from sending a request to the end of its answer. Failed requests count too. |
| Late | Clicks at a moment when the answer to the click before was still open. They leave right after it, or never if the measured time is over. |
| Dropped | Live connections that closed before the end. They aren't opened again. |
| Client delay ms | p99 of the time by which the client itself sent too late |
| CPU | CPU time as a share of the measured time. 100% is one processor. A server that runs without Redis has `none` there. |
| MiB | Memory at the end of the measured time. What it leaves out is [explained above](#redis-cpu-time-and-memory). |

Below the table stand all other results by status and the highest step in which p95 stays below
500 ms and at least 99.9% of the wanted requests are answered. Change these two limits with
`--p95 MS` and `--answered PERCENT` of `timings.py`. Its text always names them.

### Limits of the servers and of the client

Everybody has an address of their own in `X-Forwarded-For`, as behind a real proxy. So the limits
for one address hold for one person, and nothing has to be raised for 2,000 people:

* Both servers refuse more than 120 requests of one address within a minute. The clock stands
  still in the lab, so this minute never ends. Nobody may send more than 120 requests in a whole
  step, and `bench` refuses a pause and a time that lead to more.
* The Rattle server allows 256 connections and 10 new live connections per second for one address
  (`PER_ADDRESS`, `LIVE_OPENINGS`), and 2,048 actions that wait for a worker (`PLACES`).

For more than 3,584 people give the Rattle server more connections, such as
`--server-env CONNECTIONS=16384`. It keeps an eighth of them for requests, so 3,584 of its default
of 4,096 can be live. The original has no such limit.

If you change a setting with `--server-env` or `--original-env`, the result names it, and the text
above the table lists all settings that differ from the defaults.

The client sends with one thread for each 500 people. It is the limit itself if its delay comes
near the answer times or its CPU share near 100% for each thread.

## Earlier results of the original

These are local end-to-end observations of PocketRealm at `49b2bb4e`. They measure mixed
authenticated traffic to one server process. Each level uses a fresh process and dataset
in each of three trials. The client, API, PostgreSQL and Redis shared one Docker
loopback namespace. The machine reported an AMD Ryzen 7 5700X3D and 16 logical CPUs,
running Node 24.22.3 on WSL 2. The database was on tmpfs with PostgreSQL JIT off.
The game clock was frozen at 2026-06-17 12:00 UTC. These timings used the earlier
xorshift32 stream per request. The functional recordings now use the Rattle generator
in [`determinism.cjs`](../determinism.cjs). The timing samples have not been rerun.

The original ran with `ACTIVITY_WORKER_MODE=off` and in the client's container. Nothing ran
`VACUUM ANALYZE` after loading the data. One profile request per player was the only warm-up,
so the numbers for one player show the first request of each kind in a fresh process.
A thread of Redis computed its waiting time from the fixed clock and kept one processor busy for
about ten seconds after each clean-up. And it ran [on Alpine](#the-system-under-the-servers),
which slows it down the more, the more players there are. A comparison today changes all of this.

## Workload

Every actor has a separate registered-account fixture, signed JWT, IP and turn bank.
The actor starts at level 20 in Forest Edge. A warm-up player read validates the token
and returned player ID. The timer excludes builds, seed work, connection setup and warm-up.
All players start the same 12-request sequence together. Each actor waits for its response
before making the next request, with no think time. This exercises bursts of the same
action. It does not estimate traffic from 1,000 people reading a page at their own pace.

1. Read the player profile, turns, skills, HP, resources and zones.
2. Change the combat log speed to 500 ms, travel to Millbrook, and return.
3. Explore for 100 turns, fight a Field Mouse using melee, then read the player again.

Requests per second uses all attempts divided by the sum of measured trial durations.
The 200/s column counts only successful JSON responses. Response time includes the client
request, server queueing, body transfer and JSON parsing. It uses the client's monotonic
clock, independent of game time. Percentiles pool all three trials and select the nearest
rank rounded up. The one-player p99 is the maximum of just 36 observations.
A 180-second request deadline protects the run. The optional `--timeout-ms` accepts
1 through 300,000 milliseconds.

## HTTP only

| Players | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 36 | 36 | 0 | 21.98 | 21.98 | 14.69 | 220.62 | 221.61 | 221.61 |
| 10 | 360 | 360 | 0 | 68.58 | 68.58 | 38.77 | 492.59 | 764.28 | 903.08 |
| 100 | 3,600 | 3,600 | 0 | 98.77 | 98.77 | 263.88 | 3,643.73 | 4,776.68 | 6,855.50 |
| 1,000 | 36,000 | 35,980 | 20 | 109.51 | 109.45 | 2,242.24 | 30,411.30 | 38,200.33 | 63,789.21 |

### Response time by route

The columns show p95 in milliseconds at each player count, including failed requests.

| Route | 1 | 10 | 100 | 1,000 |
| --- | ---: | ---: | ---: | ---: |
| `GET /api/v1/player` | 9.07 | 56.39 | 719.30 | 30,447.08 |
| `GET /api/v1/turns` | 6.88 | 27.84 | 162.30 | 1,659.50 |
| `GET /api/v1/player/skills` | 6.96 | 30.23 | 1,658.27 | 4,972.80 |
| `GET /api/v1/hp` | 14.69 | 45.49 | 392.10 | 2,724.07 |
| `GET /api/v1/resources` | 7.68 | 29.38 | 1,343.70 | 6,772.31 |
| `GET /api/v1/zones` | 33.80 | 120.43 | 699.89 | 10,823.53 |
| `PATCH /api/v1/player/settings` | 21.38 | 40.44 | 182.64 | 1,454.26 |
| `POST /api/v1/zones/travel` | 55.12 | 273.94 | 1,938.24 | 15,594.22 |
| `POST /api/v1/exploration/start` | 221.61 | 869.45 | 5,573.73 | 41,677.28 |
| `POST /api/v1/combat/start` | 140.88 | 521.78 | 3,825.52 | 33,328.04 |

At 1,000 players, 20 connections reset. Every other request returned HTTP 200.
The slowest request took 63.79 seconds.

## HTTP with a live socket per player

Each player opens a separate authenticated Socket.IO connection over WebSocket before
the warm-up. All sockets remained connected in all 12 trials. The original broadcast
2,000, 4,000 and 3,000 chat-message deliveries in the 1,000-player trials. The latency
samples measure HTTP responses. They do not measure socket-delivery latency.

| Players | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 36 | 36 | 0 | 22.02 | 22.02 | 11.42 | 220.10 | 244.93 | 244.93 |
| 10 | 360 | 360 | 0 | 66.89 | 66.89 | 45.01 | 472.24 | 785.91 | 866.34 |
| 100 | 3,600 | 3,599 | 1 | 98.83 | 98.80 | 260.00 | 3,588.29 | 4,732.23 | 7,215.31 |
| 1,000 | 36,000 | 35,999 | 1 | 107.60 | 107.59 | 2,348.40 | 35,160.99 | 45,201.11 | 68,043.17 |

### Response time by route

The columns show p95 in milliseconds at each player count, including failed requests.

| Route | 1 | 10 | 100 | 1,000 |
| --- | ---: | ---: | ---: | ---: |
| `GET /api/v1/player` | 7.74 | 47.81 | 750.26 | 2,419.06 |
| `GET /api/v1/turns` | 7.95 | 30.07 | 178.91 | 1,506.25 |
| `GET /api/v1/player/skills` | 6.56 | 42.34 | 1,677.98 | 12,457.68 |
| `GET /api/v1/hp` | 11.42 | 50.88 | 370.95 | 3,198.90 |
| `GET /api/v1/resources` | 5.95 | 26.10 | 1,582.74 | 12,562.50 |
| `GET /api/v1/zones` | 27.99 | 146.72 | 698.46 | 9,386.94 |
| `PATCH /api/v1/player/settings` | 22.24 | 44.28 | 191.79 | 1,736.32 |
| `POST /api/v1/zones/travel` | 60.69 | 285.44 | 2,202.02 | 18,821.71 |
| `POST /api/v1/exploration/start` | 244.93 | 810.73 | 5,321.95 | 51,077.34 |
| `POST /api/v1/combat/start` | 141.46 | 496.78 | 3,802.16 | 36,923.13 |

One exploration request at 100 players and one at 1,000 players returned 500.
The server logs were not saved, so the samples cannot establish the cause.
No requests hit the 180-second deadline.
The profiles were run separately. Differences between them also include run-to-run variation.

## Earlier 20-second deadline

The [initial run](20s) used an earlier version of `bench.mjs` with the same HTTP sequence.
Those files lack the `timeoutMs` field, so the configured deadline cannot be verified from them.
At 1,000 players the client timed out 5,915 times. There were also nine HTTP 500 responses,
five fetch errors, two `ALREADY_IN_ZONE` and four `WRONG_ZONE` replies. A timed-out action
may still complete on the server. The following request may therefore observe a different
zone. Use the longer-deadline runs above for comparisons of response times.

| Players | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 36 | 36 | 0 | 21.87 | 21.87 | 11.02 | 222.21 | 242.26 | 242.26 |
| 10 | 360 | 360 | 0 | 66.74 | 66.74 | 40.34 | 515.49 | 803.24 | 952.66 |
| 100 | 3,600 | 3,600 | 0 | 95.81 | 95.81 | 304.38 | 3,622.65 | 4,915.34 | 7,223.08 |
| 1,000 | 36,000 | 30,065 | 5,935 | 112.07 | 93.60 | 2,568.24 | 20,001.71 | 20,074.65 | 20,151.55 |

## Repeat one server alone

Without `--server` the lab measures the original alone, with the same preparations. Every
benchmark needs `--output`, so that no run replaces the published results.

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm --output original bench
python -B -m online.reference.lab --game /path/to/PocketRealm --output original-live bench --live
python -B -m online.reference.lab --game /path/to/PocketRealm --output diagnostic bench --timeout-ms 20000
python -B -m online.reference.timings original
```

These print the tables of the earlier results again:

```sh
python -B -m online.reference.timings
python -B -m online.reference.timings online/reference/measurements/live
python -B -m online.reference.timings online/reference/measurements/20s
```

The same client can measure a fresh test deployment. Follow the
[external deployment requirements](../README.md#use-an-external-deployment). Use the same
hardware, CPU allocation, locality, clock, random stream, worker configuration and fixture
settings. The lab knows neither the program nor the storage of an external server, so note them
yourself. That server also remains running for all trials. Restarting it and testing one level
at a time reduces carry-over between levels.

```sh
python -B -m online.reference.lab --network parity --output candidate bench --live 100 \
  --url http://candidate:4000 \
  --database postgresql://postgres@db:5432/pocketrealm_parity \
  --redis redis://cache:6379/0
python -B -m online.reference.timings candidate --players 100
```

## Files

Each `N.json` contains the trial durations, status counts, aggregate and per-route timings.
In the private lab it also holds the [CPU time and memory](#redis-cpu-time-and-memory) of each trial.
Each `N.samples.json.gz` holds three arrays of observations. The fields are the zero-based
actor, zero-based trace position, route, result code and elapsed microseconds. The independent
[checker](../timings.py) validates the request sequence for every actor and recomputes counts,
rates, means and percentiles. There is no retry of a failed HTTP action.

With `--people`, `N` is the number of people, and the samples are one array that begins with the
warm-up. `wanted` and `sent` are milliseconds from the start of the measured time, and `late`
marks a click that had to wait.
