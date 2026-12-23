# One extra point of healing can kill the healer

A healer has 20 HP and no initial threat. Their patient has 100 threat and is defending. Heal Ally restores up to 300 HP. The boss then deals 100 physical damage to the highest live threat holder. The patient can absorb the blow and survive. The healer cannot.

The patient’s HP reaches 1,000 before the attack in every case below. The game gives the healer half a point of threat for each point **actually restored**. Increasing the patient’s starting HP by one changes who gets hit.

| Patient starts at | HP restored | Healer threat | Healer first in table | Patient first in table |
|---|---:|---:|---|---|
| 801 | 199 | 99.5 | Patient | Patient |
| 800 | 200 | 100.0 | Healer | Patient |
| 799 | 201 | 100.5 | Healer | Healer |

With the healer first, moving the patient from 801 to 800 HP turns a safe 199-point heal into a lethal 200-point heal. If the patient gets hit they finish on 935 HP and the healer keeps 20. If the healer gets hit they finish on zero and the patient keeps all 1,000. See [the six game results](reference.json) at rows 120,199 through 121,404.

## Every tie on a bounded grid

The [fixture](../reference.mjs) used all 301 possible whole amounts of missing HP from zero through 300 and all 301 half-point values of initial patient threat from zero through 150. For each combination it reversed the order of the two participants and the corresponding threat entries, retaining the heal recipient by role. No taunts, other effects or armour affected these encounters.

Of **90,601 pairs**, exactly **301** changed target. They were the diagonal where the patient’s existing threat equaled the healer’s earned threat. The boss attacked the healer in 45,451 rounds with the healer first, and 45,150 with the healer second. The [independent check](../model.py) reproduced every field and separately predicted the target and death from the inequality. The [counts](model.json) describe this constructed grid. The frequency of ties in actual parties depends on play and stored state.

The result follows from two different parts of the game. The [healing phase](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/combatHelpers.ts#L127-L182) gives credit after applying the cap. The [target selector](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/threatSystem.ts) replaces the current winner only for a strictly higher score. The earlier entry therefore survives a tie. Table order is part of the input to a replay.

## From individual steps to a checked round

The [formal model](../specs/Lib.antt) specifies the entire party and result list. It combines independently checked action selection, attacks, armour, ordered healing and threat with a new proof of the full computation.

- The opening pass chooses each actor’s effective action. An ordinal counts actual attacks, including misses. Forced dice do not request an independent hit draw. Only hits consume damage and critical calls. The pass continues through the party after a lethal hit.
- The [ordered healing operation](../../healing/README.md) reads HP after all earlier casts. The next pass builds the pre-expiry scores for living participants. It preserves the actual gain for each caster and the final HP for each recipient.
- The closing pass applies the boss response and reports targeting separately from damage. Counter and Ward can block a selected target without consuming a damage callback. An expiring taunt still affects this round. Every participant advances, even one already dead.

The [adapter](../replay/src/main.rt) checks input bounds and writes the original projection. The earlier worker and both complete versions matched the game and the independent model on 24,000 original rounds, 505 health-potion cases, 4,032 upper-bound cases and 181,202 new order cases. That is **209,739 rounds**. There are 15,449 continuations on the original grid. The theorem covers one transition. Running the output through the next call is replay evidence. The [old potion assumption](../../boss/results/REPORT.md) still changes 183 original records.

## Whole rounds on the original comparison grid

The timed grid is the original 24,000 rounds. Every program consumes the same inputs and emits the same projection. The [earlier Rattle worker](../../boss/replay/src/main.rt) calls verified steps from a sequence of loops and reuses temporary arrays across rounds. The [new worker](../replay/src/main.rt) calls a verified composition that uses recursive passes and initializes small fixed buffers per party. The two executables also organize their records differently.

Each row shows median milliseconds per 24,000 rounds. Parentheses contain the middle 50% of warm passes. The [game panel](timing.json) ran first. The [numeric panel](numeric.json) replaced the game with a numeric Node control while keeping the same three compiled workers.

| Panel | Worker | Ordered | Shuffled |
|---|---|---:|---:|
| Game | Game projection | 107.330 (104.438–111.248) | 112.906 (110.349–115.513) |
| Game | Rust | 4.179 (4.072–4.356) | 4.469 (4.353–4.722) |
| Game | Rattle step | 4.084 (3.969–4.260) | 4.342 (4.244–4.476) |
| Game | Rattle round | 7.501 (7.242–8.103) | 7.781 (7.461–8.174) |
| Numeric | Numeric Node | 12.371 (12.124–12.627) | 12.896 (12.550–13.139) |
| Numeric | Rust | 4.144 (4.052–4.258) | 4.438 (4.350–4.563) |
| Numeric | Rattle step | 4.008 (3.960–4.138) | 4.314 (4.229–4.467) |
| Numeric | Rattle round | 7.383 (7.208–7.580) | 7.707 (7.489–7.871) |

The Node ratio compares the Node worker in that panel with the full Rattle worker. A positive percentage means the full worker took longer than the previous step-based Rattle worker. The last column counts paired passes won by the full version.

| Panel | Order | Node / full | Full time vs step | Full faster than step |
|---|---|---:|---:|---:|
| Game | ordered | 14.31× | +83.7% | 5/128 |
| Game | shuffled | 14.51× | +79.2% | 2/128 |
| Numeric | ordered | 1.68× | +84.2% | 0/128 |
| Numeric | shuffled | 1.67× | +78.6% | 0/128 |

The full version took 78.6–84.2% longer than the earlier Rattle worker and beat it on seven of 512 paired passes. Numeric Node took 1.67–1.68 times as long as the full worker, which beat it on all 256 paired passes. The earlier Rattle worker had the shortest warm median across both panels and orders. Different memory layouts, traversal and temporary storage mean we cannot attribute the gap to verification itself.

### Fresh processes

Median milliseconds except for peak memory. The filesystem cache was warm. Total includes startup, parsing, buffer setup, the first pass, checksum, output, memory sampling and exit. The full output comparison follows shutdown. Peak is the individual worker's Linux VmHWM after output and before exit. Git child processes are excluded. Both Node modes load the pinned game modules. The native workers were already compiled.

| Panel | Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---|---:|---:|---:|---:|---:|
| Game | ordered | Game projection | 234.224 | 319.074 | 563.658 | 1246.352 | 349.59 |
| Game | ordered | Rust | 0.849 | 23.398 | 4.118 | 86.774 | 17.63 |
| Game | ordered | Rattle step | 0.433 | 20.407 | 4.031 | 58.220 | 15.91 |
| Game | ordered | Rattle round | 0.426 | 27.077 | 7.359 | 67.119 | 17.24 |
| Game | shuffled | Game projection | 232.058 | 339.858 | 546.612 | 1262.007 | 349.43 |
| Game | shuffled | Rust | 0.841 | 22.636 | 4.314 | 85.755 | 17.64 |
| Game | shuffled | Rattle step | 0.446 | 20.638 | 4.483 | 59.252 | 15.93 |
| Game | shuffled | Rattle round | 0.431 | 26.496 | 7.740 | 65.770 | 17.25 |
| Numeric | ordered | Numeric Node | 232.075 | 87.914 | 75.320 | 502.774 | 139.11 |
| Numeric | ordered | Rust | 0.857 | 23.132 | 4.095 | 85.195 | 17.63 |
| Numeric | ordered | Rattle step | 0.417 | 19.792 | 4.281 | 58.074 | 15.91 |
| Numeric | ordered | Rattle round | 0.426 | 25.935 | 7.518 | 65.211 | 17.24 |
| Numeric | shuffled | Numeric Node | 235.785 | 89.798 | 43.683 | 472.315 | 140.75 |
| Numeric | shuffled | Rust | 0.878 | 22.601 | 4.472 | 87.082 | 17.64 |
| Numeric | shuffled | Rattle step | 0.427 | 20.878 | 4.354 | 58.983 | 15.92 |
| Numeric | shuffled | Rattle round | 0.431 | 25.950 | 7.495 | 66.653 | 17.25 |

The earlier worker had the lowest median fresh total and peak memory across both panels and orders. Rust computed the warm batch faster than the new complete version, but had a longer fresh-process total. Process results depend on parsing, output representation and initialization. They do not estimate service latency.

### How to read the panels

The [driver](../../measure/phase_benchmark.py) used [balanced rotations](../../measure/matched.py) on Linux CPU 15, Ubuntu 24.04 under WSL 2, Ryzen 7 5700X3D. Each panel ran in original order and then shuffled with seed 20261222, moving whole input and answer pairs together. At each order, eight process groups ran twelve discarded and sixteen retained passes each. Thirteen fresh groups ran with the first discarded. Positions and immediate neighbors were balanced. Passes within a process are correlated. Each panel separately matched all 1,896 checksums of 661,928,085 and 168 output files. The [reader](check.py) checks the tables and common source and executable hashes.

## Verification and engineering effort

The first model failed to compile after 15.63 seconds. Supplying four tuple types fixed that problem without changing the equations. The next build stopped at three missing recursion measures and a test helper bound. We added the [measures](../proofs/Invariants.antt) and strengthened the helper’s precondition. The first six test groups passed. After adding two more coupled cases, library and test commands took 18.59 and 23.55 seconds. All eight [groups](../src/tests.rt) passed.

The checked O3 link took 20.03 seconds with 1,381,292 KiB peak memory. Library and test theorem actions took 8.11 and 10.19 seconds, the adapter theorem 5.92 and the verdict 5.87. These actions overlap and use cached dependencies. Rust compilation took 0.97 seconds with different checks. The [build record](build.json) separates the formal model task (199 seconds), implementation tasks (960 and 252 seconds) and replay adapter (283 seconds). These include time waiting for the shared lab and exclude host work and review.

A quoted function signature in a documentation comment exposed a bug in the [mutation helper](../../measure/mutations.py). It searched from the first mention of a function name. The repair locates one top-level declaration and restricts the edit to its body. Four [regression tests](../../measure/test_mutations.py) cover missing and ambiguous declarations, comments and changes outside the target. All 638 earlier literal edits examined produced identical source changes. The earlier failed attempt generated no evidence about game behavior.

All three O3 executables matched their verdict files. The [equivalent version](../controls.py) skips the damage calculation when there is no unblocked attack and inverts the death test. It satisfied the same postcondition. All 21 deliberate faults failed the required exact-result obligation twice. The solver gave no concrete counterexample for these changes. A failed proof by itself does not establish a gameplay difference. The [earlier potion replay](../../boss/results/REPORT.md) gives a separate observable example. We also checked 84 corrupted diagnostics, signed zero, adjacent draws on either side of 0.5 and 35 malformed requests.

[Reproduction instructions](../README.md).
