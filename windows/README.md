# Rolling XP and shared boost uses

A successful combat reward can consume more than one XP Boost Scroll use. A skill that is already capped can consume the last use without earning XP, leaving the next skill unboosted. The [report](results/REPORT.md) follows the game services through both cases and measures the numerical sequence.

The [contract](CONTRACT.md) and [original specification](https://github.com/Clar17y/PocketRealm-Rattle/blob/5ac82fbf08537f1333885ba047a177dd47c516f4/windows/specs/Lib.antt) preceded the [kernel](src/lib.rt) at `93aa624`. The compiler required an explicit type for the new window tuple. [The single-line correction](https://github.com/Clar17y/PocketRealm-Rattle/commit/62e2559106384af1e7edfac1448db3fd983ccc95) kept both components unchanged. No implementation change was needed to prove the [typed rule](specs/Lib.antt).

Call `per_day` for the number of windows and `limit` for a skill category's cap. `grants` processes up to 256 ordered events across two distinct skills. It returns the two final balances and reset timestamps, the remaining shared uses and one credit record per event. The [termination measure](proofs/Invariants.antt) decreases with every event. The earlier [single-award implementation](../progression/README.md) supplies the arithmetic helpers.

## Reproduce

Use the [pinned Linux setup](../README.md), compiler, Bazel, Python 3.11 or later and Node 24.24.0. Timing also requires rustc.

```sh
bash scripts/verify-windows.sh
bash scripts/benchmark-windows.sh
python3 -B windows/results/check.py ordered/windows --verify-sources
```

The verification script checks the typed rule and regenerates the [reference](reference.mjs) using [synthetic transactions](service.mjs) and an in-memory player. It compares the [independent model](model.py) and two checked executables, and exercises [proof and input errors](controls.py). No game database or running API is involved.

Run `python3 -B windows/results/check.py` offline to audit the archived results. Add `--verify-sources` at this revision to check the measured files. Run `bash scripts/verify-progression.sh` to repeat the earlier level and award checks. Six functions in the earlier library became public without changing their bodies. Use the [historical audit](../evidence/README.md) for its archived measured source. See [Rattle's trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
