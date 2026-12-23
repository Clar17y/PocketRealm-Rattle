# How a 9.52% exit preview becomes 86.74%

The pinned [estimate handler](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/exploration/estimate.ts#L42-L70) reads the zone’s base exit chance. The [start service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L190-L201) first checks for undiscovered neighbors. If there is one, it scales the rate using exploration progress. Both paths were exercised on the same synthetic wild zone with base chance 0.001, zero tax, neutral events, no tracking and 100 turns.

| Progress | Unknown neighbors | Preview | Start rate per turn | Chance implied by start inputs | Draws used |
|---|---:|---:|---:|---:|---:|
| 50% | 1 | 9.52% | 0.001 | 9.52% | 501 |
| 75% | 1 | 9.52% | 0.00575 | 43.82% | 402 |
| 100% | 1 | 9.52% | 0.02 | 86.74% | 402 |
| 100% | 0 | 9.52% | disabled | 0.00% | 500 |

The last column counts calls on **one recorded tape**. The probability column applies the original cumulative formula to the observed simulation arguments. The [probe](../routes.mjs) uses unmodified route sources with mocked data, permission, tier and other service dependencies. It stops at the handoff to outcome processing. A successful roll can still be subject to connection thresholds and other rules afterwards. These values cannot predict the rate of persisted discoveries.

Prospecting also changes the inputs. The preview returned 13.94% for an encounter site and 4.88% for a resource node. On the prospecting request the start service multiplied the site rate by one third and the resource rate by three. The implied percentages switched places. Both handlers agreed on the Champion cache override. [All six cases](routes.json).

## The next draw changes meaning

The tape starts with `[0.5, 0.001, 0.001, 0.00021, 0.004, 0.00005]` and continues with 0.5. With an active exit check, 0.004 tests that exit. The 0.00005 tests event discovery and succeeds. Without an eligible neighbor the event gets 0.004, which fails, and the next turn starts with 0.00005. That produces an ambush. The first turn’s same four ordinary checks were unchanged.

The [model](../model.py) also tried always advancing six positions per turn. It still disabled repeat discoveries, but wasted slots belonging to disabled checks. That changed one or more outcomes in 1,692 of 4,096 sessions and 25,396 of 213,480 turns. The first difference was the no-neighbor case above. The test mix deliberately includes elevated rates, threshold neighbors and all combinations of three draws around each of six cutoffs. It is unsuitable for inferring player incidence.

## Verification and replay

The [pinned engine](../reference.mjs), [independent model](model.json) and two checked O3 implementations matched these grids using the recorded V8 power for cumulative probabilities.

| Test | Rows | Compared outputs |
|---|---:|---|
| Linked exploration tapes | 4,096 | Every turn mask, 1,087,043 draws consumed in total and both final eligibility flags |
| Travel | 1,024 | 104,625 turns and 4,224 ambushes |
| Rates and expected counts | 40,000 | All five binary64 rates, exit gate and two expectations |
| Cumulative probability | 200,098 | Branch, rounded base, exponent and result with the recorded power |
| Turn validation | 2,512 | Integer check followed by minimum and maximum reasons |

The six tape bits encode ambush, site, resource, cache, exit and event in that order. In 183 sessions both one-time events occurred on the same turn. In 15 the exit came first, and in 163 the event came first. The longest directed no-success tape needed 15,000 draws. A separate all-success first turn cut the three-turn total to 14 calls. The checked [transition](../specs/Lib.antt) guarantees the two successor flags, each outcome and 4–6 draws. The adapter’s repeated calls and the ordered list projection were checked by replay. The other 3,735 sessions had at most one of the two discoveries.

The numeric rate grid reconstructs intermediate rates from the pinned constants and options. It compares the original estimator's outputs with the five separate cumulative calls. The legacy scalar form was compared on 3,572 compatible requests. In 867 rows the scaled exit rate exceeded one. The simulator uses a strict comparison while the cumulative helper returns one for that rate on a positive turn count.

## Power differences also occur with integer exponents

Of the 200,098 cumulative rows, 190,068 took the power branch. [Native comparison](native.json) found 72 powers with different bits. Subtracting the result from one absorbed 55 differences. The remaining 17 changed five ambush probabilities, seven site probabilities, three resource probabilities, one cache probability and one exit probability. These rows exercise previews. The simulation itself compares each draw with a per-turn rate and never calls the cumulative power.

At eight turns and a 0.00375 ambush rate the original returns 0.029609189323677287 and Rattle returns 0.0296091893236774. For the 72 disagreements we raised the exact rational value of the already rounded binary64 base to the integer exponent and converted it back to binary64. The rounded answer agreed with V8 on 35 and with Rattle on 37. This control isolates exponentiation. It keeps the rounding of the original base subtraction. On 572 positive-probability rows even that first subtraction rounded to one and the final result was zero. The set includes deliberate subnormal inputs.

The [alternate](../controls.py) reverses the validation branch order after the integer test, selects the event slot by the opposite guard and regroups the cursor arithmetic. It produced identical native and recorded outputs. Fourteen single changes failed their exact proof goals twice, covering rates, overrides, scaling, bounds, draw and effect order, disabled states, travel and preview arithmetic. The diagnostics gave no concrete solver assignments. The classification checks rejected 56 altered logs on each run.

## Compute benchmark

The original engine constructs and sorts objects. The game worker supplies draws through a scoped callback and converts returned events into masks. The other three calculate the masks directly. Each program computes scaling, rates and transitions on every pass. Sessions are shuffled as units and the draw order within each session stays intact. The table shows median ms per 4,096 sessions (213,480 turns) with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 6.941 (6.725–7.306) | 7.033 (6.813–7.351) |
| Numeric Node | 1.172 (1.129–1.253) | 1.284 (1.246–1.353) |
| Rust | 0.649 (0.624–0.694) | 0.678 (0.646–0.736) |
| Rattle | 0.812 (0.788–0.843) | 0.844 (0.808–0.892) |

The game projection took **8.55×** and **8.33×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.44×** and **1.52×**. Rust led Rattle in **122 of 128 ordered** and **121 of 128 shuffled** paired samples. Both native implementations led numeric Node on the median. Correctness alone did not require the cost of allocating and sorting event objects.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 120.440 | 338.985 | 30.093 | 521.228 | 129.53 |
| ordered | Numeric Node | 119.510 | 340.271 | 7.637 | 494.181 | 134.13 |
| ordered | Rust | 0.849 | 52.144 | 0.723 | 60.723 | 36.89 |
| ordered | Rattle | 0.452 | 39.127 | 0.848 | 44.391 | 15.36 |
| shuffled | Game projection | 122.622 | 335.355 | 19.951 | 504.557 | 133.72 |
| shuffled | Numeric Node | 119.442 | 342.293 | 5.685 | 496.762 | 132.83 |
| shuffled | Rust | 0.866 | 53.424 | 0.710 | 61.928 | 36.95 |
| shuffled | Rattle | 0.431 | 39.328 | 0.904 | 44.826 | 15.35 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 1,307,279. The checksum adds the integer masks, final eligibility flags and draws consumed. All 168 full output files matched. [Raw data](timing.json) and [reader](check.py).

The fresh totals favor Rattle. Each input reserves six slots per turn including unused values. A live simulator could instead generate values on demand. The costs of the database and downstream handlers were excluded.

## Development effort

The [library, tests and link](build.json) took 21.23, 20.53 and 19.34 s with an existing compiler and disk cache. The library theorem action took 3.598 s and the replay verdict took 5.380 s. The library passed all five test groups on the first attempt. The O3 adapter passed on its first link. The Rust control compiled in 0.611 s using rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. The build scopes differ.

The kernel, replay, benchmark and service fixture authors took about 413, 321, 88 and 151 s respectively. These times include tool waits and overlap. Orchestration and review time were unmeasured. The preview discrepancy is a gameplay question. This offline study preserves both calling conventions.
