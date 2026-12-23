# World boss rounds

The first verified program disagreed with PocketRealm on **183 of 24,000 rounds**. We had specified a stamina waiver for the wrong potion. Both the failed experiment and the corrected one are reproducible. [See the failing round, the corrected comparison, service probes and timings](results/REPORT.md).

| Version | Frozen rule | First implementation | Comparison |
|---|---|---|---|
| 1 | [800bb69](https://github.com/Clar17y/PocketRealm-Rattle/commit/800bb69d931f11e50f4a6f840546e07bfa6869f4) | [4db6380](https://github.com/Clar17y/PocketRealm-Rattle/commit/4db6380b72dee62ca845ecbc0225da6d544b21fa) | [Saved failure at 25a9e39](https://github.com/Clar17y/PocketRealm-Rattle/commit/25a9e3966e220a8b4bab19d4e8efd3c3d3317ac7) |
| 2 | [32321bb](https://github.com/Clar17y/PocketRealm-Rattle/commit/32321bb71d48d0433ad4ee417da20b8761c0e82f) | [f9ea029](https://github.com/Clar17y/PocketRealm-Rattle/commit/f9ea0290ab7f90031483678d13a5c5a2b475bf3d) | Both checked versions of the corrected rule matched all 24,000 original rounds, 505 potion cases and 4,032 upper-bound cases. |

The [contract](CONTRACT.md), [formal rules](specs/Lib.antt) and [kernel](src/lib.rt) cover action descriptors, dice, buff amounts, targeting and incoming and outgoing damage steps. The [adapter](replay/src/main.rt) links the checked [actions](../actions/README.md), [damage](../damage/README.md), [support](../support/README.md) and [threat](../threat/README.md) libraries. The order and composition of the phases are tested by replay. Parties have one to eight participants, one slot each, a fixed hit probability and no starting participant effects. Arbitrary battles, service writes and persistence remain open. See Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Follow the [root setup](../README.md) for the pinned compiler, game, Bazel, Node 24.24.0 and Python 3.11 or later. The benchmark also needs rustc.

```sh
bash scripts/verify-boss.sh
python3 -B boss/reproduce_v1.py
bash scripts/benchmark-boss.sh
python3 -B boss/results/check.py ordered/boss --verify-sources
```

Verification regenerates [three grids](grids.sha256) and the [service results](results/routes.json), checks the Python model including its reproduction of the v1 output hash, tests both v2 programs and challenges the specification with fourteen faults. The optional second command uses full Git history to compile the actual v1 source under a temporary Bazel label. It succeeds only when the recorded disagreement recurs. Use `--history PATH` if your Git checkout is separate from the Linux build tree. Benchmarking measures the original round grid only.

For an offline check of the saved measurements and key examples use `python3 -B boss/results/check.py`. For the archived samples, add `--verify-sources` at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/8afc83998493934637d9dc92f5a96a9cf0899a9b). The shared damage library later gained a helper for the [full battle proof](../battle/README.md).
