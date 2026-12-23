# The order of events can cost another turn

Three yield penalties of 20%, 25% and 80%, applied in that order, gave a multiplier of 0.12. Reversing the same three penalties gave 0.11999999999999998. The gathering cost is 30 divided by the multiplier, rounded up. The first order costs **250 turns** and the second **251**.

This is an intentionally constructed example from the [effect grid](reference.json), row 1,023. The pinned [world service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/worldEventService.ts#L114-L139) processes zone events first, then world events. It applies each matching effect in sequence. The engine’s yield helper agreed on the filtered lists. The [independent model](model.json) found 1,714 rows where reversing those yield effects changed the product and 68 where it changed the turn cost. Test percentages include values outside the configured event catalogue. These deliberately chosen inputs cannot measure live incidence.

## What the gathering service does

On a node with four units remaining, one action at four units per action and a 50% yield bonus, the [pinned handler](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts#L317-L405) requested a spend of 30, a conditional deletion and a stack increment of six. It returned zero capacity and `capacityLimited: false`. The [result builder](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringResult.ts) checks whether the raw batch exceeded capacity. The event bonus comes afterward. Reapplying the cap would change the grant.

We invoked the original handler on 100,000 requests with [synthetic dependencies](../service.mjs). The fixture provided an existing stack, no decay, no tax, no gem template and controlled events. It observed 6,817 refusals before a spend, 46,036 proposed deletions and 47,147 proposed updates. Of the requests, 28,162 yielded more than available capacity. Among those, 5,368 reported no raw capacity limit. Flooring per action before multiplying by the number of actions changed the clipped raw amount on 53,833 successful requests. These are counts in this designed sample.

Two additional conflict probes returned `NODE_STATE_CHANGED` for a failed update and a failed deletion. Both reached the spend call but neither reached the stack addition. Transaction durability and rollback were not exercised.

### An unrelated event can supply the label

A wood shortage preceded an ore bonus in the zone list. The ore calculation applied the correct multiplier 1.5 and returned three for two raw units. The response named **Wood shortage**. The route [chooses the first yield title](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/gatheringRouteService.ts#L559-L574) from summaries that include events outside the resource filter. The numerical calculation, label observation and proposed writes are recorded separately. The checked code does not generate titles or change the service.

## What was verified

The [invariant](../proofs/Invariants.antt) covers an arbitrary-length ordered fold of integer percentages from 0 through 1,000, with separate channels for damage, HP, spawn, drops and yield. The [kernel](../src/lib.rt) also checks the target rule, identity case for mobs, integer scaling, price and ten gathering fields. The nonnegative remaining and excess fields encode the sign of the capacity change. The proof requires they never both be positive. The [contract](../CONTRACT.md) describes the boundaries.

| Grid | Rows | Evidence |
|---|---:|---|
| Family and resource targets | 256 | 85 matches, including precedence when both targets are present |
| Ordered effects | 55,623 | Five exact multiplier bit patterns and the cost bits, including the empty list and two 4,096-entry lists |
| Mob scaling | 32,851 | HP, damage bounds and 91 identity returns. The original input object was frozen. |
| Gathering | 160,000 | 100,000 service requests and 60,000 additional numeric cases |

One long list has one active effect. The other applies all 4,096 effects in alternating pairs across the five channels, including a pair split between zone and world. Both are traversal and precision tests beyond the configured active-event limit.

For a refused request the handler supplies the error and lack of writes. The numeric projection supplies the zero-output convention and price. The last 60,000 cases exercise the numerical formulas directly, including values below the initial route minimum. They do not represent additional service calls.

Both checked programs passed eight test groups, matched the O3 verdicts and replayed all rows byte for byte. The [alternative](../controls.py) represents the remaining and excess units with one branch and uses a comparison for the action minimum. Eleven faults were rejected twice. Forgetting the running product broke the loop invariant. Clipping the final bonus and dropping excess failed their respective result clauses. The other changes broke helper clauses for target agreement, factor floor, identity, mob rounding, price ceiling, capacity rounding, batch flooring and deletion on equality. The solver printed an assignment for the last case. The model records a distinct example of each fault’s effect.

## Compute benchmark

The [game projection](../game.mjs) calls the original engine’s cost function and computes the other service formulas locally, returning an array. Direct numeric Node computes the same fields into preallocated storage. Rust and Rattle also use preallocated output. The timer starts with a resolved event multiplier, units per action, turns and capacity. It excludes filtering, folding, actual route calls and I/O. The table shows median ms per 160,000 gathering decisions with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 12.701 (12.426–13.149) | 13.711 (13.357–14.093) |
| Numeric Node | 2.782 (2.748–2.876) | 3.824 (3.774–3.990) |
| Rust | 2.227 (2.185–2.319) | 3.224 (3.198–3.305) |
| Rattle | 1.361 (1.331–1.414) | 1.736 (1.702–1.829) |

The game projection took **9.33×** and **7.90×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **2.04×** and **2.20×**. Rust took **1.64×** and **1.86×** the Rattle time. Rattle finished first against Rust in **128 of 128 ordered** and **128 of 128 shuffled** paired passes. This is a result for this batch and these builds. It does not isolate any benefit from formal verification.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 121.202 | 101.856 | 26.908 | 365.745 | 138.63 |
| ordered | Numeric Node | 122.632 | 103.772 | 10.909 | 354.057 | 140.59 |
| ordered | Rust | 0.879 | 18.316 | 2.172 | 62.132 | 14.38 |
| ordered | Rattle | 0.421 | 17.406 | 1.354 | 50.135 | 11.32 |
| shuffled | Game projection | 124.167 | 103.977 | 18.373 | 369.237 | 140.85 |
| shuffled | Numeric Node | 124.020 | 106.307 | 8.192 | 367.831 | 141.36 |
| shuffled | Rust | 0.898 | 19.015 | 3.238 | 66.557 | 14.44 |
| shuffled | Rattle | 0.430 | 18.859 | 1.700 | 53.578 | 11.32 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 499,539,683,394. The checksum includes all ten integer results per item. All 168 complete files matched. [Raw data](timing.json) and [reader](check.py).

### Comparison and engineering cost

An initial Rust worker added range validation to several conversions in the timed loop and used a floating-point debit. That made the comparison uneven. In the reported run we retained parser bounds, used truncating nonnegative casts, used a wide integer debit in both native workers, and checked output bounds after timing in Rust. We repeated the entire series. Only that revised comparison is used in the tables. No timing sample was discarded from the revised series beyond the scheduled warmups.

The [build record](build.json) uses an existing compiler and local action cache. The first library and smoke runs took 21.32 and 19.63 s. Expanding to eight test groups took 13.68 and 17.71 s on those targets. Simplifying flag conditions, removing a redundant conversion wrapper and using integer min/max passed in 15.90 and 17.18 s. The final link took 18.68 s, with library theorem and verdict actions of 3.317 and 5.289 s. The revised Rust worker took 0.576 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Scopes and caches differ.

The kernel agent took about 374 s and the initial benchmark agent about 72 s. There was no failed kernel proof. The first service fixture failed to load a module because the stub omitted a filename suffix. The corrected fixture ran against the pinned source. Worker times exclude orchestration, benchmark revision and review. No production changes were made.
