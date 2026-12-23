# Equipment drops and forging

**A forge can report a buff it leaves active.** A successful upgrade with protection alone returns `forge_protection` in `buffUsed`, but only a failure consumes it. In the other direction, a protected failure with both buffs consumes both while returning one name. [Observed outcomes, boundaries and timings](results/REPORT.md).

The [contract](CONTRACT.md) and [formal rules](specs/Lib.antt) were frozen at `cd0296a`. The [first verified kernel](src/lib.rt) followed at `4ca5df3`, without the reference outputs. Commit `6307a00` simplified price reuse and flag conversion while preserving the rules.

## Scope

* **Drops** shift common weight to four other tiers, adjust only non-common weights with the multiplier, accumulate left to right and subtract in rank order. The selector preserves equality on the earlier rank. A recorded generator draw and an explicitly supplied roll can differ because the latter has a ceiling. A zero sum returns common without consuming a draw.
* **Forging** quotes upgrade and reroll costs, applies the eligible recipe discount and models an upgrade using resolved luck, two buff inputs and a recorded draw. The result distinguishes the target’s surviving rank, sacrifice, number of draws, consumed buff mask and single reported label. A zero-price upgrade still attempts the action. Legendary cannot be upgraded.
* **Checking** covers the total numeric functions and their named postconditions under [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). The [native tests](src/tests.rt) include one drop followed by six linked forge steps. The [alternative](controls.py) changes how the shift saturates and how the surviving rank is selected.

The [route fixture](route.mjs) loads the original TypeScript forge handler and crafting helpers from pinned Git blobs. It registers a local handler in place of an HTTP server and calls it serially with synthetic storage. The original game calculators handle the actual draws. The fixture simulates validation, middleware, ownership and player data, tax-free spending, buffs, logs and responses. It restores the process random function after every request. The [independent model](model.py) works with integer fractions and exact binary64 bit patterns.

The theorem does not cover the surrounding TypeScript, recipe or buff discovery, number generation, stat bonuses, persistence, locking or transaction recovery. The two failed-operation probes are observations of call order. There was no database.

## Reproduce

Use the [root Linux setup](../README.md), the pinned game and compiler, Bazel, Python 3.11 or later, Node 24.24.0 and rustc for the benchmark.

```sh
bash scripts/verify-rarity.sh
bash scripts/benchmark-rarity.sh
python3 -B rarity/results/check.py ordered/rarity --verify-sources
```

Verification checks the frozen files, recreates the [four grids](grids.sha256), compares the two saved summaries, tests both variants, links with O3 and no fallback, compares each binary with its verdict, checks every output byte and exercises ten deliberate proof failures. Diagnostic logs remain in `ordered/rarity/controls/`. Run `python3 -B rarity/results/check.py` to audit the saved timing tables and summary values without a build. Add `--verify-sources` to compare the measured sources against this revision.
