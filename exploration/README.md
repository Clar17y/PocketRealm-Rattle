# Exploration, travel and discovery previews

For the same 100-turn request, the pinned preview can report a 9.52% exit chance while the simulator gets inputs that imply 86.74%, or even zero when no neighbor is undiscovered. The [report](results/REPORT.md) traces the difference to the route arguments. It also shows how skipping a discovery draw can shift the next turn into an ambush.

The [contract](CONTRACT.md) and [formal rules](specs/Lib.antt) at `ef90a42` preceded the [kernel](src/lib.rt) at `318a101`. The kernel author received no replay answers. Total numerical functions check turn validation, the rates, scaling above 50%, the six outcomes in a turn, draw use, remaining discovery flags, the travel decision, expected counts and the probability steps. A separate native path calls the standard power implementation. Its model does not guarantee V8 compatibility. [Seventeen probability fields](results/native.json) differed on that path.

The [adapter](replay/src/main.rt) traverses a flat tape with the returned cursor increment. The [fixture](reference.mjs) checks the complete ordered event list by requiring strictly increasing turn and event positions, then encoding each turn as a six-bit mask. The [service probe](routes.mjs) calls both original handlers with synthetic dependencies. It stops before downstream processing. This leaves decoding, wiring, traversal, storage, rewards, and actual exit eligibility outside the proof. See Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, compiler, Bazel, Node 24.24.0 and Python 3.11 or later. Timing also requires rustc.

```sh
bash scripts/verify-exploration.sh
bash scripts/benchmark-exploration.sh
python3 -B exploration/results/check.py ordered/exploration --verify-sources
```

The first command checks the frozen hashes, mock routes, [five grids](grids.sha256), independent model, tests, checked links, two complete replay sets, two native power outputs and fourteen deliberate faults. Success means it reproduced the documented native differences. The benchmark covers exploration tapes only. To check the archived timings and selected counts without rebuilding, run `python3 -B exploration/results/check.py`. Add `--verify-sources` at this revision to compare the measured sources.
