# Performance of the game server

`bench` compares the original at `49b2bb4e` with the Rattle server, called `candidate` here. Both get
the same traffic, one after the other, on the same machine and with the same data in the same database.
It answers two questions:

* [How many people can one server bear?](#how-many-people-a-server-can-bear) With `--people`
  everybody pauses like somebody who reads the page.
* [How much work does a server get done?](#how-much-work-a-server-gets-done) Here nobody pauses.

[timings.py](../timings.py) computes all tables on this page from the [published files](#files).

## How many people a server can bear

These are the highest steps in which a server answered at least 99.9% of the requests, 95% of them in
less than 500 ms, in each of two runs. [All steps](#all-steps-with-people) stand further below.

<!-- timings summary people/half-1 people/half-2 people/one-1 people/one-2 people/whole-1 people/whole-2 -->
**Not measured yet.**
<!-- end -->

Repeat this from the repository root with the [images](../README.md) built, while the machine does
nothing else. `./server` is `standstill`, the Rattle server's program for the lab. Build
`//realm/online/app:standstill` like [the real one](../../../realm/online/HOSTING.md#build-on-x86-64-linux).

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --storage disk --output people-1 bench --people 100,250,500,1000,2000
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --storage disk --output people-2 bench --people 100,250,500,1000,2000 --reverse
python -B -m online.reference.timings people-1 people-2
```

Each number is a step, and in each step both servers get the same people. The servers take turns in going
first from step to step. `--reverse` turns this order round, so over two runs each server goes first
once in every step. Five steps take about 20 minutes. Another program that writes to the same disk in the
meantime can slow a server down a lot, because each saved action waits until the disk has it.

| Option of `bench` | Default | Meaning |
| --- | --- | --- |
| `--people LIST` | none | Rising numbers from 1 to 10,000 |
| `--pause SECONDS` | 5 | Average time between two clicks of one person |
| `--seconds SECONDS` | 60 | Measured time. It begins after a warm-up of two pauses |
| `--timeout-ms MS` | 10000 | A request without an answer fails after this time |
| `--reverse` | off | The other server goes first in each step |

### What the people do

Everybody has a valid session and a live connection before the clicks begin. Nobody types a
password in the run. The first clicks are spread over the first pause. After that each pause is
drawn evenly between 0.4 and 1.6 times the average, so between 2 and 8 seconds. The draws come
from a fixed seed and are the same for every server and every run.

**The 5 seconds are an assumption. Nobody has measured them with real players.** Somebody who
reads the report of a fight pauses longer, and somebody who only travels and explores pauses
shorter. Most requests come from the clicks, so we expect that with half of this pause a server bears
little more than half as many people. Nobody has measured that either. Try another `--pause` before you
rely on a number.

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

### What the tables show

| Column | Meaning |
| --- | --- |
| Run, Turn | Which of the folders, and whether the server went first (1) or second (2) in this step |
| Wanted/s | Requests that the people and their pages wanted to send, per second of the measured time |
| Answered/s | Answers with 200 that arrived in the measured time, per second |
| Answered | Share of the wanted requests that got 200, also when the answer came after the measured time |
| p50, p95, p99 ms | Time from the moment of the click to the end of the answer. Somebody who clicks while the answer to the click before is still open waits for that one too. Failed requests count, and a dash stands for a request that was never sent. |
| Late | Clicks at a moment when the answer to the click before was still open. They leave right after it, or never if the measured time is over. |
| Dropped | Live connections that closed before the end. They aren't opened again. |
| Client delay ms | p99 of the time by which the client itself sent too late |
| CPU | CPU time as a share of the measured time. 100% is one processor. A server that runs without Redis has `none` there. |
| MiB | Memory at the end of the measured time. What it leaves out is [explained below](#redis-cpu-time-and-memory). |

Below each table stand all other results by status and the highest step within both limits in every
run. Change the limits with `--p95 MS` and `--answered PERCENT` of `timings.py`. Its text always names them.

### Limits of the servers and of the client

Everybody has an address of their own in `X-Forwarded-For`, as behind a real proxy. So the limits
for one address hold for one person, and nothing has to be raised for 2,000 people:

* Both servers refuse more than 120 requests of one address within a minute. The clock stands
  still in the lab, so this minute never ends. Nobody may send more than 120 requests in a whole
  step, and `bench` refuses a pause and a time that lead to more.
* The Rattle server allows 256 connections and 10 new live connections per second for one address
  (`PER_ADDRESS`, `LIVE_OPENINGS`), and 2,048 actions that wait for a worker (`PLACES`).

The Rattle server takes 4,096 connections at a time, those of the requests included, and at most 3,584 of
them can be live. For thousands of people give it more, such as `--server-env CONNECTIONS=16384`. The original
has no such limit.

If you change a setting with `--server-env` or `--original-env`, the text above the table names it, like all
settings that differ from the defaults.

The client sends with one thread for each 500 people. It is the limit itself if its delay comes
near the answer times or if one of its threads has hardly any time left. A line below the table names each step in
which the delay reached half of the p95 or the busiest thread worked for 80% of the time.

## How much work a server gets done

Here everybody sends the next request as soon as the answer is there. The databases lie on disk in the first
comparison and in memory in the second.

### On disk

<!-- timings work compare/disk -->
**Not measured yet.**
<!-- end -->

### In memory

<!-- timings work compare/memory -->
**Not measured yet.**
<!-- end -->

### Repeat the comparison

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --storage disk --output compare-disk bench
python -B -m online.reference.timings compare-disk
```

Rising numbers at the end select the player counts, for instance `bench 1 10`. Add `--live` for a live
connection per player, opened before the warm-up. Without `--server` the lab measures the original alone.

Each player count has three trials of each server. The servers take turns, and in the second and fourth
player count the other one begins. For each player count the lab loads the data once and runs `VACUUM ANALYZE`.
Before each trial, also with `--people`,

* PostgreSQL makes a fresh copy of the loaded database and writes a checkpoint. Nothing of the
  trial before is left, neither a row nor an index that a server added.
* Redis is emptied.
* a new container starts a fresh process of the server. It ends with the trial.
* a hundred players who aren't measured go through the [whole sequence](#workload), ten at a time. A
  fresh Node process compiles its code during its first requests, and a server that has run for a
  while doesn't wait for that. After only ten such players the original got less done with 1 and
  with 10 players, in a test that isn't published here. One of the hundred goes first, because the
  original starts its worker threads with the first travel and refuses others who wait for them too
  long. Whoever gets a 5xx all the same asks again.

With `--storage memory`, the default, PostgreSQL keeps its data in tmpfs. With `--storage disk`
they lie in an unnamed volume on Docker's disk. `fsync`, `synchronous_commit` and
`full_page_writes` are on in both cases, so on disk a commit waits until its log has reached
the disk. The launcher reads the file system and the settings back from the running database.
It stops if the data are in the wrong place.

Each server keeps its own defaults, for instance for its threads. The original also gets the
`connection_limit=20` and `pool_timeout=15` that its deployment guide sets for the database.
Its main thread and each of its four workers have a pool of their own, so PostgreSQL allows 200
connections here. Change the settings of a server with `--original-env NAME=VALUE` and
`--server-env NAME=VALUE`. The original answers travel and exploration on up to four worker threads. It
refuses them with 503 when more than 64 wait or one waits for two seconds.
`--original-env ACTIVITY_WORKER_MODE=off` does that work on the main thread, as in the
[earlier results](#earlier-results-of-the-original). Leave `RANKING_SECONDS` of the Rattle server
unset. The 0 for replays calculates every ranking again.

### When a server breaks down

That is a result too. Its file then says why in `broken` and holds what is known. This happens when the server

* exits or isn't ready within 30 seconds,
* has no live connection for somebody or closes one before the measurement,
* fails one of the requests before the measurement,
* or answers none of the measured requests with 200.

It isn't tried with more people, while the other server goes on. The command still exits with 0. Any other failure
is one of the lab. Then the command exits with 2, and all results that were finished are in the output directory. The
[checker](#files) refuses it, because it knows from the plan what is missing.

## What makes the comparison fair

### The system under the servers

Both servers run in containers from the same base image, Ubuntu with glibc. The [recipe](../Dockerfile.hosted) of
the original's image names it by its digest, and the launcher takes it from there for the candidate. Before the first
trial it checks that the original's image begins with the same layers. `--original-image` and `--server-image` choose
other images, and the tables name them. The original was hosted on Render, in its native environment for Node. That is
[Debian 12](https://render.com/docs/native-runtimes), also with glibc.

The recordings of the original come from another image, Alpine with the C library musl. In a
[replay of all recordings](../verification/README.md#in-the-image-for-speed-tests) on Ubuntu the original answered the
same, except where requests compete at the same moment and right after that. Those answers vary on Alpine too.

This table shows how quick it is in both with 500 people. On Alpine (`pocketrealm-reference`) it ran alone and only with
so many. Everything else was the same:

<!-- timings images people/whole-1 people/whole-2 people/alpine-1 people/alpine-2 -->
**Not measured yet.**
<!-- end -->

A likely cause of the difference is a lock. On musl all threads of a program share one for its memory. In samples
that aren't published here, the threads of Prisma's query engine waited at it.
`--original-image pocketrealm-reference:49b2bb4e` runs the original on Alpine again.

`--cpus N` and `--memory MIB` give both servers as little as a small hosted machine has.
PostgreSQL, Redis and the client keep the whole machine, because a hosted database runs on
another one. The two smallest paid plans of Render have
[0.5 CPU with 512 MB and 1 CPU with 2 GB](https://render.com/pricing). A processor of this machine is not a
processor of theirs. The requests never leave the machine and no connection is encrypted, so all times are without
the way through the internet and without TLS.

### Redis, CPU time and memory

The original runs with Redis. It keeps its rankings, rate limits, fights in progress and pending
loot there, and its live messages pass through it. The Rattle server runs without Redis. It keeps
these data in its own memory and in its own tables in PostgreSQL. This is the one difference in
the surroundings, so what Redis needs counts for the original. The lab doesn't take that from the
name of a server. It counts the connections that Redis receives during a trial.

`use` in each trial names the CPU time that the server, Redis, PostgreSQL and the client spent
while the timer ran, and their memory right after it. Memory means heaps and stacks. It leaves
out cached files and the buffers that PostgreSQL's processes share. `redis` is `null` for a
server that didn't connect to it. The comparison without pauses shows:

| Column | Meaning |
| --- | --- |
| CPU ms/request | CPU time of the server, and of Redis if the server uses it |
| PostgreSQL ms/request | CPU time of PostgreSQL. A server without Redis may leave more work to it, so compare the sum of both columns too. |
| Memory MiB | Memory of the server, and of Redis if the server uses it, in the trial with the most |
| Client CPU | CPU time of the client as a share of the measured time. The client sends all requests from one thread. Close to 100% it is the limit itself, and a faster server can't show it. A line below the table names each player count in which this thread worked for 80% of a trial. |

### What still differs

* The original runs its periodic jobs. Within a trial it saves its response times and counts its live connections
  once a minute. `standstill`, the Rattle server's program for the lab, runs none. The real one looks
  for due rounds of bosses, expeditions and roulette every second. Every minute it saves its response times and looks
  for weekly prizes and new world events, and every hour and every day it deletes old rows. `standstill` records its response times
  too but doesn't save them. Nobody has measured what these jobs cost.
* Both servers draw their random numbers per request from [the same generator](../determinism.cjs).
  The original's worker threads don't know the request. Each of them draws a sequence of its own, so a
  journey or an exploration can end differently.
* The clock stands still for all programs. What both servers do at most once a minute for each player happens
  only once, for instance noting the last activity.

## Workload

Every actor has a separate registered-account fixture, signed JWT, IP and turn bank.
The actor starts at level 20 in Forest Edge. A warm-up player read validates the token
and returned player ID. The timer excludes builds, seed work, connection setup and warm-up.
Without pauses all players start the same 12-request sequence together, and each waits for the
response before making the next request. This exercises bursts of the same action.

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

## All steps with people

### 0.5 processors and 512 MiB

<!-- timings people people/half-1 people/half-2 -->
**Not measured yet.**
<!-- end -->

### 1 processor and 2,048 MiB

<!-- timings people people/one-1 people/one-2 -->
**Not measured yet.**
<!-- end -->

### The whole machine

<!-- timings people people/whole-1 people/whole-2 -->
**Not measured yet.**
<!-- end -->

## Earlier results of the original

These stay here as history. They measured the original alone and in other surroundings, so don't set them
against the tables above. The original ran [on Alpine](#the-system-under-the-servers), with
`ACTIVITY_WORKER_MODE=off` and in the client's container. The database was in memory, and nothing ran
`VACUUM ANALYZE` after loading the data. One profile request per player was the only warm-up,
so the numbers for one player show the first request of each kind in a fresh process.
A thread of Redis computed its waiting time from the fixed clock and kept a processor busy.
The random numbers came from another generator than today.

### HTTP only

<!-- timings history earlier/http -->
* Machine: AMD Ryzen 7 5700X3D 8-Core Processor, 16 logical processors

| Players | Server | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | original | 36 | 36 | 0 | 21.98 | 21.98 | 14.69 | 220.62 | 221.61 | 221.61 |
| 10 | original | 360 | 360 | 0 | 68.58 | 68.58 | 38.77 | 492.59 | 764.28 | 903.08 |
| 100 | original | 3,600 | 3,600 | 0 | 98.77 | 98.77 | 263.88 | 3,643.73 | 4,776.68 | 6,855.50 |
| 1,000 | original | 36,000 | 35,980 | 20 | 109.51 | 109.45 | 2,242.24 | 30,411.30 | 38,200.33 | 63,789.21 |

* 1,000 players, original: 20 × TypeError:ECONNRESET

The p95 of each route in milliseconds, failed requests included: original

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
<!-- end -->

### With a live connection per player

This was a separate run, so the difference to the one above includes the variation between runs. The server's
logs were not saved. So nothing shows why it answered two explorations with 500.

<!-- timings history earlier/live -->
* Machine: AMD Ryzen 7 5700X3D 8-Core Processor, 16 logical processors

| Players | Server | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | original | 36 | 36 | 0 | 22.02 | 22.02 | 11.42 | 220.10 | 244.93 | 244.93 |
| 10 | original | 360 | 360 | 0 | 66.89 | 66.89 | 45.01 | 472.24 | 785.91 | 866.34 |
| 100 | original | 3,600 | 3,599 | 1 | 98.83 | 98.80 | 260.00 | 3,588.29 | 4,732.23 | 7,215.31 |
| 1,000 | original | 36,000 | 35,999 | 1 | 107.60 | 107.59 | 2,348.40 | 35,160.99 | 45,201.11 | 68,043.17 |

* 100 players, original: 1 × 500:INTERNAL_ERROR
* 1,000 players, original: 1 × 500:INTERNAL_ERROR

The p95 of each route in milliseconds, failed requests included: original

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
<!-- end -->

### With a deadline of 20 seconds

This first run used an earlier version of `bench.mjs` with the same sequence. Its files don't name the deadline.
A timed-out action may still complete on the server, so the next request can find the player in another zone.

<!-- timings history earlier/20s -->
* Machine: AMD Ryzen 7 5700X3D 8-Core Processor, 16 logical processors

| Players | Server | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | original | 36 | 36 | 0 | 21.87 | 21.87 | 11.02 | 222.21 | 242.26 | 242.26 |
| 10 | original | 360 | 360 | 0 | 66.74 | 66.74 | 40.34 | 515.49 | 803.24 | 952.66 |
| 100 | original | 3,600 | 3,600 | 0 | 95.81 | 95.81 | 304.38 | 3,622.65 | 4,915.34 | 7,223.08 |
| 1,000 | original | 36,000 | 30,065 | 5,935 | 112.07 | 93.60 | 2,568.24 | 20,001.71 | 20,074.65 | 20,151.55 |

* 1,000 players, original: 5,915 × TimeoutError, 9 × 500:INTERNAL_ERROR, 5 × TypeError, 2 × 400:ALREADY_IN_ZONE, 4 × 403:WRONG_ZONE

The p95 of each route in milliseconds, failed requests included: original

| Route | 1 | 10 | 100 | 1,000 |
| --- | ---: | ---: | ---: | ---: |
| `GET /api/v1/player` | 9.92 | 61.31 | 707.78 | 20,085.15 |
| `GET /api/v1/turns` | 6.64 | 29.32 | 171.60 | 13,714.06 |
| `GET /api/v1/player/skills` | 5.97 | 33.94 | 1,210.62 | 10,927.51 |
| `GET /api/v1/hp` | 11.02 | 51.58 | 397.75 | 2,921.83 |
| `GET /api/v1/resources` | 5.92 | 28.82 | 1,736.83 | 12,168.40 |
| `GET /api/v1/zones` | 28.20 | 126.06 | 684.35 | 10,506.40 |
| `PATCH /api/v1/player/settings` | 24.80 | 37.67 | 213.59 | 1,219.98 |
| `POST /api/v1/zones/travel` | 55.48 | 283.65 | 2,209.45 | 17,729.90 |
| `POST /api/v1/exploration/start` | 242.26 | 869.43 | 5,672.14 | 20,006.58 |
| `POST /api/v1/combat/start` | 159.39 | 542.18 | 3,808.33 | 20,001.60 |
<!-- end -->

## Measure an external server

The same client can measure a fresh test deployment. Follow the
[external deployment requirements](../README.md#use-an-external-deployment). Use the same
hardware, CPU allocation, locality, clock, random stream, worker configuration and fixture
settings. The lab knows neither the program nor the storage of an external server, so note them
yourself. That server also remains running for all trials. Restarting it and testing one level
at a time reduces carry-over between levels.

```sh
python -B -m online.reference.lab --network parity --output external bench --live 100 \
  --url http://candidate:4000 \
  --database postgresql://postgres@db:5432/pocketrealm_parity \
  --redis redis://cache:6379/0
python -B -m online.reference.timings external
```

## Files

Every benchmark needs `--output` with a new or empty directory. The published ones are in [people](people),
[compare](compare) and [earlier](earlier). Before the first trial the client writes down in `run.json` what it is going
to do:

| Part | Content |
| --- | --- |
| `run` | A random number. Every result of the run carries it. |
| `steps` | The numbers of players, and for each the order in which the servers take turns |
| `people` or `players` | The settings of the traffic: pause, times, live connections, trials and warm-up |
| `servers` | The program's SHA-256 or commit, the image and the settings of each server. The commit stands there only if the image holds the files of that commit. |
| `storage` | The file system and PostgreSQL's settings |
| `lab` | One SHA-256 over all files of the lab that a benchmark uses, the limits of the servers' machine, and the IDs of the other images |
| `client` | The processors, the memory, the kernel and Node |

The results lie in `original` and `candidate`, and those of an external server in `external`. `N.json` holds for each
trial with N players its turn, status counts, times for all requests and for each route, and the
[CPU time and memory](#redis-cpu-time-and-memory).

`N.samples.json.gz` holds every single request of each trial, as columns of equal length: the zero-based actor,
the zero-based position in the sequence, the route, the result code and the elapsed microseconds `us`. The earlier results
hold rows instead. With `--people` there is no position. The samples begin with the warm-up there. `wanted` is the
moment of the click in milliseconds from the start of the measured time, `delay` the milliseconds until the request left, and
`late` marks a click that had to wait. A request that was never sent has the code `unsent` and no `delay` and `us`.

The [checker](../timings.py) computes everything again from the samples, without the code of the client. It reads in
the plan what a run has to hold, and refuses

* a run without a planned result, unless the server broke down before
* results that weren't planned, come from another run or stand above a breakdown
* a server that didn't take its turns, and two runs in the same order
* the same run twice
* runs of different servers, surroundings, settings or labs. That holds for all tables of this page together. Only the
  size of the machine, the numbers of people, the storage and the original's image change from table to table.
  The plan of an external server names neither its program nor the lab, so nobody can compare those.
* a sequence with gaps

The [earlier results](#earlier-results-of-the-original) have no plan, so only their numbers are checked.

The first command prints the tables of any run, the second compares this page with the published files, and the
third writes its tables again:

```sh
python -B -m online.reference.timings FOLDER
python -B -m online.reference.timings --check
python -B -m online.reference.timings --write
```
