# A complete numerical world boss round

A one-point change in a patient’s starting HP can decide whether their healer dies. At one precise threshold, party order breaks the tie. See the [examples, proof coverage and costs](results/REPORT.md).

This extends the [corrected boss study](../boss/README.md). Its stamina check for a health potion remains in force. The [written rule](CONTRACT.md) and mathematical model at `bb17ad3` preceded the first candidate at `2d5065e`. The verifier needed explicit types on four tuple bindings. [That edit](https://github.com/Clar17y/PocketRealm-Rattle/commit/fe30f13a87c01ca9759353c08f0dc2bf247ae06e) preserved all expressions. The [checked version](src/lib.rt) at `ca0e2bf` adds termination measures and revised tests.

Call `complete` with one through eight actors in threat-table order, turn, boss HP, reply code and raw reply damage. Supply exactly one output row per actor. Each actor contains a ten-field player and a four-field roll. Rolls form a separate sequence in order of actual attacks. A defending player can supply the roll for the next attacker. The ten header fields and eighteen per-player fields are specified in the [contract](CONTRACT.md).

The proof covers one bounded transition, including all output records, targeting, resource balances, half-unit threat after expiry and five callback counts. ID resolution, constructing JavaScript objects and carrying state between requests remain separate checks. The study has one slot per participant, fixed hit scores, 14 player choices and nine boss replies. See [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce

Use `python3 -B bossround/results/check.py` offline with Python 3.11 or later for the saved tables and order examples. Add `--verify-sources` at this revision to check the measured files.

For a fresh run, follow the [Linux setup](../README.md#reproduce-from-source), including the pinned game, Node 24.24.0, compiler and Bazel. Timing also needs rustc.

```sh
bash scripts/verify-bossround.sh
bash scripts/benchmark-bossround.sh
python3 -B bossround/results/check.py ordered/bossround --verify-sources
```

The verifier reproduces the [earlier cases](../boss/reference.mjs), the [party-order comparison](reference.mjs) and the [independent model](model.py). It tests all three executables, [deliberate changes](controls.py) and [malformed requests](wire.py). Timing uses only the earlier 24,000-round grid.
