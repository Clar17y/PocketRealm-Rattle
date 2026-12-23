# World events and gathering

**A four-unit node yielded six units in one action.** The gathering service clipped raw yield at four, then applied a 50% bonus. The proposed node deletion and six-unit stack addition are consistent with that order. The response’s `capacityLimited` flag remained false. It compares the pre-event quantity with capacity. [Report, reproduction data and timings](results/REPORT.md).

The [rule](CONTRACT.md) and [formal definitions](specs/Lib.antt) were frozen at `e13d5a1` before the [original kernel](src/lib.rt) at `e3cf82c`. The author had the specification and no expected files. The implementation covers the family and resource filter, five ordered multipliers, scaled HP and damage, event turn cost and a proposed gathering batch from resolved inputs.

A [loop invariant](proofs/Invariants.antt) relates the result of processing the remaining events from the current accumulator to processing the original list from one. This proves the left-to-right binary64 computation for any finite slice of effect codes, with whole-number percentages from 0 to 1,000. It makes no claim that an arbitrary list yields a finite product. The [tests](src/tests.rt) also exercise a zero-damage mob at identity, fractional per-action yield, cost thresholds and a coupled transition.

The [fixture](service.mjs) uses the actual pinned gathering handler, result builder, event filter and calculators. Inventory, tax, player, write and XP dependencies are synthetic. The node is fresh, the resource stack already exists, tax is zero, and no gem template is returned. The [reference](reference.mjs) separately tests lists and mob objects. An [independent integer model](model.py) preserves each rounded operation on the test grids. Original objects, SQL, concurrency, eligibility composition, global event scheduling and application latency are outside the pure proof. See [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).

## Reproduce on Linux

Use the [root setup](../README.md) with pinned game and compiler checkouts, Bazel, Node 24.24.0 and Python 3.11 or later. Use rustc for the benchmark.

```sh
bash scripts/verify-events.sh
bash scripts/benchmark-events.sh
python3 -B events/results/check.py ordered/events --verify-sources
```

Verification checks the two frozen hashes, regenerates the [four grids](grids.sha256) and both summaries, tests both native variants, links and checks the O3 verdicts, compares every replay byte and requires eleven named failures. Diagnostics stay in `ordered/events/controls/`. The benchmark covers only the resolved batch. Run `python3 -B events/results/check.py` to audit the recorded timing tables and selected summaries without the compiler. Add `--verify-sources` in this revision to check the timed sources.
