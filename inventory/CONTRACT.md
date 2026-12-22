# FIFO material consumption and capacity, v1

This is a pure model of two decisions from the pinned [inventory service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/inventoryService.ts) and [capacity calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/inventory/inventoryCapacity.ts). Freeze these [formal definitions](specs/Lib.antt) before implementation. The official data source for comparisons is the unchanged code with synthetic storage. No database runs here.

## Consumption

Input is an arbitrary finite Rattle slice of u32 stack quantities already selected for the owner and template, sorted by ascending creation timestamp then ascending ID. The input also contains a u32 request and an integer rollback flag (0 or 1). The mathematical stock sum can exceed u32. The caller maps negative, fractional and other invalid quantities to the zero-request path. The pure function cannot perform I/O or mutate the input.

- Request zero is invalid. It attempts no write. A positive request visits stacks in order until satisfied or out of stacks. Delete each visited stack with quantity less than or equal to the outstanding demand, including a visited zero stack. A larger stack is reduced once, leaving a positive quantity. Stop immediately when demand becomes zero, even if there are more zero stacks.
- Return status 0 on success, 1 for invalid quantity, 2 for insufficient stock. Encode the attempted writes by the number of deleted leading rows and the new quantity of the following row, with zero meaning no partial update. Also return the outstanding demand. Insufficiency implies all rows were tentatively deleted and there is no partial update.
- The reference checks insufficiency after issuing writes. A caller that rolls back on error (flag 1) commits no changes on failure. Without that guarantee (flag 0), the write trace of the plain helper can leave the matching inventory depleted. Return the effective delete count and units consumed under the selected policy. The partial update only occurs on success. Neither policy may create units or charge more than requested. Availability, selection, execution of writes and rollback remain the caller's responsibility.

The proof must cover termination, precise FIFO prefix and partial quantity, shortage, status and the projected commit effects for every valid slice length, including empty input. No bound on the sum, number of stacks or individual quantities beyond their machine types. Test exact exhaustion, oversubscription with and without rollback, a later partial update, zero stack entries, ties, full-width quantities and cumulative stock beyond 32 bits.

## Capacity

Given backpack tier 0 through 65,535, rarity rank 0 through 4 (common to legendary), belt bonus 0 through 8, Champion flag 0 or 1 and occupied slots u32, return backpack slots, total capacity, available slots and a 0/1 over-encumbered flag. No backpack gives zero slots even with a nonzero rank. Otherwise grant eight slots per tier plus two per rank. The base is 24 slots, plus backpack and belt and another eight for Champion. Available slots saturate at zero. Exactly full is allowed. Only strictly over capacity is blocked.

Observed slot counting excludes stashed and equipped rows and collapses stackable rows by template. The consumption selector filters by owner and template only. Preserve that distinction. Selection, counting string keys, SQL ordering, locks, exception transport, concurrency and durability of a real transaction are outside the arithmetic proof. Replay those observations separately with synthetic storage. Do not infer player data loss from this fixture.
