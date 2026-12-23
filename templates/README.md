# Monster spell rotations and action definitions

A one-character rename turned a three-round victory into defeat in the pinned template combat engine. The slot builder keeps the first spell on a round. The definition builder keeps the last spell with the same normalized identifier. [See the two battles and the controls](results/REPORT.md).

The [written contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) at `df85d40` preceded the [numerical kernel](src/lib.rt) at `37bd60c`. The author had no replay targets. The [loop invariants](proofs/Invariants.antt) cover rotation length and first and last positions on arbitrary finite slices. The byte rule covers ASCII. The [replay executable](replay/src/main.rt) links the [earlier checked monster stats](../damage/README.md) as a second library.

The [pinned fixture](reference.mjs) handles key interning, string and object assembly, source order, resources and the action returned by the original resolver. The [battle probes](battles.mjs) use the full pinned JavaScript combat loop. Those integrations are empirical. They do not constitute a checked combat engine. See Rattle’s [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, compiler, Bazel, Python 3.11 or later and Node 24.24.0. The measurements also need rustc.

```sh
bash scripts/verify-templates.sh
bash scripts/benchmark-templates.sh
python3 -B templates/results/check.py ordered/templates --verify-sources
```

Verification checks both battle outcomes, the [four grids](grids.sha256), independent model, both checked programs and thirteen deliberate faults. Benchmarking times the definition projection. Each run writes a fresh timing file, so copy it aside before repeating. Run `python3 -B templates/results/check.py` to check both saved timing runs, table calculations and selected counts without compiling. For the archived samples, add `--verify-sources` at [the measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/d1d3ab0bae76a6c2652d85c60969f2d57e1a4abb). The shared damage library later gained a helper for the [full battle proof](../battle/README.md).
