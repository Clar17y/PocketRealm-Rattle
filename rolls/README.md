# Gathering and crafting on the same random inputs

One critical craft can sample two different bonuses. In the first recorded example the [crafting calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/crafting/craftingCrit.ts) returned **attack +7**. The [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts#L161-L181) keeps the tier, then calls the rarity helper for the bonus it will store. With this sequence the helper returned **luck +3**. Omitting the first pair of bonus draws would change which random value the next item sees. [Evidence and performance](results/REPORT.md)

## Proof boundary

The [written rules](CONTRACT.md) and [formal definitions](specs/Lib.antt) were committed at `1be4c1e` before the [kernel](src/lib.rt) at `380e968`. Its author had no reference outputs. Both the original and [alternate](controls.py) were checked against those definitions.

* The gem bonus uses only surplus levels. Crafting uses the signed gap. The kernel matches the prescribed binary64 operations, including the clamps before and after the Champion factor.
* The [loop invariant](proofs/Invariants.antt) says wins already counted plus wins in the remaining slice equal the count for the whole slice. The partial count plus the remaining length cannot exceed the original length. That covers arbitrary slice lengths even though the generator samples only selected lengths.
* One draw determines the craft hit and its rarity. The proof covers seven floating-point chances, both decision paths and the initial and total draw counts. Only eligibility must be a flag for the combined function’s formal precondition. The comparison to the game uses the narrower [replay domain](CONTRACT.md).

The [reference](reference.mjs) invokes the actual synchronous engine functions, simulating the two calls shown in the service. The same first draw is supplied to a separate gathering calculation as a comparison. The linked craft sequence advances by the observed number of draws. The [integer model](model.py) independently regenerates the random tape and checks its cursor. The Rust and Rattle programs receive the recorded values as binary64 bits. They return counts for each row. The timed workers process the rows independently and never advance a shared cursor.

Bonus selection and magnitudes are observations from the fixture. The proof does not cover those, the random generator, the route, storage or a TypeScript equivalence theorem. See the [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduction

Use the [root Linux setup](../README.md) with a pinned game checkout, the existing Rattle compiler, Bazel, Python 3.11 or later, Node 24.24.0 and rustc for timing.

```sh
bash scripts/verify-rolls.sh
bash scripts/benchmark-rolls.sh
python3 -B rolls/results/check.py ordered/rolls --verify-sources
```

The verifier regenerates the [grids](grids.sha256), compares the [observed](results/reference.json) and [modeled](results/model.json) summaries to their saved versions, checks both native test targets and O3 verdicts, compares every replay byte and exercises ten failed proofs. The diagnostic logs stay under `ordered/rolls/controls/`. The [benchmark](benchmark.py) times the original implementation. To audit the [timing tables](results/REPORT.md) and selected summary counts without a compiler run `python3 -B rolls/results/check.py`. Add `--verify-sources` in the measured revision to check timed sources against the current files.
