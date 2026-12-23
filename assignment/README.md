# Every encounter role in order

At a 10% elite chance the final mob was elite. Increasing the chance to 20% on exactly the same draws made that mob ordinary. The elite moved to a different slot. The [report](results/REPORT.md) explains the six-mob example and how often this happened in the paired grid.

The [contract](CONTRACT.md) and [formal specification](specs/Lib.antt) were frozen at `218c160` before the [kernel](src/lib.rt) at `f50371c`. The [earlier proof](../roles/README.md) checked the planner and one slot given a rank. The new proof computes those ranks, the initial counts and the complete role slices from binary64 rolls.

Call `assign` with the room count, both chances, the promotion draw, an ordered slice of mob draws before the final room and a slice of draws in it. Pass two matching output slices, up to twenty positions in total. The function writes trash, elite and mini-boss as 0, 1 and 2. It returns consumption, earlier and final elite counts and the mini-boss flag. The caller still resolves room numbers and retains their identities.

## Reproduce

Use the [pinned setup](../README.md) with the Rattle compiler, Bazel, Node 24.24.0 and Python 3.11 or later. The benchmark also requires rustc.

```sh
bash scripts/verify-assignment.sh
bash scripts/benchmark-assignment.sh
python3 -B assignment/results/check.py ordered/assignment --verify-sources
```

The verification script generates the old mask and site fixtures and the [raw comparisons](reference.mjs), checks their hashes, runs an independent [set-based model](model.py), verifies two implementations, compares every role and challenges [proof faults](controls.py) and [malformed inputs](wire.py). The first two panels compare both Rattle workers on the same site projections with the original game, numeric Node and Rust. A [third panel](expanded.py) gives all four workers full roll arrays. Numeric Node ran faster than the complete Rattle implementation in that comparison.

Run `python3 -B assignment/results/check.py` for an offline audit of the saved data and tables. Use `--verify-sources` at this revision to check the measured files. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
