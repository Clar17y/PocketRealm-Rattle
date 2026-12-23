# Threat and taunt lifetime

The boss resolver chooses different players in round two depending on whether the caller carries the whole threat table or restores just the scores. A second taunt before expiry can leave 500 threat behind even with the whole table. See the [four-round traces, storage questions and measurements](results/REPORT.md).

The [contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) came first at `13c1926`. The kernel author worked without the expected replay files. The [first verified version](src/lib.rt) followed at `150b59b`. Commit `9404a54` combined equivalent guards without changing the rules.

## Proof boundary

* One entry keeps its identifier and starts at zero. Updates affect the first matching position. Two [slice invariants](proofs/Invariants.antt) cover first-match and earliest-greatest selection for arbitrary lengths. A zero result means no eligible position.
* One action and one tick use exact integer half units. Each starting value fits an unsigned 32-bit field. A widened score separates live taunters from other live players. Death excludes a row from targeting, without freezing its timer.
* The [adapter](replay/src/main.rt) converts three live-set flags per row, merges duplicates by ID, applies one update and a tick, looks up targets and projects the output. These orchestration steps and equivalence to the original TypeScript are checked by replay. The independent [model](model.py) orders live candidates by a tuple of taunt, threat and position.

The [boss fixture](boss.mjs) invokes the pinned resolver with fresh, fully provisioned participants each time. Only the threat state carries across rounds. It models two ways of passing the state onward. No live service, database, template loadout or actual player is involved. The proof excludes storage, round routing, arbitrary fractional values beyond half units and other combat phases. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Follow the [root setup](../README.md) with both pinned checkouts, existing Rattle compiler, Bazel, Node 24.24.0 and Python 3.11 or later. Use rustc for the benchmark.

```sh
bash scripts/verify-threat.sh
bash scripts/benchmark-threat.sh
python3 -B threat/results/check.py ordered/threat --verify-sources
```

The verification script checks the two contract hashes, regenerates the [grids](grids.sha256) and summaries, runs both checked test and O3 targets, compares every result byte and verifies the twelve deliberate proof failures. Diagnostic logs stay under `ordered/threat/controls/`. The benchmark covers four-entry tables only. To audit the recorded timing tables and summary data without building, run `python3 -B threat/results/check.py`. Add `--verify-sources` in the measured revision to compare the timed source files.
