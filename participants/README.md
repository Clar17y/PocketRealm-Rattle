# Assigning actions to an entire party

The game selects a slot by its position in the supplied array. In a test with intentionally reversed sort metadata, sorting first changed the chosen action for 14,152 living participants. The [report](results/REPORT.md) shows how a missing definition, a pin and a dead participant also produce different state updates.

The [written rule](CONTRACT.md) and [formal model](specs/Lib.antt) were frozen at `b0a5b3b`. The [first implementation](https://github.com/Clar17y/PocketRealm-Rattle/tree/fe0e9bf7e0e9e8f861ec6d971da0f4d9e77cf197/participants) searched for five effect categories on every living actor. The [current implementation](src/lib.rt) searches for a pin and only the other categories its condition reads. Both use the same [action rules](../actions/README.md) and prove the entire updated slice in party order. The [termination measure](proofs/Invariants.antt) uses the number of remaining records.

Call `party` with equally long input and mutable state slices of up to 32 members. Each input contains statistics, a slot slice and the encoded effects. Action handles belong to the caller. The [wire adapter](replay/src/main.rt) accepts 1–64 slots and 0–64 effects per member. It reserves handle 1 for defend. It checks field ranges and record shape and relies on a consistent mapping of definition IDs and effect flags. `fallback` returns all six strings as ASCII bytes, zero stamina and mana costs and the binary64 reduction. String interning and JavaScript object identity remain outside the theorem.

## Reproduce

From the [pinned Linux setup](../README.md) with Node 24.24.0, Python 3.11 or later, Bazel and the checked Rattle compiler, run the first command. Timings also need rustc.

```sh
bash scripts/verify-participants.sh
bash scripts/benchmark-participants.sh
python3 -B participants/results/check.py ordered/participants --verify-sources
```

Verification regenerates the [reference fixtures](reference.mjs), compares a [separate Python model](model.py), verifies and replays both Rattle versions, then checks the [proof failures](controls.py) and [invalid inputs](wire.py). The two timing panels compare the original game and numerical workers, then the initial and focused effect searches with the same Rust and Node controls.

Run `python3 -B participants/results/check.py` offline to audit the saved evidence and tables. To compare the archived samples with the files used for measurement, run the reader with `--verify-sources` at [the study revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/ed6f199218bf49cf05181e40c238929f51c0d9f1). The shared [mutation helper](../measure/mutations.py) has since changed. See [Rattle's trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
