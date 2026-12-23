# After a PvE defeat

One recorded draw can change both the player’s remaining HP and gold. A separate rounding boundary decides whether the game deletes a healed enemy or consumes another draw. [Read the examples, replay results and timings](results/REPORT.md).

The [contract](CONTRACT.md) and [formal predicates](specs/Lib.antt) were frozen at `9f1756d` before the [initial kernel](src/lib.rt) at `4c9ec9e`. The author had no reference outputs. A follow-up at `50c3a78` simplified clamping and added adjacent-input regression tests.

* **Defeat** computes the PvE chance, normalizes a successful draw by division, and returns HP, recovery cost, gold loss, remaining balance and a projected call trace. Zero debit skips the gold update. The separate PvP challenge always escapes and is excluded.
* **Persisted enemy** computes HP at the recorded timestamp, deletion, draw count and whether to return the enemy. A fully healed or absent enemy does not advance the random tape.
* **Boss contribution** returns the weighted score in binary64. Ranking, loot and reward eligibility are separate.

The [service fixture](service.mjs) invokes the pinned defeat helper and persisted-enemy service with in-memory records. It supplies a deterministic clock and draws, restoring both after the serial run. It records the actual helper calls. It also checks creation, repeated reads, overwriting a prior injury and deletion on a full-health save. HP services, respawn and achievement side effects are simulated. No game database is opened.

The [integer model](model.py) independently calculates the rounded decisions. All clock inputs are integer milliseconds within the written domain. The proofs concern pure functions and their stated predicates, subject to [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). They cannot establish that a live debit, respawn or deletion will succeed. The adapter, dates, TypeScript equivalence, cleanup, persistence and concurrency remain outside them.

## Reproduce on Linux

Use the [root setup](../README.md), pinned game and compiler checkouts, Bazel, Node 24.24.0, Python 3.11 or later, and rustc for timing.

```sh
bash scripts/verify-escape.sh
bash scripts/benchmark-escape.sh
python3 -B escape/results/check.py ordered/escape --verify-sources
```

Verification checks the frozen rule hashes, regenerates [five replay grids](grids.sha256), compares both summaries, tests the original and alternate implementations and checks linked O3 verdicts, whole-file comparisons and twelve exact rejection diagnostics. The failed builds leave logs under `ordered/escape/controls/`. Benchmarking times only the player defeat calculation and projected trace. Run `python3 -B escape/results/check.py` without a compiler to check recorded timing tables and selected summaries. Add `--verify-sources` at the measured revision for timed-source checks.
