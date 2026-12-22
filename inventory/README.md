# Inventory consumption, capacity and a process boundary

22 December 2026 · Pinned [PocketRealm inventory service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/inventoryService.ts)

**A faster calculation can still make a slower integration.** A checked Rattle loop planned withdrawals from 356,294 synthetic inventories in 2.466 ms in input order. The numeric JavaScript control took 9.352 ms. In a separate experiment, sending the work from Node to a running Rattle process over a TSV pipe cost substantially more than computing the plan directly in Node, even in batches of 4,096. See the [measurements](results/REPORT.md).

## What a shortage means

Ask for nine units from stacks containing two and five. The original helper issues both deletes, then raises `INSUFFICIENT_ITEMS`. A synthetic transaction that rolls back on error preserves all seven units. A plain client applying each write immediately loses both stacks in the simulation.

| Proposed or resulting value | Plain client | Roll back on error |
|---|---:|---:|
| Attempted deletes | 2 | 2 |
| Units short | 2 | 2 |
| Deletes kept by the model | 2 | 0 |
| Units consumed in the model | 7 | 0 |

The [pinned crafting](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts#L194), [guild project](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildProjectService.ts#L315) and [exchange](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/vexExchangeService.ts#L105) callers use the transaction-aware helper. A search of that revision's non-test API sources found only the definition of the plain consumption helper. The experiment does not demonstrate live loss or validate SQL isolation. The model assumes the caller rolls back when the flag says it will.

Capacity and consumption also select rows differently. Occupancy ignores stashed and equipped items and counts one slot per stackable template. Consumption filters by owner and template, without the same stash filter. The fixture checks those predicates and preserves the difference.

## Proof and replay

The [contract](CONTRACT.md) and [definitions](specs/Lib.antt) were frozen at `f9bee3c`. The [first implementation](src/lib.rt) was written without the expected outputs. The original kernel at `0ef7e0c` and the simplified kernel both passed native Rattle checking. The [loop invariant](proofs/Invariants.antt) relates the completed prefix and the unprocessed suffix to the exact FIFO plan. It bounds the delete count by the slice length and tracks the unmet request against a mathematical sum. The implementation never computes a machine-sized sum of the entire inventory.

The total function covers arbitrary finite u32 slices, including the empty slice, zero entries and aggregates larger than u32. It gives the exact deleted prefix, remaining quantity in a partially used stack, shortage, status and modeled commit effects. A second total function covers the [capacity calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/inventory/inventoryCapacity.ts) and the strict over-capacity decision. Exactly full is allowed.

The [early-exit variant](variants.py) stops once the demand is satisfied. It passed the same contracts, invariant and [nine test groups](src/tests.rt). Both whole-program O3 executables were built with fallback disabled. Their verified verdicts matched the executables on disk. Both matched the complete reference outputs for both grids.

| Synthetic service inputs | Observations |
|---|---|
| 356,294 distinct requests | 287,178 successful, 39,064 invalid and 30,052 short |
| Successful requests | 102,384 ended at a stack boundary, 184,794 used a partial stack |
| Width and length | 185,856 requests with aggregate stock above u32, longest slice 4,096 |
| 3,510 capacity reads | 540 exactly full, 1,080 blocked |
| Four negative or fractional requests before unsigned conversion | All rejected without a write |

The [reference](reference.mjs) enumerates every sequence of length zero through six over 0, 1, 2, 7 and u32::MAX. Requests probe cumulative boundaries and both rollback flags. Additional deterministic samples cover longer slices. An independent BigInt prefix model compares the answers with the actual service using a [synthetic client](game.mjs). A reversed input order and tied creation times exercise the ID tie breaker. The transaction-aware path must issue a locking query before the read. No real lock is taken. A no-equipment case and the player, slot and item predicates exercise the equipment query. The fixtures also check the exact deleted IDs and single update ID on success. The wide values probe machine bounds beyond ordinary signed database rows.

## Deliberate faults

All seven isolated edits failed their targeted proof obligations. The [checker](verify.py) requires precisely the expected failed goals. Changing the exact-consumption comparison, continuing to act after satisfaction or retaining the original partial quantity each broke preservation of the loop invariant. Reversing rollback broke the committed-delete and consumed-unit postconditions. Reporting a shortage as success broke the status postcondition. Blocking at equality and assigning rarity slots without a backpack broke capacity postconditions.

Only the two capacity changes printed solver examples. The [saved reference](results/reference.json) records concrete affected fields for all seven cases, calculated separately from the edited expressions. For example, with no backpack a rarity rank of one must add zero slots. Changing the tier guard adds two. Rejected binaries never ran. The proof is subject to [Rattle's trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md) and excludes the wire adapter, sorting, string identity, SQL, storage and transaction behavior.

## Reproduce

Use the pinned [root setup](../README.md#reproduce-from-source) and a Linux filesystem. The code reads game sources from Git blobs. No application package installation or live storage is needed. The timing controls require Rust and Node 24.24.0.

```bash
bash scripts/verify-inventory.sh
bash scripts/benchmark-inventory.sh
python3 inventory/results/check.py ordered/inventory --verify-sources
```

The scripts write under `ordered/inventory`. For analysis of the two recorded transport trials and the numeric comparison, run `python3 inventory/results/check.py`. Add `--verify-sources` to require the current worktree to match all recorded source hashes.
