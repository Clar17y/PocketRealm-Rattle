# Complete monster rotations

A spell at round zero can determine the action taken at round one. The [report](results/REPORT.md) follows the three source entries, shows how often collisions occurred on the selected grid and [measures the effect of changing just one record](results/names.svg).

The [rule](CONTRACT.md) and original formal model were committed at `fe8b4b8` before the [first implementation](src/lib.rt) at `f38457e`. The verifier could not equate a fifteen-field product with the compiler’s long tuple representation. Commit [`133fb8f`](https://github.com/Clar17y/PocketRealm-Rattle/commit/133fb8f85e9b280cf3a4aa2516c0a9634576f698) changed the formal representation to [pack the same fifteen fields](specs/Lib.antt) in order. No executable code, field rule, bound or human contract changed in that repair.

## What the caller supplies

Pass `convert` two identity handles, twelve numeric fields, a base list, an extra list and three output buffers. The two definition buffers match their respective input lengths. The third holds up to 256 slots. A short slot buffer stays untouched and the result reports the required length. Both definition buffers still contain the complete lookup information. An exact fit succeeds.

The game fixture and TSV workers encode the five named effect stats as 0–4. The checked library treats a stat as an opaque number and the [native tests](src/tests.rt) include 1,000,000. The game comparison covers the five named values.

For each spell the first source with the same normalized name identifies the key. The last matching source supplies its definition. Each slot separately records which source won that round. Use `identifier` to materialize the complete ASCII key. This extends the [per-field rules](../templates/README.md) and [monster stats](../damage/README.md). The checked functions cover those numerical representations. JavaScript objects, display strings, extracting the first effect, the shared base table and downstream resolution remain outside the theorem. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce

From the repository root, `python3 -B rotation/results/check.py` checks the saved counts, timings, table rows and figure offline. For the archived samples, add `--verify-sources` at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/6ec2e2470ca8462c488d1ca8732201b5c2a89a70). The shared damage library later gained a helper for the [full battle proof](../battle/README.md).

For a new run follow the [Linux setup](../README.md#reproduce-from-source) with the pinned game, Node 24.24.0, Python 3.11 or later, Rattle and Bazel. Timing also needs rustc.

```sh
bash scripts/verify-rotation.sh
bash scripts/benchmark-rotation.sh
python3 -B rotation/results/check.py ordered/rotation --verify-sources
```

Verification regenerates [both grids](reference.mjs), compares a [dictionary model](model.py), exercises [two implementations and deliberate faults](controls.py) and checks [malformed frames](wire.py). Timing runs the [four-way comparison](benchmark.py) and then changes the length of one record’s names in a [separate experiment](lengths.py).
