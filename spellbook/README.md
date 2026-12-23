# Monster prefixes and complete spell lists

The Weak prefix adds no spells. In two controlled fights, **changing only the order or membership of the spell list changed the winner**. The first slot had the same action ID in every run. See the [battle traces, counts and timings](results/REPORT.md).

The [contract](CONTRACT.md) and [formal model](specs/Lib.antt) at `6cc7196` preceded the [implementation](src/lib.rt) at `641f537`. The first working version proved the exact result including a completion flag. The [capacity proof](proofs/Lib.antt) at `1bb6413` additionally guarantees that the flag is always one with the specified buffer size. The original formal model is unchanged.

Supply `apply` a resolved prefix number, the ten stats and up to 128 pairs of round and damage. Allocate exactly 50 slots beyond the input length. The function returns the updated stats, drop multiplier, count and flag. In the active output each triple gives the round, one-based source index and damage. Zero as the source identifies a generated spell. The unused suffix keeps its previous contents. The caller retains the original objects for names, healing and effects.

This extends the [individual prefix calculations](../prefixes/README.md). String resolution, input normalization, reconstructing objects, the [action dictionary](../templates/README.md) and the battle outcome remain outside this proof. The [compiler trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) apply.

## Reproduce

From the repository root, `python3 -B spellbook/results/check.py` audits the saved results and timing tables with Python 3.11 or later. Add `--verify-sources` at this revision to check the measured files.

For a new run use the [Linux setup](../README.md#reproduce-from-source), pinned game, Node 24.24.0, Rattle compiler and Bazel. Timing also requires rustc.

```sh
bash scripts/verify-spellbook.sh
bash scripts/benchmark-spellbook.sh
python3 -B spellbook/results/check.py ordered/spellbook --verify-sources
```

The first command regenerates the [reference cases](reference.mjs) and [battle probes](probe.mjs), checks them with the [independent list model](model.py), verifies both Rattle versions, exercises [deliberate faults](controls.py) and checks [input bounds](wire.py). The second measures the original game path, numeric Node, Rust and the primary Rattle implementation.
