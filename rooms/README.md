# Complete expedition layouts

Move the elite room without changing any of the 15 member draws. On one Spider Nest tape, initial enemy HP rises from 3,940 to 4,060. Over all 32,768 two-choice tapes the distribution is identical for each elite position. See the [illustration, proof boundary and results](results/REPORT.md).

The [contract](CONTRACT.md) and [formal specification](specs/Lib.antt) at `0b07836` preceded the [kernel](src/lib.rt) at `84da4b9`. It composes the [earlier room and roster rules](../expedition/README.md) into the complete eight-record buffer, with a [termination measure](proofs/Invariants.antt) on the remaining output.

Supply `generate` a zero-based composition index, a sequential draw slice, eight roster entries containing HP and resolved template identifiers, and eight output records. It returns the number of rooms and the draw count. A bad index or short tape returns two zeros with the old records intact. Read only the active rooms and their member counts. The offset from a displayed tier to the generator index belongs to the caller.

## Reproduce

Use the [pinned Linux setup](../README.md), compiler, Bazel, Node 24.24.0 and Python 3.11 or later. Timings also require rustc.

```sh
bash scripts/verify-rooms.sh
bash scripts/benchmark-rooms.sh
python3 -B rooms/results/check.py ordered/rooms --verify-sources
```

Verification checks the original inputs, [complete records and order probes](reference.mjs), [independent model](model.py), two implementations and the earlier step worker. It also runs the [proof faults](controls.py) and [wire checks](wire.py). Benchmarking keeps the earlier numerical projection for comparability. Run `python3 -B rooms/results/check.py` offline to audit the saved results, tables and illustration. Add `--verify-sources` at this revision to check the measured files. See the compiler's [trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
