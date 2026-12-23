# Room generation and promoted roles

One site can have the correct **number** of elites but put them in the wrong rooms. In the first targeted replay, one elite moves from room 1 to room 4. To satisfy the minimum of two, the game then promotes the latest remaining ordinary mob, in room 3. Simply copying the first elite into room 4 leaves a different pair of enemies. [Report and measurements](results/REPORT.md)

## Checked rules

The [contract](CONTRACT.md) and [formal definitions](specs/Lib.antt) were committed at `d99a78e` before the [kernel](src/lib.rt) at `40b113b`. The author had the rules without the replay answers.

1. Check the default elite thresholds and the layout for each size. A large site takes a draw to choose three or four rooms. All sizes consume one mob-count draw per room.
2. Divide the assignment into an earlier prefix and the final room. Compute active promotion, mini-boss replacement, any initial move of a single earlier elite, and desired elite counts after pressure, minimums and transfers. The checked count formula bounds each section by its capacity and the boss plus all elites by the mob count.
3. For a slot in a section, count members of its original class to its right. Promote or demote from that end until the desired count is reached. A reserved mini-boss takes precedence. The [adapter](replay/src/main.rt) groups rows, computes ranks and packs the resulting slots.

The original [room generator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/roomGenerator.ts) and [promotion code](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/encounterRolePromotion.ts) run in the [fixture](reference.mjs). The [independent model](model.py) manipulates sets of enemy positions. The first bit in each mask belongs to the earliest mob. A separate elite mask and boss mask encode all final positions. The service's subsequent selection of actual mob templates is outside the experiment.

The proofs cover individual room, count and slot predicates subject to [Rattle’s trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). Reconstructing the entire assignment from these components and its equivalence to the original mutation loops are checked by replay. Do not infer a general proof for custom rates, unordered rooms or duplicate room numbers.

## Reproduce on Linux

Follow the [root setup](../README.md) with the pinned game and compiler, Bazel, Node 24.24.0 and Python 3.11 or later. Use rustc for timing.

```sh
bash scripts/verify-roles.sh
bash scripts/benchmark-roles.sh
python3 -B roles/results/check.py ordered/roles --verify-sources
```

Verification checks both frozen hashes, regenerates and compares the [grids](grids.sha256) and summaries, runs both native test targets, checks O3 verdicts with fallback disabled and requires eleven failed proofs on their intended goals. Individual diagnostic logs remain in `ordered/roles/controls/`. Benchmarking covers only the 50,000 site assignments. Use `python3 -B roles/results/check.py` without a compiler for saved timing tables and selected summary values. Add `--verify-sources` to compare the measured sources with this revision.
