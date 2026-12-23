# What a forge reports and what it consumes

A successful forge can name protection even though the player keeps it. A protected failure can use two buffs and name only one. Both the response and the activity log use a single `buffUsed` field. A consumer treating that field as a complete spending record could update inventory incorrectly.

These are observations of the [pinned handler](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts#L94-L294) using a [synthetic client](../route.mjs). The client records individual consumption calls, the outcome and the item writes. It never connects to a database. The [Rattle implementation](../src/lib.rt) preserves the distinction using a consumed mask and a separate reported code.

| Buffs available | Result | Consumed | Reported |
|---|---|---|---|
| Protection only | Success | Neither | Protection |
| Protection only | Protected failure | Protection | Protection |
| Luck and protection | Success | Luck | Luck |
| Luck and protection | Protected failure | Luck and protection | Protection |
| Luck only | Success or destroyed | Luck | Luck |

Of 200,000 distinct simulated requests, 13,257 named protection without consuming it and 21,378 consumed both buffs while naming only protection. These counts describe the deliberately chosen inputs. They cannot estimate live frequencies. Whether the response should describe active benefits, consumed items or both is a product decision.

## Where the transaction ends

The [payment and sacrifice transaction](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts#L80-L94) finishes before the success roll and the [target update](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts#L148-L154). The fixture exercised two failures with a rare target, a 500-turn quote and no discount.

| Injected failure | Transaction returned successfully | Random draws | Target updated |
|---|---|---:|---|
| Sacrificial delete matched no item | No | 0 | No |
| Target update threw on a successful roll | Yes | 3 | No |

The first returned `FORGE_SACRIFICE_UNAVAILABLE`. In the second the handler reached the write after the synthetic payment and sacrifice had completed. Repeating the failed write with double luck and protection active reached the same point without a call to consume either buff. See the [saved probes](reference.json). A real deployment needs a separate assessment of what survives failures between those operations. The experiment establishes call order only. It neither persisted a charge nor tested rollback, retries or external recovery.

## Replay and proof

Both native implementations passed eight test groups and matched the [reference](reference.json) byte for byte. The [independent integer model](model.json) also matched. Each program’s O3 executable matched its checked verdict with fallback disabled. The kernel proves its numerical clauses. TypeScript equivalence is empirical. See the [bounds and exclusions](../CONTRACT.md).

| Grid | Rows | What was checked |
|---|---:|---|
| Forge | 200,000 | Two price quotes, discount, probabilities, outcome, target, sacrifice, draw and buff effects |
| Calculated drops | 112,884 | Five weight bit patterns, total, selected tier and generator calls |
| Standalone weighted selection | 55,372 | Supplied and generated draws, zero weights, equality and adjacent values |
| Discount and slot mapping | 160,056 | Cost and saturated rank, including large inputs |

The selection grid has 55,344 distinct inputs. The other three grids contain distinct inputs within each grid. The forge grid includes 27,840 directed requests and 172,160 deterministic mixed requests. It contains 38,368 unavailable legendary upgrades, 71,655 successes, 44,979 protected failures and 44,998 destroyed items. The adjusted probability was met exactly on 4,352 available attempts. Those draws failed the strict success test.

### Free, unavailable and discounted

Five surplus levels reduce an eligible upgrade price to zero. In 34,168 cases the quote was zero **and** the route still consumed a sacrificial item. In the fixture a rare upgrade with a known advanced or a standard recipe at this surplus cost zero. Missing the recipe cost 500. A rare reroll cost 150 and took four bonus draws. Rerolls at each tier were checked separately, including rejection of common items.

The price helper adds a billionth before flooring. Removing this correction changed 8,006 quotes. For example, a base of 5 with three surplus levels costs 2 instead of 1. The correction itself does not make every price exact. Six synthetic cases differed from integer fifths, starting with 100,000,000 reduced to 39,999,999 instead of 40,000,000. This example far exceeds the highest listed forge price of 1,000. No disagreement with exact fifths occurred at the listed base prices in this grid.

### A supplied random value is not always replayed unchanged

The [random helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/utils/math.ts) caps a supplied value at 0.999999999. A generated value can exceed that. With deliberately extreme weights of 2,000,000,000 common, 1 legendary and all others zero, the largest binary64 below one selects legendary when generated. Passing that very value as a roll argument selects common. The controlled replay checks both paths.

Subtraction stops when the remainder is zero or negative. A zero draw can therefore select common even with zero common weight and a positive total. This occurred on 168 directed rows. A zero **total** is different. It returned common without requesting a random value on all 28 such drop rows. These high-level and extreme-weight probes do not say which combinations appear in normal play.

### Challenges

[Ten mutations](../controls.py) changed the slot cap, the level at which the common shift saturates, equality on the first weight, clipping of generated values, empty-sum consumption, the discount epsilon, discounts for unknown recipes, upgrade equality, protection spending on success and the displayed buff. Each failed its intended return clause twice. The solver gave concrete terms for the slot cap, early shift and hidden protection. The [model witnesses](model.json) separately show changed outputs for each edit. The alternate shift and rank calculation passed the same contract and all four grids.

## Numeric upgrade benchmark

The measured request starts with resolved inputs. The game projection calls the pinned pricing and probability functions and applies the route’s remaining decisions locally. Numeric Node, Rust and Rattle compute the same thirteen fields. The benchmark excludes actual route execution, the drops and separate price grids, bonus calculation, I/O within the service, and transactions. Only calculation and output stores are timed in the warm table. Entries are median ms per 200,000 upgrades with the middle 50% in parentheses.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 22.156 (21.697–22.801) | 23.013 (22.559–23.576) |
| Numeric Node | 6.173 (6.043–6.441) | 6.671 (6.546–6.892) |
| Rust | 3.381 (3.342–3.484) | 3.804 (3.756–3.909) |
| Rattle | 4.247 (4.168–4.369) | 4.717 (4.617–4.838) |

The game projection took **5.22×** and **4.88×** the Rattle time in the two orders. Direct numeric Node took **1.45×** and **1.41×**. Rust was faster than Rattle in **128 of 128 ordered** and **128 of 128 shuffled** warm trials.

### Fresh processes

All entries are median ms except peak memory. The filesystem cache was warm. Both Node workers load pinned source using Git, and the native executables were prebuilt. Node and Rust parse whole buffers while Rattle streams lines. Total includes startup, parsing, buffer setup, first pass, checksum, output, memory sampling and exit. The complete hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit, excluding Git child processes.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 130.021 | 79.583 | 39.681 | 389.789 | 142.21 |
| ordered | Numeric Node | 129.842 | 78.053 | 13.788 | 363.863 | 141.77 |
| ordered | Rust | 0.888 | 23.473 | 3.419 | 96.927 | 21.90 |
| ordered | Rattle | 0.444 | 26.171 | 4.164 | 82.164 | 20.16 |
| shuffled | Game projection | 128.500 | 78.220 | 34.674 | 382.287 | 141.64 |
| shuffled | Numeric Node | 130.639 | 78.016 | 12.605 | 360.548 | 141.55 |
| shuffled | Rust | 0.893 | 23.760 | 3.802 | 97.243 | 21.90 |
| shuffled | Rattle | 0.448 | 26.880 | 4.662 | 84.339 | 20.16 |

Rattle had the lowest median fresh total despite Rust’s faster warm calculation. Parsing, worker layout and output differences also contribute to those totals. These numbers do not predict request latency.

### Reproducibility and cost

The [measurement code](../../measure/matched.py) used CPU 15 on a Ryzen 7 5700X3D under Ubuntu 24.04 on WSL 2. Both orders used eight groups with twelve warmups and sixteen kept passes apiece, and thirteen fresh groups with the first discarded. Worker positions and adjacent pairs were balanced. Warm passes in a process are correlated. The shuffled order used seed 20261222. All 1,896 checksums matched 617,795,313,332,871. The two probabilities each contribute the XOR of their unsigned 32-bit halves. All 168 full output files matched. [Raw series](timing.json) and [reader](check.py).

With an existing compiler and local action cache, the first [library build](build.json) took 21.52 s with a maximum process RSS of 980,356 KiB. Tests took 20.21 s. Simplification reused the existing upgrade quote and combined two flag helpers. The final library and tests took 16.09 and 17.97 s. The link took 18.43 s. The final library theorem and executable verdict actions took 3.446 and 5.208 s. The conventional Rust worker compiled in 0.601 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Build scopes and caches differ.

The kernel agent took roughly 398 s and the benchmark worker agent 82 s. The initial proof, simplification and link each passed on their first attempts. Human input was not needed to decide a rule. Total labor, token use and the cost of reliable cross-transaction recovery were not measured.
