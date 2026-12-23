# Stable spawn filtering and travel selection

Unlocking a new tier can switch which mob appears **without adding a single mob to the pool**. The [report](results/REPORT.md) follows the original game through the weight change, compares 65,536 paired draws and measures a verified optimization that avoids both mob scans when no tier is unlocked.

The [written rule](CONTRACT.md) and [formal specification](specs/Lib.antt) at `b3dbcac` preceded the [kernel](src/lib.rt) at `eee2c8d`. The [earlier study](../spawns/README.md) proved individual decisions and the picker. Here the entire retained list, unchanged unused buffer contents, picker input, selected original position and fallback are part of the theorem. [Supporting lemmas](proofs/Lib.antt) and [termination measures](proofs/Invariants.antt) accompany the program.

Use `filter` for the ordered pool alone or `travel` to include the selection. Supply a resolved table of up to 64 unique keys, at most 4,096 mobs and equally long output buffers for source indices and weights. Read only the returned prefix. Identities are one-based source positions. A zero selected position means the retained list was empty. The caller resolves JavaScript defaults and maps positions back to objects.

## Reproduce

Use the [pinned Linux setup](../README.md), compiler and Bazel, Node 24.24.0 and Python 3.11 or later. The timing step also requires rustc.

```sh
bash scripts/verify-roster.sh
bash scripts/benchmark-roster.sh
python3 -B roster/results/check.py ordered/roster --verify-sources
```

Verification uses the five saved synthetic [service probes](../spawns/results/routes.json) to seed the earlier pool generator. It checks the original pool hashes, regenerates the [travel comparison](reference.mjs), runs the [independent model](model.py), tests three implementations, compares checked O3 results, and challenges [proof errors](controls.py) and [bad inputs](wire.py).

The second timing panel builds a [shortcut](shortcut.py) with a separate [proof](Shortcut.antt). To repeat that panel independently, copy `ordered/roster/contrast.json` aside first and run `python3 -B roster/contrast.py`. Run `python3 -B roster/results/check.py` to audit the saved evidence and both comparisons offline. To compare the archived samples with the files used for measurement, run the reader with `--verify-sources` at [the study revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/f9a42df1e3ec0d5e981ef0deac537fb704fd5482). The shared [mutation helper](../measure/mutations.py) has since changed. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
