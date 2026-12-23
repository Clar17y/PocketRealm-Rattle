# Two casters, the same mana and half the healing

**Two Heal Ally casts restored 60 HP in one order and 30 HP in the other.** The [pinned raid resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts#L209-L231) spent the same mana in both runs. The [new proof](../specs/Lib.antt) covers the ordered healing phase, including how one heal changes who receives the next.

## Why the second heal can disappear from the log

Four players each have a maximum of 100 HP. A and B start full. C and D start at 70 and defend. A has explicitly selected C. B uses automatic targeting, which picks the first eligible ally with the lowest **current** HP. Each [Heal Ally](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/combatActionDefinitions.ts#L395-L405) can restore 30 HP.

| Order | First heal | Second heal | Final HP of C and D | Threat gained by A and B | Logged heals |
|---|---|---|---|---|---:|
| A then B | A fills C | B picks D and fills D | 100 and 100 | 15 and 15 | 2 |
| B then A | B breaks the tie in favor of C | A keeps C as the target and restores zero | 100 and 70 | 0 and 15 | 1 |

The [raid probe](../raid.mjs) swapped only the two casters in the participant array. Player IDs, threat table order, the two defenders and the recorded enemy miss were held fixed. Both casters went from 100 mana to 70 after the 35-point cost and five-point regeneration. The second run has only one healing log entry because the logger skips nonpositive amounts. The other cast still incurred its cost. See the two [saved traces](reference.json).

## How much depends on the initial HP?

The [game fixture](../reference.mjs) ran the pure helper in both orders at every ordered pair of C and D starting HP from 1 to 100. The casters stayed full, all caps were 100 and both spells used 30%. The [independent model](../model.py) checked the complete results and also calculated the final HP by directly applying two capped additions.

| Result of putting the manual healer first | Pairs |
|---|---:|
| More total HP restored | 1,335 |
| Equal total, different distribution | 1,200 |
| Same final HP for both recipients | 7,465 |
| Less total HP restored | 0 |

The 70/70 pair was the only one with a 30-point difference. With C and D at one HP, the final values are 31/31 or 61/1. Both orders restore 60 HP. A total alone would miss that one defender remained at one HP. The [gap distribution](model.json) covers this specific four-player configuration. Only the two 70/70 examples were run through the full raid. Different spells, caps, party members or manual choices can change the result.

## The state carried into the next call

A skipped participant retains its old healing amount and target. A self-heal updates the amount but leaves the previous ally target untouched. An ally heal stores its target even when there is no change. The [old-state example](reference.json) also targets a player at 120 HP with a cap of 100. Even a zero-amount spell clamps that player to 100. The caster's recorded healing becomes −20 and its threat falls from 1.5 to −8.5 points.

In 2,048 pairs of synthetic calls we copied forward the first HP, recorded targets, healing amounts and threat balances, then supplied the next actions and threat membership. Summing the second call's final healing fields disagreed with the actual HP change in 1,861 cases. This is a risk for a caller that reuses state. The [raid](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts#L85-L108) and [boss](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/bossRoundResolver.ts#L125-L143) resolvers initialize fresh healing credit.

## Proof boundary

The [kernel](../src/lib.rt) initializes all HP entries and processes casters in input order. It checks manual eligibility against the original HP and automatic selection against the updated HP. It returns the final HP and five fields per caster, including separate positive and negative parts for healing and half-point threat. An earlier caster can receive HP after acting. The final result has to include that later update.

The [contract](../CONTRACT.md) assumes unique identities, a matching player order and at most one corresponding threat entry. The caller converts IDs and matches entries. The fixture reverses the game threat table to check that resolution follows player identity. The theorem covers the resulting numbers. Cost, log filtering, string identity, timer preservation, the [potion fallback](../../support/results/REPORT.md) and combat after this phase have separate observations.

The actual [threat table](../game.mjs) uses points. Its numeric representation stores half points, so an odd HP gain can be recorded exactly.

The earlier grid has 30,000 groups and 147,096 participants. The supplemental grid adds 24,099 groups and 102,510 participants, including the order experiment, repeated calls, empty and 4,096-member cases. Both the normal implementation and an [alternative](../controls.py) that computes every lowest-HP scan passed the same seven groups, whole-program O3 checks and all replay rows. The earlier step worker also matched its original grid. Each of 16 deliberate faults failed the intended proof obligation in both runs, including a stale HP read, a missing recipient write and clearing the old target on a self-heal. The diagnostic checker refused 64 damaged logs per run. These are rejected proofs. The solver printed no concrete witnesses for these 16 failures.

## What the extra work costs

The [game path](../../support/game.mjs) restores the prebuilt objects, constructs the live-ID set, performs object lookups and serializes six numeric fields into a buffer. Numeric Node, Rust and both Rattle implementations use resolved indices and threat membership. The earlier Rattle worker initializes its own scratch HP and output records, loops through the proved single-step functions and copies the final HP back. The new worker initializes the HP slice inside the theorem and produces separate HP and credit slices. Its input records include three additional fields set to zero. The supplemental rows and full raid probes are outside these timings.

Each row shows median milliseconds per 30,000 original parties. Parentheses contain the middle 50% of warm passes. The [game panel](timing.json) ran first. The [numeric panel](numeric.json) replaced the game with a numeric Node control while keeping the same three compiled workers.

| Panel | Worker | Ordered | Shuffled |
|---|---|---:|---:|
| Game | Game projection | 23.065 (22.520–24.209) | 24.150 (23.412–25.247) |
| Game | Rust | 2.075 (2.021–2.152) | 2.146 (2.093–2.229) |
| Game | Rattle step | 2.055 (2.001–2.158) | 2.150 (2.099–2.257) |
| Game | Rattle phase | 2.594 (2.521–2.704) | 2.670 (2.621–2.785) |
| Numeric | Numeric Node | 4.656 (4.568–4.785) | 4.960 (4.849–5.243) |
| Numeric | Rust | 1.993 (1.966–2.048) | 2.149 (2.087–2.250) |
| Numeric | Rattle step | 1.995 (1.951–2.072) | 2.159 (2.101–2.332) |
| Numeric | Rattle phase | 2.474 (2.435–2.594) | 2.663 (2.581–2.794) |

The Node ratio compares the Node worker in that panel with the full Rattle worker. A positive percentage means the full worker took longer than the previous step-based Rattle worker. The last column counts paired passes won by the full version.

| Panel | Order | Node / full | Full time vs step | Full faster than step |
|---|---|---:|---:|---:|
| Game | ordered | 8.89× | +26.2% | 3/128 |
| Game | shuffled | 9.05× | +24.2% | 0/128 |
| Numeric | ordered | 1.88× | +24.0% | 0/128 |
| Numeric | shuffled | 1.86× | +23.3% | 1/128 |

**The new implementation took 23.3–26.2% longer than the earlier Rattle worker.** It beat that worker on four of 512 paired passes. Rust also had lower warm medians than the full kernel in all four comparisons. The two Rattle programs differ in record width, memory access and control flow. This comparison cannot isolate a runtime cost of formal verification.

### Fresh processes

Median milliseconds except for peak memory. The filesystem cache was warm. Total includes startup, parsing, buffer setup, the first pass, checksum, output, memory sampling and exit. The full output comparison follows shutdown. Peak is the individual worker's Linux VmHWM after output and before exit. Git child processes are excluded. Both Node modes load the pinned game modules. The native workers were already compiled.

| Panel | Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---|---:|---:|---:|---:|---:|
| Game | ordered | Game projection | 232.515 | 358.832 | 60.733 | 745.215 | 301.56 |
| Game | ordered | Rust | 0.912 | 15.523 | 2.011 | 44.206 | 11.80 |
| Game | ordered | Rattle step | 0.437 | 18.285 | 1.964 | 37.692 | 12.43 |
| Game | ordered | Rattle phase | 0.445 | 22.862 | 2.792 | 42.809 | 15.79 |
| Game | shuffled | Game projection | 232.933 | 340.900 | 64.408 | 701.676 | 248.60 |
| Game | shuffled | Rust | 0.880 | 15.911 | 2.111 | 44.660 | 11.76 |
| Game | shuffled | Rattle step | 0.446 | 18.520 | 2.107 | 37.969 | 12.43 |
| Game | shuffled | Rattle phase | 0.437 | 23.187 | 2.899 | 42.720 | 15.79 |
| Numeric | ordered | Numeric Node | 232.290 | 86.639 | 20.236 | 397.947 | 119.92 |
| Numeric | ordered | Rust | 0.897 | 15.935 | 2.046 | 45.030 | 11.83 |
| Numeric | ordered | Rattle step | 0.433 | 18.611 | 2.037 | 37.451 | 12.43 |
| Numeric | ordered | Rattle phase | 0.451 | 23.263 | 2.925 | 43.333 | 15.79 |
| Numeric | shuffled | Numeric Node | 227.025 | 80.718 | 12.252 | 379.093 | 119.49 |
| Numeric | shuffled | Rust | 0.915 | 16.317 | 2.143 | 45.752 | 11.79 |
| Numeric | shuffled | Rattle step | 0.431 | 18.924 | 2.104 | 38.507 | 12.43 |
| Numeric | shuffled | Rattle phase | 0.444 | 22.558 | 2.932 | 43.117 | 15.79 |

The full worker also had higher peak memory than the earlier worker in every comparison. Process results depend on parsing, output representation and initialization. They do not estimate service latency.

### How to read the panels

The [driver](../../measure/phase_benchmark.py) used [balanced rotations](../../measure/matched.py) on Linux CPU 15, Ubuntu 24.04 under WSL 2, Ryzen 7 5700X3D. Each panel ran in original order and then shuffled with seed 20261222, moving whole input and answer pairs together. At each order, eight process groups ran twelve discarded and sixteen retained passes each. Thirteen fresh groups ran with the first discarded. Positions and immediate neighbors were balanced. Passes within a process are correlated. Each panel separately matched all 1,896 checksums of 975,498,089 and 168 output files. The [reader](check.py) checks the tables and common source and executable hashes.

## Verification effort

The [build record](build.json) includes a failed test-vector bound after 19.83 seconds. Fixed-size arrays in the maximum test kept the kernel and rule unchanged. Seven native groups passed after the library and test commands took 17.10 and 23.07 seconds. A local launcher failed before compilation, then the adapter failed after 14.10 seconds on a row-number increment. Guarding the dump index with the benchmark size produced a successful 18.00-second link at 1,391,920 KiB peak. The library and initial test theorem actions took 4.00 and 6.68 seconds, the replay theorem 4.92 and the final verdict 5.64 seconds. These actions can overlap and reuse cached dependencies. Rust compiled in 0.74 seconds with different assurance.

The library author took about 493 seconds and the replay author 445 seconds including shared lab waits. The replay author stopped at the launcher error. Those times exclude the host's repairs, test cleanup, fixture generation, measurements, reporting and review. No human code repair was needed. [Reproduction](../README.md).
