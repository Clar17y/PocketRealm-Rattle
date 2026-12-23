# Combat conditions and action fallback

At 29 HP out of 100, a rule asking whether HP is below 29% can fire. The pinned evaluator divides by maximum HP, then multiplies by 100. Binary64 gives 28.999999999999996. The checked implementation preserves the comparison. [Read the results and measurements](results/REPORT.md).

The [written contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) were committed at `8afb9a5` before the [kernel](src/lib.rt) at `3f72b92`. Its author received no expected replay files. The actor, effect names and action definitions are resolved to flags or descriptors outside the kernel.

The total functions check an effect query over an arbitrary finite slice, the condition result, template indexing, intended action, pin priority, exhaustion and an optional affordable alternate. Additional functions check each direction of an interaction and the resource update with paid and exhausted flags. The [invariant](proofs/Invariants.antt) preserves the original existential predicate until the first matching element. Full object wiring and strings are compared in a [pinned fixture](reference.mjs). For resource conditions the fixture repeats the same selected pair on HP, stamina and mana.

The [adapter](replay/src/main.rt) connects the numeric functions. It does not claim to prove TypeScript, mutable participant handling, inventory, potion use, live combat or storage. See the [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). The [common combat loader](../measure/combat.mjs) also serves the earlier [boss probe](../threat/boss.mjs).

## Reproduce on Linux

Use the [root setup](../README.md) with the pinned game, compiler, Bazel, Python 3.11 or later and Node 24.24.0. The benchmark also needs rustc.

```sh
bash scripts/verify-actions.sh
bash scripts/benchmark-actions.sh
python3 -B actions/results/check.py ordered/actions --verify-sources
```

The verifier checks the frozen hashes and [recreated grids](grids.sha256), compares reference and model summaries, runs both native test targets and O3 verdict checks, compares each replay byte and exercises thirteen named faults. Individual failure logs remain in `ordered/actions/controls/`. Benchmarking covers only the choice grid with an already resolved condition flag. Run `python3 -B actions/results/check.py` without a compiler to audit the stored timing tables and selected counts. Add `--verify-sources` at this revision to compare the measured sources.
