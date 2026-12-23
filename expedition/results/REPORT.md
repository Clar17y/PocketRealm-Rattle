# The same boss HP can produce a different next action

At 325 of 1,300 HP, the Spider Nest boss qualifies for both conditional phases. The [phase selector](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidPlayerPhase.ts) checks phase three first. It skips an eligible template when that array is already the current object. If it skips phase three it can select phase two instead.

| Round | Reuse returned boss | Action | Copy through JSON | Action |
|---:|---:|---|---:|---|
| 1 | 3 | Frenzy | 3 | Frenzy |
| 2 | 2 | Mark for Death | 3 | Impale |
| 3 | 3 | Poison Spray | 3 | Poison Spray |
| 4 | 2 | Poison Spray | 3 | Death Bloom |

The [probe](../phase.mjs) uses the pinned [raid resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts). It carries forward the returned boss on each path. Only the second path serializes and parses that boss before the next call. It supplies a fresh defending participant, a fresh threat entry and controlled combat callbacks on every round. The boss's HP stayed constant. All four themes produced the same two phase sequences and different second actions. The [captured fields](reference.json) record the action IDs and identity flags.

JSON preserves the entries but recreates independent arrays. Even if two arrays contain equal actions, the resolver can see different objects after parsing. The [round service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionRoundService.ts) includes a JSON write of updated room definitions. The probe isolates that operation. It makes no claim about a live fight or a particular deployment. An in-memory port that preserves object sharing can therefore disagree with replay across a storage boundary.

## Available compositions and launchable tiers

The [generator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/expedition/roomGenerator.ts) accepts composition indices 0, 1 and 2. The [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionService.ts#L123-L139) accepts tier numbers 1, 2 and 3 and subtracts one for the generator. It first selects a theme belonging to the requested tier. All four themes in the pinned revision belong to tier one.

The [mocked launch](routes.json) supplied eligible leadership, sufficient treasury and no cooldowns. Tier one chose Wolf Pack, used 19 draws and reached the first transaction. Tiers two and three raised `NO_THEMES` without a draw or a transaction. Zero and four raised `INVALID_TIER`. A [wipe retry](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionTransitionService.ts#L175-L182) reused the theme and consumed 18 draws. The elite moved from room one to room three on the new tape. Both handlers stopped at the mocked transaction boundary.

## Shuffle coverage

| Index | Rooms | Boss position | Mobs | Draws | Labeled permutations per theme | Distinct type orders | Layout rows |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 5 | 5 | 16 | 18 | 24 | 4 | 1,168 |
| 1 | 6 | 6 | 24 | 26 | 120 | 20 | 1,588 |
| 2 | 8 | 8 | 32 | 36 | 5,040 | 420 | 21,244 |

Positions in this table start at one. The generator uses zero-based indices. The [fixture](../reference.mjs) enumerated every tuple of Fisher–Yates choices on the non-boss rooms for all four themes. This gave 20,736 layouts. Repeated trash and elite rooms collapse many labeled permutations to the same visible order. The [forward model](../model.py) checked every multiplicity. Additional cases exercise neighboring binary64 draws, both sides of the two-member roster cutoff and mixed tapes. The higher indices are direct generator tests with the available tier-one themes.

There were 24,000 layouts, 185,320 rooms, 736,608 monster instances and 827,096 draws. The final boss was always last and took no draw. The mini boss precedes its randomly selected adds. The event room uses the trash roster and carries 3% environmental damage. At the middle tier, interpolation of a one-unit count range rounds up, so those room counts already reach the upper bound. The fixture also checks HP, template map fallback, instance IDs, active effects and phase order. It alternates a missing map with a partial map and records 183,022 nonempty IDs.

## Proof and challenges

The checked [inverse calculation](../specs/Lib.antt) follows swaps from low to high to find the original room occupying each final slot. The implementation proves the final slot stays fixed. The per-room and per-mob decisions are checked independently of the complete output loop. The caller performs traversal and object assembly. A separate 100,000-row grid compared the original phase helper with an integer threshold model and both native variants. Treating every input as a fresh copy changed 2,616 phase choices.

The [alternate](../controls.py) uses a built-in minimum, reverses the two swap comparisons and combines the template identity guards. Both implementations passed seven native test groups and both grids. Thirteen changed implementations failed the intended obligations twice. Four changes produced explicit assignments and the diagnostic checker rejected 52 corrupted log samples on each run.

## Compute benchmark

The original game constructs and populates objects before projecting them to type, counts, event flags and roster codes. The timed calls omit the optional template-ID map. Numeric Node and Rust shuffle compact room arrays forward. Rattle computes the original index for each destination by reversing the swaps and checks tape bounds. All three numeric workers skip names, maps, statistics and action arrays. The numeric output is the same even though work per row differs. The table shows median ms per 24,000 layouts with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 71.300 (69.888–73.323) | 71.513 (70.130–73.124) |
| Numeric Node | 2.597 (2.543–2.763) | 2.978 (2.929–3.065) |
| Rust | 1.922 (1.880–2.005) | 2.368 (2.316–2.485) |
| Rattle | 2.556 (2.507–2.643) | 2.719 (2.659–2.819) |

The original projection took **27.90×** and **26.30×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.02×** and **1.10×**. Rust led Rattle in **127 of 128 ordered** and **117 of 128 shuffled** comparisons. Rattle and numeric Node were close on ordered input. The different shuffle strategies and object workloads prevent attributing those differences to a language alone.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Only the game worker loads the pinned game code through Git. The direct numeric Node worker skips that import. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 125.048 | 186.744 | 105.932 | 473.276 | 143.94 |
| ordered | Numeric Node | 27.029 | 170.634 | 23.625 | 284.420 | 87.49 |
| ordered | Rust | 0.867 | 32.349 | 1.916 | 73.227 | 24.80 |
| ordered | Rattle | 0.433 | 26.424 | 2.561 | 47.132 | 14.88 |
| shuffled | Game projection | 128.383 | 187.418 | 102.469 | 477.241 | 144.80 |
| shuffled | Numeric Node | 27.860 | 172.938 | 19.524 | 281.154 | 86.87 |
| shuffled | Rust | 0.880 | 32.466 | 2.352 | 73.630 | 24.77 |
| shuffled | Rattle | 0.457 | 26.926 | 2.801 | 48.108 | 14.88 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 3,328,573. The checksum adds the integer counts, flags, types and roster codes. All 168 full output files matched. [Raw data](timing.json) and [reader](check.py).

The comparison is weighted toward the largest composition. Shuffling changes the order of whole requests, preserving each internal sequence of draws. Rattle led the fresh totals. Parsing, worker layouts and output costs also contribute to that ordering.

## Development cost

The [first library and test runs](build.json) passed in 20.89 and 20.03 s with a prebuilt compiler and action cache. The first checked link took 16.25 s. Simplifying the bounded parser and the shuffle-index helper retained all outputs. The final link took 17.37 s, with a 3.526 s library theorem action and 5.035 s replay verdict action. Rust compiled in 0.585 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Compilation scopes differ.

The kernel, replay, benchmark and service fixture authors took about 474, 312, 131 and 119 s including waits. Timings overlap and exclude orchestration and review. No actual guild, account, treasury or timer was used.
