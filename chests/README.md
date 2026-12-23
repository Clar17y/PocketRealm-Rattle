# Encounter chests

**A successful recipe test can still lead to an item.** In the third request of the linked example, all recipes are already known. The pinned service cannot unlock a new one, so it takes the advanced-item draw instead. A replay that skips that draw on every recipe hit would diverge. [Results, edge cases and timings](results/REPORT.md).

The [contract](CONTRACT.md) and [formal rules](specs/Lib.antt) were recorded at `50f429d` before the [original kernel](src/lib.rt) at `4a904c4`. The kernel author received the rules without the expected replay files. Simplification at `24e9f7e` replaced the room classifier with bounded subtraction and simplified the grant guards.

* `lookup` covers the legacy three sizes, deprecated size upgrade, room-count rarity and chance tables, material count and strict legacy recipe comparison. It tests injected callbacks above and below the generator range separately.
* `rewards` starts with resolved room and role counts, table eligibility, a recipe count and a known prefix. It computes the proportional bonus, base and promoted counts, signature attempts, both probabilities, the recipe outcome, selected index and an ordered trace. Generate random values outside the pure kernel.
* The [fixture](service.mjs) invokes the original service and engine from the pinned game. It supplies synthetic tables and replaces the underlying drop writer with a recorder. It compares requested calls and unlocks. The service omits intermediate probabilities from its result, so the fixture separately computes those fields with the pinned engine tables and service formula. The [integer model](model.py) independently checks each field.

The theorem covers numerical decisions, with [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). It excludes object encoding, lower-level loot resolution, the contents of real drop tables, recipe storage, slot accounting and concurrency. The known-prefix fixture exercises one deterministic ordering. Real players can know a noncontiguous subset.

## Reproduce

Use the [root Linux setup](../README.md) with the pinned game, compiler and Bazel. Use Node 24.24.0, Python 3.11 or later and rustc for the benchmark.

```sh
bash scripts/verify-chests.sh
bash scripts/benchmark-chests.sh
python3 -B chests/results/check.py ordered/chests --verify-sources
```

Verification regenerates the [grids](grids.sha256) and summaries, checks frozen hashes, both test targets, the O3 executable verdicts, complete byte comparisons and eleven rejected variants. Individual failure logs stay under `ordered/chests/controls/`. Benchmarking uses the numeric reward grid only. Run `python3 -B chests/results/check.py` to check saved timing tables and selected summary counts without a compiler. Add `--verify-sources` at this revision to compare the measured source files with the checkout.
