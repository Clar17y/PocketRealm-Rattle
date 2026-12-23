# Skill and character progression

**A 15% bonus on 100 XP can credit 114 XP.** With 155 already stored, that leaves a player at 269, one short of level 3. The next grant of one awards the skill point. Both the original TypeScript service in a synthetic transaction and the two checked Rattle programs give those results. Changing the bonus to integer arithmetic would change gameplay. [Results and costs](results/REPORT.md)

The [written rule](CONTRACT.md) and [formal definitions](specs/Lib.antt) were committed at `fee27c1` before the [first implementation](src/lib.rt) at `f5f30bd`. The kernel author had the contract and no expected replay files. The reference, independent arithmetic model and replacement search were prepared separately.

## What is verified

For any unsigned 64-bit total, the level must be affordable and the next level unaffordable, unless the player is already at 100. This permits changing the algorithm without encoding its steps as the answer.

* The [linear search](src/lib.rt) advances from an affordable level while enough XP remains. Its [invariant](proofs/Invariants.antt) tracks affordability and its measure is the remaining distance to 100.
* The [binary search](binary/lookup.rt) maintains an affordable lower end and an unaffordable upper end or sentinel 101. Its [measure](binary/Invariants.antt) is the interval width. The [generator](alternate.py) replaces the search body and loop proof, keeping the public contracts, tests and caller.
* Both use [checked multiplication bounds](proofs/Lib.antt), saturating gaps, a 12-hour elapsed-time reset, separately rounded binary64 operations and sixteen output conditions. The window and base level use the unboosted gain. Skill and character progression use the boosted gain. Point increases compare recomputed levels with stored levels.

The grant bounds are in the [contract](CONTRACT.md). The 64-bit lookup has wider coverage than the TypeScript grid. The tests include the unsigned maximum. The proof concerns this numeric model subject to [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). It does not establish equivalence to TypeScript, database integrity, calendar behavior, buff availability, locking or concurrent writes.

## What was checked independently

The [fixture](game.mjs) loads pinned source blobs for the actual engine and service. A synthetic client checks player locking before consuming a shop buff, supplies the skill and player, and observes both proposed writes. It supplies boosts directly, and each call uses an explicit clock. A local-hour input is used for the informational index. The [reference generator](reference.mjs) includes an extra pair of grants linked through the first result. It never opens a database. The [integer model](model.py) rounds rational intermediates to binary64 and locates levels by bisecting a separately constructed threshold table. It checks every row and provides witnesses for the [eight deliberate faults](controls.py).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game at `game`, the existing compiler checkout at `deps/rattle`, Bazel, Node 24.24.0, Python 3.11 or later, and rustc for the benchmark. From the repository root run the following in order.

```sh
bash scripts/verify-progression.sh
bash scripts/benchmark-progression.sh
python3 -B progression/results/check.py ordered/progression --verify-sources
```

The verification script checks both contract hashes, regenerates the [grids](grids.sha256), compares [reference](results/reference.json) and [model](results/model.json) summaries, checks both test targets and whole-program O3 verdicts with fallback disabled, compares every byte, then requires the expected theorem diagnostics. Inspect individual failures under `ordered/progression/controls`. Benchmarking builds both searches and one Rust executable containing both algorithms.

`python3 -B progression/results/check.py` audits the recorded [linear](results/linear.json) and [search](results/search.json) measurements and report tables without a build. The archived source hashes describe the measured revision at `9580970`. Six arithmetic helpers later became public for [rolling XP](../windows/README.md). To check the archived hashes from a current checkout, run `python3 -B evidence/check.py --verify-history` with local Git history available. See the [historical audit](../evidence/README.md). The command above with `ordered/progression --verify-sources` checks a fresh run against the current files.
