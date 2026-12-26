# Test the online backend

This is the first integration check for running PocketRealm with PostgreSQL 16
and Redis 7. It uses the original relational schema, two synthetic players and
three small native Rattle programs. The playable game continues to use its
existing saves.

## Run on Linux or WSL 2

Use the [pinned compiler and original checkout](../README.md#reproduce-from-source)
in `deps/rattle` and `game`. You need Python 3.11 or later, Git, Bazel and a
local Docker engine with `postgres:16-alpine` and `redis:7-alpine` already
available. Run this command from the Rattle project root.

```sh
bash scripts/verify-online.sh
```

The command runs the Python and native tests, checks that each executable matches
its compiler verdict and has no outstanding axioms, then runs the service tests.
After a verified build, repeat just the service tests with
`python3 -B -m online.lab`.

The lab uses a local Docker socket or named pipe. Leave `DOCKER_HOST` unset.
It creates two private containers with networking disabled and in-memory data
directories. It publishes no database ports, mounts no host files and reads no
game credentials. It removes its own containers on success and on handled
failures. The HTTP and test fixture listeners use temporary loopback ports.
Nothing is deployed.

## What runs

| Component | Responsibility | Checks |
| --- | --- | --- |
| [PostgreSQL](postgres/README.md) | Apply all 107 original migrations from pinned Git objects | 87 tables, two enums, selected constraints and indexes. Refuse the wrong database, a second initialization and catalog drift. |
| [Turn service](turns/CONTRACT.md) | Rattle reads a version, plans a spend or refund, and handles the result of a [conditional update](postgres/turn_bank.sql) | Race two requests for seven turns against nine, then seven and two. Test rollback, independent players, three conflicts and a lost acknowledgement. |
| [Login lockouts](redis/README.md) | Rattle issues a counter operation for an account and applies the checked lockout rule. Redis sets the first expiry atomically. | Concurrent failures, the fifth failure, a fresh client, expiration, clear, malformed counters and an unavailable Redis server. |
| [Health checks](health/CONTRACT.md) | A native HTTP listener serves `/health/live`, `/health/ready` and `/health` | Pause either or both containers. Overlap slow probes and drain the service during a request. Check status, response body, recovery and dependency call counts. |

## Where the comparison stops

Rattle owns the service decisions. The [lab](lab.py) supplies test adapters using
`psql` and `redis-cli` inside the disposable containers. Those programs start new
processes and the fixtures deliberately introduce delays. These timings cannot
measure production throughput. The [contract](CONTRACT.md) separates proved
decisions from the behavior exercised with live services.

The next integration step is to implement the same storage and dependency
interfaces with reviewed, pooled native clients and checked TLS, then connect
them to the game server. The lab neither migrates player data nor provides
public sign-in. An uncertain write still requires reconciliation by the caller.
