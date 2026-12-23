# Full group healing in encounter order

Two healers spent the same mana in both runs of a raid. When the manually targeted heal ran first they restored 60 HP together. Reversing the two casters restored 30. See the [raid example, exhaustive four-player comparison and timings](results/REPORT.md).

The [written rule](CONTRACT.md) and [formal model](specs/Lib.antt) were frozen at `c5a9b92` before the [implementation](src/lib.rt) at `802dc63`. The earlier [support study](../support/README.md) checked one decision and its arithmetic. This proof covers the initial HP copy, each decision on the updated party, the recorded target and signed credit for every caster, and the entire final HP list. Both recursions have a [decreasing length](proofs/Invariants.antt).

Supply `party` an ordered input slice of up to 4,096 actors and two equally long output slices for HP and credit. Each member carries its previous target, gain and debit. Pass zeros for a fresh round. The [wire adapter](replay/src/main.rt) reads the original nine-field `group` rows or twelve-field `carry` rows. The latter add the old target, gain and debit after each participant's threat fields.

## Reproduce

Use the [root Linux setup](../README.md) with the pinned game and compiler, Bazel, Node 24.24.0 and Python 3.11 or later. The benchmark also needs rustc.

```sh
bash scripts/verify-healing.sh
bash scripts/benchmark-healing.sh
python3 -B healing/results/check.py ordered/healing --verify-sources
```

Verification regenerates the original and supplemental fixtures, checks the two [raid probes](raid.mjs) and [independent calculations](model.py), and tests both an eager scan and the normal implementation. It also checks the previous worker on the original inputs and the [fault controls](controls.py). Benchmarking reuses the earlier game and numeric Node workers, Rust and the checked step-based executable.

Run `python3 -B healing/results/check.py` offline to audit the archived results and tables. Use `--verify-sources` at this revision to also check the measured files. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
