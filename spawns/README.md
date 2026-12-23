# Tier selection and weighted spawns

With 0% progress and a 0.95 tier draw, direct zone combat chose an opponent from tier three. An exploration ambush picked tier one from the same four mobs. Both callers received the same displacement. The difference comes from when they filter the candidates. [Results, controls and timings](results/REPORT.md).

The [contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) were committed at `b2d190f` before the [kernel](src/lib.rt) at `a5954f9`. The author received no expected replay data. The [loop invariants](proofs/Invariants.antt) cover the maximum under a limit, distinct tiers, left-to-right weight accumulation and the first nonpositive remainder on finite slices. The checked picker returns zero for no selection and a one-based position otherwise. A zero-weight position can win.

The [fixture](reference.mjs) compares the pinned tier helpers, picker and two reconstructed candidate policies. The separate [route probes](routes.mjs) run both original callers with fake dependencies to the selection handoff. The [adapter](replay/src/main.rt) assembles lists and maps positions back to inputs. The proof excludes object keys, null handling, callback invocation, list wiring, combat, storage and live availability of any particular tier. See the [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, compiler, Bazel, Python 3.11 or later and Node 24.24.0. The benchmark also requires rustc.

```sh
bash scripts/verify-spawns.sh
bash scripts/benchmark-spawns.sh
python3 -B spawns/results/check.py ordered/spawns --verify-sources
```

The first script checks the frozen hashes, route fixture, [three grids](grids.sha256), independent model, both test targets, O3 verdicts, replay outputs and thirteen deliberate faults. The benchmark covers weighted choice over prepared lists only. Run `python3 -B spawns/results/check.py` to audit the saved tables and selected counts without a compiler. Add `--verify-sources` at this revision for the measured source comparison.
