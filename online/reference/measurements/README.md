# Original API performance

These are local end-to-end observations of PocketRealm at `49b2bb4e`. They measure mixed
authenticated traffic to one server process. Each level uses a fresh process and dataset
in each of three trials. The client, API, PostgreSQL and Redis shared one Docker
loopback namespace. The machine reported an AMD Ryzen 7 5700X3D and 16 logical CPUs,
running Node 24.22.3 on WSL 2. The database was on tmpfs with PostgreSQL JIT off.
The game clock was frozen at 2026-06-17 12:00 UTC. These timings used the earlier
xorshift32 stream per request. The functional recordings now use the Rattle generator
in [`determinism.cjs`](../determinism.cjs). The timing samples have not been rerun.

The author observed PostgreSQL 16.16 and Redis 7.4.12 and found compiler jobs idle
at level boundaries and at five-second checks. The files contain no record of these observations.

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
The author saw a write conflict or deadlock in both server logs. Those logs were not saved.
No requests hit the 180-second deadline.
The profiles were run separately. Differences between them also include run-to-run variation.

## Earlier 20-second deadline

The [initial run](20s) used an earlier version of `bench.mjs` with the same HTTP sequence.
The author reports a 20-second client deadline. Those files lack the `timeoutMs` field.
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

## Repeat the experiment

From the repository root with the [reference image](../README.md) built, run the following
when other builds are idle. The optional final number selects a single player count.

```sh
python -B -m online.reference.lab --game /path/to/PocketRealm bench
python -B -m online.reference.lab --game /path/to/PocketRealm bench --live
python -B -m online.reference.lab --game /path/to/PocketRealm --output diagnostic bench --timeout-ms 20000
python -B -m online.reference.timings
python -B -m online.reference.timings online/reference/measurements/live
python -B -m online.reference.timings online/reference/measurements/20s
```

Run the same client against a fresh test deployment. For a like-for-like comparison, use the
same hardware, CPU allocation, locality, clock, random stream, worker configuration and
fixture settings. The candidate needs its own empty migrated database and dedicated Redis.
The original starts from its compiled entry point for each trial. An external process remains
running. Restarting it and testing one level at a time reduces carry-over between levels.

```sh
python -B -m online.reference.lab --network parity --output candidate bench --live 100 \
  --url http://candidate:4000 \
  --database postgresql://postgres@db:5432/pocketrealm_parity \
  --redis redis://cache:6379/0
python -B -m online.reference.timings candidate --players 100
```

Each `N.json` contains the trial durations, status counts, aggregate and per-route timings.
Each `N.samples.json.gz` holds three arrays of observations. The fields are the zero-based
actor, zero-based trace position, route, result code and elapsed microseconds. The independent
[checker](../timings.py) validates the request sequence for every actor and recomputes counts,
rates, means and percentiles. There is no retry of a failed HTTP action.
