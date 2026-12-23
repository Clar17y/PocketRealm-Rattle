# Complete two-fighter battles

One fighter can briefly be at −5 HP and finish the round alive at three. Clamping that intermediate value to zero reverses the winner in a two-round example. In a second battle, refreshing poison in a different position reverses the winner after four rounds. [Round traces, coverage and timings](results/REPORT.md).

The [written contract](CONTRACT.md) and [formal rules](specs/Lib.antt) were frozen at `84463a5` before the first [kernel](src/lib.rt) at `7b1f746`. Its author received no expected replay. The verified steps cover action descriptors, resource readiness, dice and hit decisions, damage inputs, stance reduction, healing, effect timers and order, signed tick arithmetic and terminal outcomes. The [battle adapter](replay/src/main.rt) links the existing [actions](../actions/README.md) and [damage](../damage/README.md) libraries.

The [game projection](game.mjs) runs the pinned `runTemplateCombat` through a knockout or the 100-round limit. We compare every round. The loop, parsing, effect bookkeeping, tape consumption and translation from log entries are replay evidence. Two fixed slots, fifteen choices, empty inventory and a 0.5 hit probability bound this experiment. Arbitrary player templates and the live game remain outside it. See the [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, compiler, Bazel, Node 24.24.0 and Python 3.11 or later. Timing also needs rustc.

```sh
bash scripts/verify-duel.sh
bash scripts/benchmark-duel.sh
python3 -B duel/results/check.py ordered/duel --verify-sources
```

Verification regenerates [both grids](grids.sha256), compares the model, tests the two checked programs, checks their O3 verdicts, compares output files and challenges sixteen faults. The benchmark uses the first grid only. Audit the saved timings and key observations without a compiler using `python3 -B duel/results/check.py`. For the archived samples, add `--verify-sources` at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/6690750d85766fb7f640c30b601c82ec086ece50). The shared damage library later gained a helper for the [full battle proof](../battle/README.md).
