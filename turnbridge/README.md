# Replacing the calculator in the original turn service

The unchanged PocketRealm turn service ran with a compiled Rattle calculator. The original calculator was absent from each replacement fixture. **All 28 calculator tests and 18 service tests passed with each implementation.** We would not put either synchronous adapter on a live request path. Both added considerable overhead, and a failed call after an accepted write could leave the caller unsure whether it had paid.

[Results and failure cases](results/REPORT.md) · [Original tests](results/vitest.json) · [Service receipts](results/comparison.json) · [Outage replay](results/outage.json) · [Timings](results/timing.json) · [Repeat](results/repeat.json)

## What runs

1. [Vitest](vitest.mjs) builds three private fixture directories from six hash-checked game files. It keeps the pinned [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts), entitlement logic, constants and both test files unchanged. The original fixture loads the TypeScript calculator. In the two replacements the same import resolves to [this adapter](turnCalculator.ts).
2. The adapter checks its [input domain](CONTRACT.md), encodes dates as signed elapsed milliseconds and sends each call to a [local process](worker/src/main.rt). It either starts a fresh process or calls the same worker repeatedly through a [Node worker thread](channel.mjs). Both paths wait synchronously. Neither falls back to TypeScript.
3. [Rattle](src/lib.rt) returns the signed credit, progress, capped balance, wait, spend decision or validity flag. The adapter validates the reply and converts it to the original number, boolean, null or error result. The service still chooses the account tier, reads its row, decides whether to retry and submits the write.

The experiment uses synthetic accounts, an in-memory store and a minimal error class. No database is opened. It does not run the rest of Express, authentication, request middleware or a production transaction. Unsupported arguments fail explicitly. In particular, elapsed intervals are bounded, cap and carry are integral and only the two game rates are supported.

## Reproduce

For a quick audit use Python 3.11 or later at the repository root. The first command works without a compiler, game checkout or test runner. The second also checks the 42 recorded inputs at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/549c15c9d78976e91a0b77c16a378d997090360a).

```sh
python3 -B turnbridge/results/check.py
python3 -B turnbridge/results/check.py --verify-sources
python3 -B turnbridge/positions.py
python3 -B -m unittest discover -s turnbridge -p test_timing.py
python3 -B -m unittest discover -s turnbridge/results
```

For a native run, follow the [Linux setup](../README.md#reproduce-from-source). Use Node 24.24.0, a separate Vitest 4.0.18 installation, the two pinned Git checkouts and the checked compiler. The fixture launcher expects the absolute path of the directory containing the `vitest` package. An existing installation works. To prepare a dedicated one from npm, use an empty directory.

```sh
deps_dir=$(mktemp -d)
npm install --prefix "$deps_dir" --no-audit --no-fund --ignore-scripts vitest@4.0.18
bash scripts/verify-turnbridge.sh "$deps_dir/node_modules"
bash scripts/benchmark-turnbridge.sh
export RATTLE_TURN_WORKER="$PWD/bazel-bin/turnbridge/worker/worker"
taskset -c 14,15 python3 -B turnbridge/positions.py --run > ordered/turnbridge/positions.json
```

[Verification](../scripts/verify-turnbridge.sh) builds the alternate and original libraries, checks deliberate faults and the O3 verdict, challenges the native protocol, runs the transport tests and compares the three deterministic reports. [Benchmarking](../scripts/benchmark-turnbridge.sh) writes two new runs under `ordered/turnbridge/`. The measured CPU affinity was 14,15. Set `TURNBRIDGE_CPUS` to an available pair on other machines. Change the explicit CPU pair on the last command as well. The [longer trial](positions.py) uses the same driver and 64 timed suites in each process. New timings need not reproduce these medians.

The [contract and formal definitions](specs/Lib.antt) preceded implementation in [86364d1](https://github.com/Clar17y/PocketRealm-Rattle/commit/86364d17fb62b16168312f34fe10f9e9d4461a21). The first worker is in [f96d83f](https://github.com/Clar17y/PocketRealm-Rattle/commit/f96d83f56171b2aa5ff369a9a447181cc261754e). The [complete result](results/REPORT.md) records the changes and limits of the proof.
