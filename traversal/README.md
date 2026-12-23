# Checked exploration and travel sequences

On one recorded stream, exploring 200 turns in one call found an ambush and a site on turn 102. Restarting at the halfway point produced a second exit and event on turn 101 instead. Preserving the draw cursor **and** both discovery flags gave the original result. [Read the experiment and timings](results/REPORT.md).

The [contract](CONTRACT.md) and [formal model](specs/Lib.antt) were frozen at `d8641c0`. The [initial version](https://github.com/Clar17y/PocketRealm-Rattle/tree/e64a48dc056c864968e1af6ed84cc851712b2579/traversal) counted draws as the recursive calls returned. The [current implementation](src/lib.rt) passes the accumulated count forward under the same rule. The earlier [exploration study](../exploration/README.md) verified the individual step. This library proves the entire ordered output slice, exact draw count and ending flags. Its [termination measure](proofs/Invariants.antt) decreases by one output position per call.

Use `simulate` for a new exploration and `resume` for a continuation with resolved rates, the remaining draw slice and saved flags. Reserve six draw values per remaining turn, even when fewer will be consumed. `travel` requires exactly one draw per requested travel turn. The [replay adapter](replay/src/main.rt) exercises all three functions. This project does not alter a live game session.

## Reproduction

Use the [pinned Linux setup](../README.md), Node 24.24.0, Python 3.11 or later, the existing Rattle compiler and Bazel. Timings require rustc.

```sh
bash scripts/verify-traversal.sh
bash scripts/benchmark-traversal.sh
python3 -B traversal/results/check.py ordered/traversal --verify-sources
```

The verification script regenerates the original fixtures and a [split-call grid](grids.sha256), checks the [independent model](model.py), tests three implementations, compares checked whole-program O3 results and challenges arithmetic, cursor, flag and buffer errors. The benchmark compares the original game, Rust, the earlier step driver and the full traversal. A second panel includes both versions of the full proof.

Run `python3 -B traversal/results/check.py` to audit the saved counts and tables offline. To compare the archived samples with the files used for measurement, run the reader with `--verify-sources` at [the study revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/ac6bfd6acea1a143da3df3b5e07dd2bb8387c5ad). The shared [mutation helper](../measure/mutations.py) has since changed. See [Rattle's trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
