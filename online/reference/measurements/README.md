# Performance of the game server

`bench` compares the original at `49b2bb4e` with the Rattle server, called `candidate` here. The servers take
turns on the same machine. Each starts with a fresh copy of the same data. Both follow the same plan.
With `--people`, retries and missed clicks can change which requests reach each server.
The Rattle server was its first release. [Another page](../../speed/README.md) compares newer versions of both.

The comparison answers two questions.

* [How many people can one server bear?](#how-many-people-a-server-can-bear) With `--people`
  everybody pauses like somebody who reads the page.
* [How much work does a server get done?](#how-much-work-a-server-gets-done) Here nobody pauses.

[timings.py](../timings.py) computes the marked results tables from the [published files](#files).

## How many people a server can bear

These are the highest steps in which a server answered at least 99.9% of the requests, 95% of them in
less than 500 ms, in each of two runs. [All steps](#all-steps-with-people) stand further below.

<!-- timings summary people/half-1 people/half-2 people/one-1 people/one-2 people/whole-1 people/whole-2 -->
| The server gets | Original | Candidate |
| --- | ---: | ---: |
| 0.5 processors and 512 MiB | 100 | 1,200 or more |
| 1 processor and 2,048 MiB | 400 | 2,400 or more |
| the whole machine | 1,500 | 3,000 or more |
<!-- end -->

All eight runs of the Rattle server used the same `standstill` executable. The authors identified its source as
[`d5ff6c61`](https://github.com/Clar17y/PocketRealm-Rattle/commit/d5ff6c615c3f454e72ea28fcbad5265699b6005b).
The release check compares the recorded SHA-256 with that of the proved build and gives the result in the
[report](../../server/REPORT.md#what-the-checks-establish).

Repeat this from the repository root with the [images](../README.md) built, while the machine does
nothing else. `./server` is `standstill`. Build
`//realm/online/app:standstill` like [the real one](../../../realm/online/HOSTING.md#build-on-x86-64-linux).

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --server-env CONNECTIONS=16384 --storage disk --output people-1 bench --people 500,1000,1500,2000,3000
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --server-env CONNECTIONS=16384 --storage disk --output people-2 bench --people 500,1000,1500,2000,3000 --reverse
python -B -m online.reference.timings people-1 people-2
```

That is the whole machine. For the smallest one we added `--cpus 0.5 --memory 512` and used the steps
`50,100,200,400,800,1200`, for the other one `--cpus 1 --memory 2048` and `200,400,800,1200,1600,2400`.

Each number is a step, and in each step both servers get the same people. The servers take turns in going
first from step to step. `--reverse` turns this order round, so over two runs each server goes first
once in every step. The five steps above give each server five minutes of measurement and 50 seconds of warm-up.
Allow extra time for setup and outstanding requests. Other writes to the same disk can delay commits
because PostgreSQL waits for the transaction log to reach disk.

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

**The five-second pause is an assumption.** The lab draws pauses independently of what a player does.
Most requests come from clicks, so we expect that halving the pause would let a server handle little more than
half as many people. All published runs with pauses use five seconds on average. Try another `--pause` before
you rely on a number.

The clicks repeat the 12 requests of the [workload](#workload). Each person draws a starting position.
Anyone who draws the return trip starts with the next request instead. If a request gets no reply, a 429 or
a 5xx, the next click retries it.

An open page of the original also asks by itself. The people do the same at the same intervals.
Their pages were opened at different times in the last five minutes.

| Every | Requests | Source in `apps/web/src/app/game` |
| --- | --- | --- |
| 60 s | `GET /turns`, `/hp`, `/resources` | `useGameController.ts:503`, `hooks/useGamePolling.ts` |
| 60 s | `GET /achievements/unclaimed-count` | `hooks/useAchievements.ts:44` |
| 300 s | `GET /pvp/notifications/count` | `useGameController.ts:504` |
| 300 s | `GET /friends/requests/incoming`, `/friends/mail/unread-count` | `useGameController.ts:505` |

On relevant screens the site polls HP if it is below maximum. It polls resources if stamina or mana is below maximum.
Polling requires a visible, focused page and stops after two minutes without activity. The lab polls for everyone,
even before a first fight. It skips encounter polls every 15 seconds, guild expedition refreshes every 30 seconds
and roulette polls every 3 or 5 seconds. It also skips the optional expedition advance every 10 seconds.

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
| Client delay ms | The p99 delay from the planned time to request start excludes `late` and `unsent` requests. |
| CPU | CPU time as a share of the measured time. 100% is one processor. A server that runs without Redis has `none` there. |
| MiB | Memory at the end of the measured time. What it leaves out is [explained below](#redis-cpu-time-and-memory). |

Below each table stand all other results by status and the highest step within both limits in every
run. Change the limits with `--p95 MS` and `--answered PERCENT` of `timings.py`. Its text always names them.

### Limits of the servers and of the client

Each person has a separate address in `X-Forwarded-For`. The lab keeps the default limits per address.

* Both servers limit the benchmark's API requests to 120 per address per minute. The Rattle server uses
  the fixed game clock for this limit. With `--people`, `bench` rejects a plan with more than 120 requests
  per person over the whole step, including the profile greeting, warm-up and polls.
* The Rattle server allows 256 connections and 10 new live connections per second for one address
  (`PER_ADDRESS`, `LIVE_OPENINGS`), and 2,048 actions that wait for a worker (`PLACES`).

With enough file descriptors, the Rattle server allows 4,096 connections by default, including HTTP.
It reserves one eighth for HTTP, leaving at most 3,584 live connections. The published runs use
`--server-env CONNECTIONS=16384`. The original has no such limit.

The description of each private run lists overrides from `--server-env` and `--original-env`.
It omits fixed lab settings such as the clock.

Each client thread sends requests for up to 500 people. A busy client can limit the result. The table warns
when the client's p99 delay reaches half the p95 response time or a thread uses at least 80% of one processor.

## How much work a server gets done

Here everybody sends the next request as soon as the answer is there. The databases lie on disk in the first
comparison and in memory in the second.

### On disk

<!-- timings work compare/disk -->
* Machine: AMD Ryzen 7 5700X3D 8-Core Processor, 16 logical processors, 63 GiB of memory
* A server gets the whole machine. PostgreSQL keeps its data on disk.
* Original: commit `49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31`, image `pocketrealm-hosted:49b2bb4e`. Settings that differ from its defaults: `NODE_ENV=production`, `LOG_LEVEL=error`, `DATABASE_URL=postgresql://postgres@127.0.0.1:5432/pocketrealm_parity?connection_limit=20&pool_timeout=15`
* Candidate: program `standstill`, sha256 `d1bae872cd14da6d8aa67cd3dc720d6225a8e8433efb79fac84a3b8049b0d79c`, image `swift:6.2-noble@sha256:27e5cc21c07d96c69772d5ac5051c96fbb5c0ea4732ffcc598f173d8a29e4670`. Settings that differ from its defaults: `CONNECTIONS=16384`

| Players | Server | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms | CPU ms/request | PostgreSQL ms/request | Memory MiB | Client CPU |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | original | 36 | 36 | 0 | 71.34 | 71.34 | 4.13 | 62.88 | 65.02 | 65.02 | 14.14 | 3.68 | 661 | 6% |
| 1 | candidate | 36 | 36 | 0 | 216.73 | 216.73 | 1.75 | 15.47 | 19.57 | 19.57 | 1.30 | 2.53 | 10 | 14% |
| 10 | original | 360 | 360 | 0 | 279.77 | 279.77 | 12.46 | 107.57 | 178.81 | 205.56 | 14.81 | 4.19 | 665 | 19% |
| 10 | candidate | 360 | 360 | 0 | 1,206.42 | 1,206.42 | 3.89 | 25.91 | 30.62 | 39.13 | 1.53 | 3.38 | 10 | 62% |
| 100 | original | 3,600 | 3,268 | 332 | 435.95 | 395.75 | 57.81 | 650.88 | 793.38 | 938.52 | 12.86 | 3.88 | 748 | 35% |
| 100 | candidate | 3,600 | 3,600 | 0 | 1,239.49 | 1,239.49 | 52.69 | 242.96 | 299.32 | 306.00 | 1.62 | 3.68 | 11 | 73% |
| 1,000 | original | 36,000 | 30,738 | 5,262 | 500.50 | 427.35 | 211.44 | 6,503.69 | 18,425.30 | 22,165.17 | 10.63 | 3.13 | 1,149 | 38% |
| 1,000 | candidate | 36,000 | 36,000 | 0 | 1,058.15 | 1,058.15 | 599.70 | 2,853.38 | 3,049.87 | 3,103.02 | 1.63 | 4.62 | 17 | 76% |

* 100 players, original: 244 × 503:ACTIVITY_BUSY, 31 × 400:ALREADY_IN_ZONE, 57 × 403:WRONG_ZONE
* 1,000 players, original: 3,819 × 503:ACTIVITY_BUSY, 1,020 × 403:WRONG_ZONE, 423 × 400:ALREADY_IN_ZONE

The p95 of each route in milliseconds, failed requests included: original / candidate

| Route | 1 | 10 | 100 | 1,000 |
| --- | ---: | ---: | ---: | ---: |
| `GET /api/v1/player` | 4.53 / 1.75 | 16.28 / 4.23 | 498.75 / 225.35 | 19,392.56 / 2,750.93 |
| `GET /api/v1/turns` | 2.74 / 0.94 | 7.23 / 3.19 | 48.26 / 45.59 | 340.44 / 509.43 |
| `GET /api/v1/player/skills` | 2.23 / 1.03 | 12.46 / 2.69 | 655.63 / 33.29 | 14,651.63 / 434.97 |
| `GET /api/v1/hp` | 4.33 / 1.53 | 16.73 / 3.62 | 91.92 / 39.02 | 493.15 / 442.92 |
| `GET /api/v1/resources` | 2.61 / 1.35 | 8.45 / 3.19 | 43.85 / 39.68 | 343.30 / 451.42 |
| `GET /api/v1/zones` | 7.13 / 4.08 | 25.56 / 7.66 | 144.42 / 67.59 | 1,050.81 / 730.58 |
| `PATCH /api/v1/player/settings` | 3.80 / 4.10 | 8.18 / 6.64 | 44.55 / 62.41 | 273.70 / 698.64 |
| `POST /api/v1/zones/travel` | 19.96 / 6.36 | 60.01 / 11.72 | 674.05 / 91.48 | 909.90 / 1,185.55 |
| `POST /api/v1/exploration/start` | 65.02 / 19.57 | 188.12 / 37.88 | 832.62 / 241.56 | 1,096.31 / 2,790.07 |
| `POST /api/v1/combat/start` | 50.81 / 15.47 | 100.60 / 28.53 | 530.65 / 301.66 | 4,882.64 / 3,081.97 |
<!-- end -->

### In memory

<!-- timings work compare/memory -->
* Machine: AMD Ryzen 7 5700X3D 8-Core Processor, 16 logical processors, 63 GiB of memory
* A server gets the whole machine. PostgreSQL keeps its data in memory.
* Original: commit `49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31`, image `pocketrealm-hosted:49b2bb4e`. Settings that differ from its defaults: `NODE_ENV=production`, `LOG_LEVEL=error`, `DATABASE_URL=postgresql://postgres@127.0.0.1:5432/pocketrealm_parity?connection_limit=20&pool_timeout=15`
* Candidate: program `standstill`, sha256 `d1bae872cd14da6d8aa67cd3dc720d6225a8e8433efb79fac84a3b8049b0d79c`, image `swift:6.2-noble@sha256:27e5cc21c07d96c69772d5ac5051c96fbb5c0ea4732ffcc598f173d8a29e4670`. Settings that differ from its defaults: `CONNECTIONS=16384`

| Players | Server | Requests | HTTP 200 | Other | Requests/s | 200/s | p50 ms | p95 ms | p99 ms | Max ms | CPU ms/request | PostgreSQL ms/request | Memory MiB | Client CPU |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | original | 36 | 36 | 0 | 73.98 | 73.98 | 4.32 | 57.91 | 78.73 | 78.73 | 14.75 | 3.90 | 658 | 7% |
| 1 | candidate | 36 | 36 | 0 | 238.68 | 238.68 | 1.71 | 14.51 | 18.78 | 18.78 | 1.28 | 2.53 | 10 | 15% |
| 10 | original | 360 | 360 | 0 | 299.13 | 299.13 | 12.43 | 96.00 | 169.04 | 197.94 | 14.63 | 3.96 | 669 | 19% |
| 10 | candidate | 360 | 360 | 0 | 1,247.11 | 1,247.11 | 3.72 | 24.19 | 30.64 | 36.73 | 1.53 | 3.36 | 10 | 60% |
| 100 | original | 3,600 | 3,182 | 418 | 478.71 | 423.13 | 69.33 | 577.64 | 761.88 | 890.90 | 11.51 | 3.46 | 758 | 35% |
| 100 | candidate | 3,600 | 3,600 | 0 | 1,323.00 | 1,323.00 | 48.85 | 234.21 | 256.59 | 267.58 | 1.61 | 3.64 | 11 | 76% |
| 1,000 | original | 36,000 | 32,092 | 3,908 | 487.35 | 434.44 | 128.74 | 8,220.78 | 19,626.44 | 23,107.30 | 11.95 | 3.44 | 1,111 | 38% |
| 1,000 | candidate | 36,000 | 36,000 | 0 | 1,087.01 | 1,087.01 | 573.39 | 2,750.03 | 3,114.79 | 3,152.46 | 1.63 | 4.65 | 16 | 78% |

* 100 players, original: 292 × 503:ACTIVITY_BUSY, 112 × 403:WRONG_ZONE, 14 × 400:ALREADY_IN_ZONE
* 1,000 players, original: 2,372 × 503:ACTIVITY_BUSY, 1,022 × 403:WRONG_ZONE, 514 × 400:ALREADY_IN_ZONE

The p95 of each route in milliseconds, failed requests included: original / candidate

| Route | 1 | 10 | 100 | 1,000 |
| --- | ---: | ---: | ---: | ---: |
| `GET /api/v1/player` | 4.74 / 1.71 | 13.25 / 4.08 | 486.46 / 204.39 | 20,089.03 / 2,632.99 |
| `GET /api/v1/turns` | 2.90 / 0.93 | 7.66 / 3.38 | 73.20 / 40.18 | 134.61 / 532.78 |
| `GET /api/v1/player/skills` | 2.38 / 1.01 | 10.18 / 3.33 | 604.28 / 30.81 | 186.47 / 397.34 |
| `GET /api/v1/hp` | 4.32 / 1.57 | 14.11 / 3.77 | 107.42 / 30.09 | 236.90 / 425.13 |
| `GET /api/v1/resources` | 2.48 / 1.55 | 7.83 / 3.42 | 67.57 / 41.34 | 166.15 / 436.78 |
| `GET /api/v1/zones` | 7.21 / 3.50 | 26.63 / 8.39 | 223.29 / 63.41 | 373.19 / 731.13 |
| `PATCH /api/v1/player/settings` | 2.48 / 2.15 | 8.21 / 5.26 | 60.64 / 55.92 | 101.65 / 706.64 |
| `POST /api/v1/zones/travel` | 18.70 / 5.47 | 54.79 / 10.07 | 669.89 / 81.19 | 805.29 / 979.99 |
| `POST /api/v1/exploration/start` | 78.73 / 18.78 | 183.73 / 34.66 | 798.08 / 233.58 | 915.81 / 2,818.90 |
| `POST /api/v1/combat/start` | 46.68 / 14.51 | 95.98 / 28.41 | 552.22 / 258.70 | 1,708.81 / 3,130.29 |
<!-- end -->

### Where the Rattle server is slower

With 1,000 players it gets through more than twice as many requests as the original and refuses none. But a typical
answer takes longer: half of the answers need more than half a second, and half of the original's need less than a quarter.
The original returns an error for about 11% of requests in memory and 15% on disk. Of all its responses,
5.75% take over six seconds in memory and 5.15% on disk.

The p95 is lower on the Rattle server for only five of the ten routes with the data on disk, and in memory only for
`GET /player`. Exploration needs 2.8 seconds there and about one on the original, whose refusals count too.
PostgreSQL works longer for each request of the Rattle server, 4.6 ms against 3.1 and 3.4. Together with the server's own time
that is still less than half of what the original needs.

We think that the reason is the single queue in which all requests to the Rattle server wait, so that a short one waits
behind long ones. No measurement here tests that. With 100 players or fewer the typical answer of the Rattle server is the
quicker one, too. Saving a setting on disk is the exception in the p95: 4.1 against 3.8 ms with one player and 62 against 45 ms
with 100.

### Repeat the comparison

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm --server ./server \
  --server-env CONNECTIONS=16384 --storage disk --output compare-disk bench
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
  while doesn't wait for that. One player goes first because the original starts its workers on the first trip.
  These preliminary players wait 500 ms before retrying a 5xx, with at most 60 attempts per request.

With `--storage memory`, the default, PostgreSQL keeps its data in tmpfs. With `--storage disk`
they lie in an unnamed volume on Docker's disk. `fsync`, `synchronous_commit` and
`full_page_writes` are on in both cases, so on disk a commit waits until its log has reached
the disk. The launcher reads the file system and the settings back from the running database.
It stops if the data are in the wrong place.

Both servers use their default thread settings. The original gets the database options `connection_limit=20`
and `pool_timeout=15` from its deployment guide. Its main thread and up to four workers each have a separate pool.
The lab allows 200 PostgreSQL connections. Change server settings with `--original-env NAME=VALUE` and
`--server-env NAME=VALUE`. The original sends travel and exploration requests to its workers. It returns 503
if all workers are busy and 64 requests are already waiting, or if a request spends two seconds in the queue.
`--original-env ACTIVITY_WORKER_MODE=off` does that work on the main thread, as in the
[earlier results](#earlier-results-of-the-original). Leave `RANKING_SECONDS` of the Rattle server
unset. The 0 for replays calculates every ranking again.

### When a server breaks down

That is a result too. Its file then says why in `broken` and holds what is known. This happens when the server

* exits or isn't ready within 30 seconds,
* cannot open a required live connection or has lost one when the client checks,
* fails a profile greeting or cannot finish the preliminary sequence after any allowed retries,
* or answers none of the measured requests with 200.

The lab skips larger groups for that server and continues with the other one. The command still exits with 0.
With `--people`, each thread checks its live connections before the profile greetings. Later losses count as
`Dropped`, even during warm-up. Without pauses the client checks live connections just before timing.

On a lab error the command exits with 2. The output may contain only part of the results.
The [checker](#files) detects missing planned results. It cannot tell how the command exited.

## What makes the comparison fair

### The system under the servers

Both servers run in containers from the same base image, Ubuntu with glibc. The [recipe](../Dockerfile.hosted) of
the original's image names it by its digest, and the launcher takes it from there for the candidate. Before the first
trial it checks that the original's image begins with the same layers. `--original-image` and `--server-image` choose
other images, and the tables name them. The original's deployment guide specifies Node 20 on
[Render](https://render.com/docs/native-runtimes).

The recordings of the original come from Alpine with the C library musl. In the
[Ubuntu replay](../verification/README.md#in-the-image-for-speed-tests) the original matched 2,729 of 2,749 steps
in the 57 suites then recorded. Of the 20 differences, 19 involved concurrent work and one was a later read.

The table compares both images with 500 people. On Alpine (`pocketrealm-reference`) the original ran alone
and only at this step.

<!-- timings images people/whole-1 people/whole-2 people/alpine-1 people/alpine-2 -->
| Image | Run | Wanted/s | Answered/s | Answered | p50 ms | p95 ms | p99 ms | Late | Dropped | Client delay ms | Server CPU | Redis CPU | PostgreSQL CPU | Client CPU | Server MiB | Redis MiB | PostgreSQL MiB | Client MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `pocketrealm-hosted:49b2bb4e` | 1 | 137.9 | 137.9 | 100.00% | 4.7 | 54.1 | 72.9 | 0 | 0 | 1.8 | 139% | 2% | 37% | 12% | 893 | 4 | 246 | 259 |
| `pocketrealm-hosted:49b2bb4e` | 2 | 137.9 | 137.9 | 100.00% | 4.7 | 54.7 | 71.0 | 0 | 0 | 1.8 | 139% | 2% | 36% | 12% | 912 | 4 | 254 | 346 |
| `pocketrealm-reference:49b2bb4e` | 1 | 137.9 | 124.2 | 90.24% | 29.7 | 2,128.4 | 2,355.7 | 19 | 0 | 2.1 | 803% | 2% | 39% | 15% | 900 | 4 | 291 | 324 |
| `pocketrealm-reference:49b2bb4e` | 2 | 137.9 | 130.2 | 94.63% | 28.4 | 2,111.3 | 2,307.3 | 20 | 0 | 2.1 | 788% | 2% | 42% | 15% | 928 | 4 | 290 | 343 |

* `pocketrealm-reference:49b2bb4e` in run 1: 807 × 503:ACTIVITY_BUSY
* `pocketrealm-reference:49b2bb4e` in run 2: 444 × 503:ACTIVITY_BUSY
<!-- end -->

The images use different builds of Node and Prisma's query engine as well as different C libraries.
The measurements do not isolate the cause of the slowdown on Alpine.
`--original-image pocketrealm-reference:49b2bb4e` runs the original on Alpine again.

`--cpus N` and `--memory MIB` limit only the server. PostgreSQL, Redis and the client keep the whole machine.
The two smaller tests use 0.5 CPU with 512 MiB and 1 CPU with 2,048 MiB.
For current hosting options, see [Render's plans](https://render.com/pricing). The requests stay on the machine.
The times exclude network delays over the internet and the cost of TLS.

### Redis, CPU time and memory

The original uses Redis for rankings, some rate limits, fights in progress and pending loot. Its global request
limit runs in memory. Socket.IO uses Redis for broadcasts if its adapter connects. The Rattle server runs without
Redis. It keeps its data in memory and in PostgreSQL. The lab counts new Redis connections during each trial.
Without pauses it adds Redis CPU time and memory to the server's totals if the count rose.

`use` records CPU time during measurement and memory just afterwards for the server, Redis, PostgreSQL
and the client. The lab reads anonymous memory from each container's
`anon` counter. This excludes cached files and PostgreSQL's shared buffers. `redis` is `null` for a
server that didn't connect to it. The comparison without pauses shows the following columns.

| Column | Meaning |
| --- | --- |
| CPU ms/request | CPU time of the server, and of Redis if the server uses it |
| PostgreSQL ms/request | CPU time of PostgreSQL. A server without Redis may leave more work to it, so compare the sum of both columns too. |
| Memory MiB | Memory of the server, and of Redis if the server uses it, in the trial with the most |
| Client CPU | This is the client container's CPU time as a share of elapsed time across all trials. |

A busy client can hide a faster server. A warning below the table means the sending thread used at least 80%
of one processor in at least one trial.

### What still differs

* The original runs its periodic jobs. Within a trial it saves its response times and counts its live connections
  once a minute. `standstill`, the Rattle server's program for the lab, runs none. The real one looks
  for due rounds of bosses, expeditions and roulette every second. Every minute it saves its response times and looks
  for weekly prizes and new world events, and every hour and every day it deletes old rows. `standstill` records its response times
  too but doesn't save them. These runs do not measure the cost of those jobs separately.
* Both servers draw their random numbers per request from [the same generator](../determinism.cjs).
  The original's worker threads don't know the request. Each of them draws a sequence of its own, so a
  journey or an exploration can end differently.
* Game time stays fixed. Elapsed time still advances, so request deadlines and the Rattle server's limit
  on new live connections still apply.

## Workload

Every actor has a separate registered-account fixture, signed JWT, IP and turn bank.
The actor starts at level 20 in Forest Edge. A warm-up player read validates the token
and returned player ID. Timing starts after the build, data setup, live connection setup and warm-up.
It includes the time to open any new HTTP connections during the measurement.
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
* Machine: AMD Ryzen 7 5700X3D 8-Core Processor, 16 logical processors, 63 GiB of memory
* A server gets 0.5 processors and 512 MiB. PostgreSQL keeps its data on disk.
* Original: commit `49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31`, image `pocketrealm-hosted:49b2bb4e`. Settings that differ from its defaults: `NODE_ENV=production`, `LOG_LEVEL=error`, `DATABASE_URL=postgresql://postgres@127.0.0.1:5432/pocketrealm_parity?connection_limit=20&pool_timeout=15`
* Candidate: program `standstill`, sha256 `d1bae872cd14da6d8aa67cd3dc720d6225a8e8433efb79fac84a3b8049b0d79c`, image `swift:6.2-noble@sha256:27e5cc21c07d96c69772d5ac5051c96fbb5c0ea4732ffcc598f173d8a29e4670`. Settings that differ from its defaults: `CONNECTIONS=16384`

Everybody clicks every 5 s on average. 60 s count, after 10 s of warm-up. A request without an answer fails after 10 s. 100% CPU is one processor.

**Original**

| People | Run | Turn | Wanted/s | Answered/s | Answered | p50 ms | p95 ms | p99 ms | Late | Dropped | Client delay ms | Server CPU | Redis CPU | PostgreSQL CPU | Client CPU | Server MiB | Redis MiB | PostgreSQL MiB | Client MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 50 | 1 | 1 | 13.9 | 13.9 | 100.00% | 6.0 | 66.8 | 109.4 | 0 | 0 | 2.0 | 14% | 0% | 4% | 2% | 144 | 4 | 165 | 143 |
| 50 | 2 | 2 | 13.9 | 13.9 | 100.00% | 5.8 | 63.8 | 112.1 | 0 | 0 | 2.1 | 14% | 0% | 3% | 2% | 137 | 4 | 163 | 186 |
| 100 | 1 | 2 | 27.6 | 27.6 | 100.00% | 6.3 | 108.1 | 203.8 | 0 | 0 | 2.0 | 26% | 1% | 7% | 4% | 142 | 4 | 169 | 234 |
| 100 | 2 | 1 | 27.6 | 27.6 | 100.00% | 6.4 | 110.1 | 268.8 | 0 | 0 | 1.9 | 26% | 1% | 7% | 3% | 145 | 4 | 167 | 208 |
| 200 | 1 | 1 | 55.2 | 53.6 | 97.04% | 47.7 | 2,001.9 | 2,101.6 | 1 | 0 | 1.9 | 50% | 1% | 13% | 6% | 148 | 4 | 179 | 286 |
| 200 | 2 | 2 | 55.2 | 54.8 | 98.82% | 47.0 | 1,718.6 | 2,058.2 | 0 | 0 | 1.8 | 50% | 1% | 13% | 6% | 143 | 4 | 179 | 290 |
| 400 | 1 | 2 | 110.2 | 69.0 | 62.96% | 56.5 | 2,079.4 | 2,202.1 | 13 | 0 | 1.8 | 50% | 1% | 11% | 8% | 167 | 4 | 179 | 312 |
| 400 | 2 | 1 | 110.2 | 68.2 | 62.10% | 55.7 | 2,082.0 | 2,195.5 | 15 | 0 | 1.8 | 50% | 1% | 11% | 9% | 168 | 4 | 178 | 258 |
| 800 | 1 | 1 | 221.4 | 93.0 | 41.20% | 2,190.7 | 22,496.3 | – | 4,272 | 0 | 2.0 | 50% | 1% | 10% | 17% | 186 | 4 | 177 | 476 |
| 800 | 2 | 2 | 221.4 | 91.0 | 40.81% | 2,346.7 | 24,946.3 | – | 4,438 | 0 | 2.2 | 50% | 1% | 10% | 17% | 182 | 4 | 183 | 430 |
| 1,200 | 1 | 2 | 331.1 | 88.9 | 26.34% | 10,001.9 | – | – | 11,358 | 0 | 2.6 | 50% | 1% | 11% | 23% | 199 | 4 | 181 | 663 |
| 1,200 | 2 | 1 | 331.1 | 91.6 | 26.85% | 10,001.9 | – | – | 11,342 | 0 | 2.8 | 50% | 1% | 11% | 23% | 202 | 4 | 183 | 639 |

* 200 people in run 1: 98 × 503:ACTIVITY_BUSY
* 200 people in run 2: 39 × 503:ACTIVITY_BUSY
* 400 people in run 1: 2,448 × 503:ACTIVITY_BUSY
* 400 people in run 2: 2,505 × 503:ACTIVITY_BUSY
* 800 people in run 1: 2,419 × TimeoutError, 4,909 × 503:ACTIVITY_BUSY, 43 × TypeError:UND_ERR_CONNECT_TIMEOUT, 80 × TypeError:ECONNRESET, 357 × unsent, 2 × 400:ALREADY_IN_ZONE
* 800 people in run 2: 2,454 × TimeoutError, 4,824 × 503:ACTIVITY_BUSY, 453 × unsent, 79 × TypeError:ECONNRESET, 52 × TypeError:UND_ERR_CONNECT_TIMEOUT
* 1,200 people in run 1: 7,685 × TimeoutError, 3,374 × 503:ACTIVITY_BUSY, 3,274 × unsent, 194 × TypeError:UND_ERR_CONNECT_TIMEOUT, 107 × TypeError:ECONNRESET
* 1,200 people in run 2: 7,760 × TimeoutError, 3,067 × unsent, 3,449 × 503:ACTIVITY_BUSY, 214 × TypeError:UND_ERR_CONNECT_TIMEOUT, 43 × TypeError:ECONNRESET

The highest step with p95 below 500 ms and at least 99.9% of the requests answered in every run: **100 people**.

**Candidate**

| People | Run | Turn | Wanted/s | Answered/s | Answered | p50 ms | p95 ms | p99 ms | Late | Dropped | Client delay ms | Server CPU | Redis CPU | PostgreSQL CPU | Client CPU | Server MiB | Redis MiB | PostgreSQL MiB | Client MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 50 | 1 | 2 | 13.9 | 13.9 | 100.00% | 3.5 | 17.9 | 21.8 | 0 | 0 | 2.1 | 2% | none | 3% | 2% | 11 | none | 66 | 187 |
| 50 | 2 | 1 | 13.9 | 13.9 | 100.00% | 3.5 | 17.3 | 22.1 | 0 | 0 | 1.9 | 2% | none | 3% | 2% | 11 | none | 66 | 166 |
| 100 | 1 | 1 | 27.6 | 27.6 | 100.00% | 3.4 | 17.5 | 21.1 | 0 | 0 | 2.0 | 3% | none | 6% | 3% | 11 | none | 67 | 240 |
| 100 | 2 | 2 | 27.6 | 27.6 | 100.00% | 3.4 | 16.9 | 20.8 | 0 | 0 | 1.9 | 3% | none | 6% | 3% | 11 | none | 68 | 230 |
| 200 | 1 | 2 | 55.2 | 55.2 | 100.00% | 3.2 | 17.2 | 21.0 | 0 | 0 | 1.9 | 6% | none | 11% | 5% | 12 | none | 68 | 299 |
| 200 | 2 | 1 | 55.2 | 55.2 | 100.00% | 3.2 | 16.9 | 21.2 | 0 | 0 | 1.9 | 6% | none | 11% | 4% | 12 | none | 68 | 287 |
| 400 | 1 | 1 | 110.2 | 110.2 | 100.00% | 3.1 | 17.1 | 20.7 | 0 | 0 | 1.9 | 12% | none | 23% | 7% | 14 | none | 70 | 306 |
| 400 | 2 | 2 | 110.2 | 110.2 | 100.00% | 3.2 | 17.2 | 21.0 | 0 | 0 | 1.8 | 12% | none | 23% | 8% | 14 | none | 70 | 322 |
| 800 | 1 | 2 | 221.4 | 221.4 | 100.00% | 3.4 | 18.4 | 22.0 | 0 | 0 | 1.9 | 24% | none | 54% | 15% | 15 | none | 71 | 476 |
| 800 | 2 | 1 | 221.4 | 221.4 | 100.00% | 3.4 | 18.3 | 22.0 | 0 | 0 | 1.8 | 24% | none | 53% | 15% | 15 | none | 71 | 459 |
| 1,200 | 1 | 1 | 331.1 | 331.1 | 100.00% | 3.8 | 23.4 | 54.5 | 0 | 0 | 1.9 | 38% | none | 92% | 23% | 18 | none | 71 | 698 |
| 1,200 | 2 | 2 | 331.1 | 331.1 | 100.00% | 3.8 | 22.1 | 41.4 | 0 | 0 | 1.9 | 38% | none | 91% | 23% | 18 | none | 71 | 631 |

The highest step with p95 below 500 ms and at least 99.9% of the requests answered in every run: **1,200 people**. No higher step was measured, so it may bear more.
<!-- end -->

### 1 processor and 2,048 MiB

<!-- timings people people/one-1 people/one-2 -->
* Machine: AMD Ryzen 7 5700X3D 8-Core Processor, 16 logical processors, 63 GiB of memory
* A server gets 1 processor and 2,048 MiB. PostgreSQL keeps its data on disk.
* Original: commit `49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31`, image `pocketrealm-hosted:49b2bb4e`. Settings that differ from its defaults: `NODE_ENV=production`, `LOG_LEVEL=error`, `DATABASE_URL=postgresql://postgres@127.0.0.1:5432/pocketrealm_parity?connection_limit=20&pool_timeout=15`
* Candidate: program `standstill`, sha256 `d1bae872cd14da6d8aa67cd3dc720d6225a8e8433efb79fac84a3b8049b0d79c`, image `swift:6.2-noble@sha256:27e5cc21c07d96c69772d5ac5051c96fbb5c0ea4732ffcc598f173d8a29e4670`. Settings that differ from its defaults: `CONNECTIONS=16384`

Everybody clicks every 5 s on average. 60 s count, after 10 s of warm-up. A request without an answer fails after 10 s. 100% CPU is one processor.

**Original**

| People | Run | Turn | Wanted/s | Answered/s | Answered | p50 ms | p95 ms | p99 ms | Late | Dropped | Client delay ms | Server CPU | Redis CPU | PostgreSQL CPU | Client CPU | Server MiB | Redis MiB | PostgreSQL MiB | Client MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 200 | 1 | 1 | 55.2 | 55.2 | 100.00% | 5.0 | 66.7 | 113.0 | 0 | 0 | 1.8 | 47% | 1% | 13% | 5% | 285 | 4 | 174 | 233 |
| 200 | 2 | 2 | 55.2 | 55.2 | 100.00% | 5.1 | 67.5 | 119.1 | 0 | 0 | 1.9 | 47% | 1% | 13% | 5% | 295 | 4 | 174 | 290 |
| 400 | 1 | 2 | 110.2 | 110.3 | 100.00% | 7.6 | 437.5 | 878.3 | 0 | 0 | 1.9 | 92% | 1% | 26% | 9% | 294 | 4 | 182 | 277 |
| 400 | 2 | 1 | 110.2 | 110.3 | 100.00% | 7.4 | 495.1 | 912.6 | 0 | 0 | 1.8 | 92% | 1% | 26% | 9% | 295 | 4 | 182 | 305 |
| 800 | 1 | 1 | 221.4 | 146.5 | 66.44% | 9.5 | 2,010.2 | 2,066.8 | 4 | 0 | 1.9 | 100% | 2% | 26% | 17% | 308 | 4 | 182 | 437 |
| 800 | 2 | 2 | 221.4 | 146.8 | 66.52% | 9.6 | 2,012.1 | 2,065.9 | 4 | 0 | 1.9 | 100% | 2% | 26% | 18% | 304 | 4 | 188 | 477 |
| 1,200 | 1 | 2 | 331.1 | 171.6 | 51.17% | 26.0 | 2,057.1 | 7,711.5 | 368 | 0 | 1.9 | 100% | 1% | 24% | 26% | 364 | 4 | 182 | 651 |
| 1,200 | 2 | 1 | 331.1 | 149.1 | 44.75% | 347.3 | 11,837.3 | 31,086.4 | 1,437 | 0 | 1.9 | 100% | 1% | 24% | 27% | 383 | 4 | 180 | 676 |
| 1,600 | 1 | 1 | 441.9 | 152.4 | 34.39% | 2,682.2 | – | – | 7,151 | 0 | 2.0 | 100% | 1% | 19% | 32% | 555 | 4 | 173 | 718 |
| 1,600 | 2 | 2 | 441.9 | 152.8 | 34.66% | 2,694.5 | – | – | 7,272 | 0 | 2.0 | 100% | 1% | 19% | 32% | 535 | 4 | 180 | 729 |
| 2,400 | 1 | 2 | 665.3 | 130.5 | 19.07% | 10,002.2 | – | – | 22,658 | 0 | 2.7 | 100% | 1% | 19% | 46% | 647 | 4 | 177 | 1,138 |
| 2,400 | 2 | 1 | 665.3 | 121.9 | 16.96% | 10,002.1 | – | – | 22,525 | 0 | 2.6 | 100% | 1% | 19% | 45% | 697 | 4 | 176 | 1,123 |

* 800 people in run 1: 4,458 × 503:ACTIVITY_BUSY
* 800 people in run 2: 4,447 × 503:ACTIVITY_BUSY
* 1,200 people in run 1: 9,682 × 503:ACTIVITY_BUSY, 19 × TimeoutError
* 1,200 people in run 2: 10,565 × 503:ACTIVITY_BUSY, 412 × TimeoutError
* 1,600 people in run 1: 3,343 × TimeoutError, 3,390 × unsent, 10,662 × 503:ACTIVITY_BUSY
* 1,600 people in run 2: 3,266 × TimeoutError, 3,287 × unsent, 10,771 × 503:ACTIVITY_BUSY
* 2,400 people in run 1: 14,748 × TimeoutError, 8,788 × unsent, 8,331 × 503:ACTIVITY_BUSY, 317 × TypeError:ECONNRESET, 119 × TypeError:UND_ERR_CONNECT_TIMEOUT
* 2,400 people in run 2: 15,492 × TimeoutError, 8,894 × unsent, 8,380 × 503:ACTIVITY_BUSY, 117 × TypeError:UND_ERR_CONNECT_TIMEOUT, 264 × TypeError:ECONNRESET

The highest step with p95 below 500 ms and at least 99.9% of the requests answered in every run: **400 people**.

**Candidate**

| People | Run | Turn | Wanted/s | Answered/s | Answered | p50 ms | p95 ms | p99 ms | Late | Dropped | Client delay ms | Server CPU | Redis CPU | PostgreSQL CPU | Client CPU | Server MiB | Redis MiB | PostgreSQL MiB | Client MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 200 | 1 | 2 | 55.2 | 55.2 | 100.00% | 3.2 | 17.0 | 20.4 | 0 | 0 | 1.9 | 6% | none | 11% | 4% | 12 | none | 68 | 315 |
| 200 | 2 | 1 | 55.2 | 55.2 | 100.00% | 3.2 | 16.9 | 20.9 | 0 | 0 | 1.8 | 6% | none | 11% | 4% | 12 | none | 68 | 244 |
| 400 | 1 | 1 | 110.2 | 110.2 | 100.00% | 3.2 | 17.0 | 20.5 | 0 | 0 | 1.9 | 12% | none | 23% | 8% | 13 | none | 70 | 286 |
| 400 | 2 | 2 | 110.2 | 110.2 | 100.00% | 3.2 | 17.0 | 20.4 | 0 | 0 | 1.8 | 12% | none | 23% | 8% | 13 | none | 70 | 324 |
| 800 | 1 | 2 | 221.4 | 221.4 | 100.00% | 3.4 | 18.7 | 22.7 | 0 | 0 | 1.8 | 25% | none | 54% | 15% | 15 | none | 70 | 473 |
| 800 | 2 | 1 | 221.4 | 221.4 | 100.00% | 3.4 | 18.8 | 22.9 | 0 | 0 | 1.8 | 25% | none | 55% | 15% | 15 | none | 70 | 515 |
| 1,200 | 1 | 1 | 331.1 | 331.1 | 100.00% | 3.6 | 20.1 | 24.5 | 0 | 0 | 1.9 | 38% | none | 90% | 24% | 18 | none | 71 | 695 |
| 1,200 | 2 | 2 | 331.1 | 331.1 | 100.00% | 3.6 | 20.0 | 24.2 | 0 | 0 | 1.8 | 38% | none | 90% | 23% | 18 | none | 71 | 641 |
| 1,600 | 1 | 2 | 441.9 | 441.9 | 100.00% | 3.0 | 17.6 | 21.8 | 0 | 0 | 1.9 | 51% | none | 93% | 31% | 21 | none | 71 | 779 |
| 1,600 | 2 | 1 | 441.9 | 441.9 | 100.00% | 3.1 | 17.6 | 21.9 | 0 | 0 | 1.9 | 51% | none | 93% | 32% | 24 | none | 71 | 864 |
| 2,400 | 1 | 1 | 665.3 | 666.5 | 100.00% | 3.4 | 21.7 | 44.8 | 0 | 0 | 1.9 | 81% | none | 149% | 47% | 22 | none | 71 | 1,214 |
| 2,400 | 2 | 2 | 665.3 | 665.5 | 100.00% | 3.3 | 20.5 | 38.0 | 0 | 0 | 1.9 | 80% | none | 149% | 47% | 22 | none | 71 | 1,136 |

The highest step with p95 below 500 ms and at least 99.9% of the requests answered in every run: **2,400 people**. No higher step was measured, so it may bear more.
<!-- end -->

### The whole machine

<!-- timings people people/whole-1 people/whole-2 -->
* Machine: AMD Ryzen 7 5700X3D 8-Core Processor, 16 logical processors, 63 GiB of memory
* A server gets the whole machine. PostgreSQL keeps its data on disk.
* Original: commit `49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31`, image `pocketrealm-hosted:49b2bb4e`. Settings that differ from its defaults: `NODE_ENV=production`, `LOG_LEVEL=error`, `DATABASE_URL=postgresql://postgres@127.0.0.1:5432/pocketrealm_parity?connection_limit=20&pool_timeout=15`
* Candidate: program `standstill`, sha256 `d1bae872cd14da6d8aa67cd3dc720d6225a8e8433efb79fac84a3b8049b0d79c`, image `swift:6.2-noble@sha256:27e5cc21c07d96c69772d5ac5051c96fbb5c0ea4732ffcc598f173d8a29e4670`. Settings that differ from its defaults: `CONNECTIONS=16384`

Everybody clicks every 5 s on average. 60 s count, after 10 s of warm-up. A request without an answer fails after 10 s. 100% CPU is one processor.

**Original**

| People | Run | Turn | Wanted/s | Answered/s | Answered | p50 ms | p95 ms | p99 ms | Late | Dropped | Client delay ms | Server CPU | Redis CPU | PostgreSQL CPU | Client CPU | Server MiB | Redis MiB | PostgreSQL MiB | Client MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 500 | 1 | 1 | 137.9 | 137.9 | 100.00% | 4.7 | 54.1 | 72.9 | 0 | 0 | 1.8 | 139% | 2% | 37% | 12% | 893 | 4 | 246 | 259 |
| 500 | 2 | 2 | 137.9 | 137.9 | 100.00% | 4.7 | 54.7 | 71.0 | 0 | 0 | 1.8 | 139% | 2% | 36% | 12% | 912 | 4 | 254 | 346 |
| 1,000 | 1 | 2 | 276.4 | 276.4 | 100.00% | 6.0 | 66.9 | 94.4 | 0 | 0 | 1.9 | 291% | 3% | 83% | 27% | 1,070 | 5 | 291 | 380 |
| 1,000 | 2 | 1 | 276.4 | 276.4 | 100.00% | 6.0 | 66.7 | 92.4 | 0 | 0 | 1.9 | 293% | 3% | 83% | 27% | 1,049 | 5 | 292 | 477 |
| 1,500 | 1 | 1 | 414.5 | 415.0 | 100.00% | 11.3 | 108.5 | 208.5 | 0 | 0 | 2.0 | 476% | 5% | 144% | 46% | 1,130 | 6 | 304 | 763 |
| 1,500 | 2 | 2 | 414.5 | 414.6 | 100.00% | 11.9 | 107.0 | 212.6 | 0 | 0 | 2.0 | 475% | 5% | 144% | 46% | 1,121 | 6 | 304 | 863 |
| 2,000 | 1 | 2 | 553.4 | 488.9 | 87.26% | 74.9 | 1,972.5 | 10,001.1 | 1,020 | 0 | 2.3 | 556% | 5% | 179% | 63% | 1,164 | 6 | 311 | 1,117 |
| 2,000 | 2 | 1 | 553.4 | 478.1 | 85.44% | 88.4 | 7,315.3 | 10,002.2 | 1,730 | 0 | 2.3 | 552% | 5% | 177% | 63% | 1,079 | 6 | 297 | 992 |
| 3,000 | 1 | 1 | 831.2 | 485.7 | 59.62% | 1,091.4 | 29,476.7 | – | 15,398 | 0 | 3.2 | 509% | 5% | 173% | 92% | 1,140 | 6 | 308 | 1,481 |
| 3,000 | 2 | 2 | 831.2 | 493.8 | 60.41% | 1,035.6 | 24,024.3 | – | 15,403 | 0 | 3.2 | 505% | 5% | 173% | 95% | 1,212 | 6 | 302 | 1,339 |

* 2,000 people in run 1: 3,828 × 503:ACTIVITY_BUSY, 356 × TimeoutError, 14 × 400:ALREADY_IN_ZONE, 18 × 403:WRONG_ZONE, 9 × TypeError:ECONNRESET, 6 × TypeError:UND_ERR_CONNECT_TIMEOUT
* 2,000 people in run 2: 3,759 × 503:ACTIVITY_BUSY, 1,024 × TimeoutError, 27 × 400:ALREADY_IN_ZONE, 13 × 403:WRONG_ZONE, 4 × TypeError:UND_ERR_CONNECT_TIMEOUT, 7 × TypeError:ECONNRESET
* 3,000 people in run 1: 10,753 × TimeoutError, 6,671 × 503:ACTIVITY_BUSY, 2,253 × unsent, 199 × TypeError:ECONNRESET, 207 × TypeError:UND_ERR_CONNECT_TIMEOUT, 4 × 403:WRONG_ZONE, 50 × 400:ALREADY_IN_ZONE
* 3,000 people in run 2: 10,489 × TimeoutError, 6,994 × 503:ACTIVITY_BUSY, 1,906 × unsent, 111 × TypeError:ECONNRESET, 38 × 400:ALREADY_IN_ZONE, 203 × TypeError:UND_ERR_CONNECT_TIMEOUT, 2 × 403:WRONG_ZONE

The highest step with p95 below 500 ms and at least 99.9% of the requests answered in every run: **1,500 people**.

**Candidate**

| People | Run | Turn | Wanted/s | Answered/s | Answered | p50 ms | p95 ms | p99 ms | Late | Dropped | Client delay ms | Server CPU | Redis CPU | PostgreSQL CPU | Client CPU | Server MiB | Redis MiB | PostgreSQL MiB | Client MiB |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 500 | 1 | 2 | 137.9 | 137.8 | 100.00% | 3.4 | 18.0 | 22.4 | 0 | 0 | 1.9 | 15% | none | 32% | 9% | 14 | none | 70 | 289 |
| 500 | 2 | 1 | 137.9 | 137.8 | 100.00% | 3.3 | 18.0 | 21.8 | 0 | 0 | 1.9 | 15% | none | 32% | 9% | 14 | none | 69 | 294 |
| 1,000 | 1 | 1 | 276.4 | 276.4 | 100.00% | 3.5 | 19.4 | 24.3 | 0 | 0 | 1.9 | 31% | none | 71% | 19% | 16 | none | 70 | 490 |
| 1,000 | 2 | 2 | 276.4 | 276.4 | 100.00% | 3.5 | 19.3 | 23.2 | 0 | 0 | 1.8 | 31% | none | 71% | 18% | 16 | none | 71 | 368 |
| 1,500 | 1 | 2 | 414.5 | 414.5 | 100.00% | 3.0 | 17.0 | 20.6 | 0 | 0 | 1.8 | 47% | none | 84% | 28% | 19 | none | 71 | 676 |
| 1,500 | 2 | 1 | 414.5 | 414.5 | 100.00% | 3.1 | 17.1 | 21.3 | 0 | 0 | 1.9 | 47% | none | 86% | 29% | 19 | none | 71 | 744 |
| 2,000 | 1 | 1 | 553.4 | 553.4 | 100.00% | 3.1 | 17.4 | 21.3 | 0 | 0 | 1.9 | 64% | none | 115% | 38% | 20 | none | 71 | 992 |
| 2,000 | 2 | 2 | 553.4 | 553.4 | 100.00% | 3.1 | 17.3 | 21.4 | 0 | 0 | 1.8 | 64% | none | 115% | 38% | 20 | none | 71 | 824 |
| 3,000 | 1 | 2 | 831.2 | 831.2 | 100.00% | 4.7 | 76.5 | 132.3 | 0 | 0 | 1.9 | 104% | none | 199% | 62% | 24 | none | 71 | 1,414 |
| 3,000 | 2 | 1 | 831.2 | 831.2 | 100.00% | 4.8 | 97.4 | 166.7 | 0 | 0 | 1.9 | 104% | none | 198% | 63% | 25 | none | 71 | 1,398 |

The highest step with p95 below 500 ms and at least 99.9% of the requests answered in every run: **3,000 people**. No higher step was measured, so it may bear more.
<!-- end -->

## Earlier results of the original

These stay here as history. They measured the original alone and in other surroundings, so don't set them
against the tables above. The original ran [on Alpine](#the-system-under-the-servers), with
`ACTIVITY_WORKER_MODE=off` and in the client's container. The database was in memory, and nothing ran
`VACUUM ANALYZE` after loading the data. Each player read the profile once to warm up. The timed sequence
reads the profile twice and travels twice. The lab authors reported that the fixed clock kept Redis allocator
threads busy after cleanup. These runs have no Redis CPU measurements.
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

This was a separate run, so the difference to the one above includes the variation between runs. Two exploration
requests returned 500. The author reported a write conflict or deadlock in both server logs. The logs were not saved.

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

The samples show the same sequence of routes. The original report gives the 20-second deadline.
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
| `run` | The client copies this random UUID to each result summary. Sample files omit it. |
| `steps` | The numbers of players, and for each the order in which the servers take turns |
| `people` or `players` | The settings of the traffic: pause, times, live connections, trials and warm-up |
| `servers` | Private runs record images, settings and the candidate's SHA-256 if tested. |
| `storage` | The file system and PostgreSQL's settings |
| `lab` | One SHA-256 over all files of the lab that a benchmark uses, the limits of the servers' machine, and the IDs of the other images |
| `client` | The processors, the memory, the kernel and Node |

The original's commit appears only if the selected source files in its image match the pinned commit.
The lab does not compare the compiled code. An external server has an empty entry.

Results go in `original`, `candidate` or `external`. For N players, `N.json` gives each recorded trial's turn,
status counts and times overall and by route. Private trials include [CPU time and memory](#redis-cpu-time-and-memory)
when the counters are available.

`N.samples.json.gz` stores each trial's workload in equal-length columns. It omits preliminary players and profile
greetings. Without pauses it records the actor and sequence position, both from zero, the route, the result code
and the elapsed microseconds `us`. The earlier results store rows.

With `--people` the samples include warm-up requests and omit the sequence position. `wanted` gives the planned
click or poll time in milliseconds from the start of measurement. `delay` measures milliseconds from then until
the client starts the request. `late` marks a click blocked by the previous one. An unsent click has code
`unsent` and `null` for both `delay` and `us`.

The [checker](../timings.py) recalculates request statistics from samples. It reads elapsed time, resource use,
thread activity and live connection counts from the reports. For each run with a plan it checks the following.

* Each server takes its planned turns until any breakdown. The checker rejects missing or unplanned results,
  results above a breakdown and summaries from another run.
* Without pauses it checks every actor, position and route in order. With `--people` it checks that all actors
  appear but does not reconstruct their schedules.

In folder mode the checker treats runs without pauses separately. It groups runs with `--people`.
Within a group, run IDs must be unique. Servers, steps, settings and lab details must match.
Consecutive runs must reverse the server order at every step.

The page check also compares plans across tables. The workload, servers, order, machine limits, group sizes,
storage and original image can vary. The [earlier results](#earlier-results-of-the-original) have no plan.
It still verifies their request sequences and statistics.

The first command prints tables for a run with a plan. The second checks the published tables, including the
earlier results. The third rewrites the marked tables.

```sh
python -B -m online.reference.timings FOLDER
python -B -m online.reference.timings --check
python -B -m online.reference.timings --write
```
