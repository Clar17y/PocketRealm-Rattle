# When the event comes first

A Weak monster starts with 85 HP. The event multiplier is 1.5 and the Weak multiplier is 0.6. The [direct combat path](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/startRouteService.ts#L159-L162) rounds the event-adjusted HP to 128 before flooring the prefix result to **76**. The [encounter path](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatCore.ts#L510-L527) floors the prefix result to 51, then rounds 76.5 to **77**.

We called the original functions in both orders on 6,600 synthetic cases. These combine 11 prefix states including none, HP from 1 to 200 and three event multipliers applied to both HP and damage. The starting damage range was always 5–13. Before role adjustments, order changed HP in 2,259 cases, a damage bound in 3,400 and the first generated spell’s damage in 1,800. Those last two comparisons repeat the same damage inputs for each HP value. They show sensitivity to order, without estimating incidence in the game.

### Spell creation has its own timing

A Shaman with those damage bounds and a 1.5 event factor gets the following [intermediate values](reference.json).

| Applied first | Resulting damage bounds | First generated bolt |
|---|---|---:|
| Event | 6–16 | 13 |
| Prefix | 6–15 | 8 |

The second order creates the bolt from 4–10 before the event changes damage. Updating the bounds leaves that spell untouched. In the encounter projection, we next applied the original trash-role modifier and built the role action template. The raid combatant received a single `boss_magic_attack` targeting one opponent. The generated bolt is an intermediate value. This experiment does not claim it is cast or applies either damage value in a live encounter.

## Selection and scaling

The [selector](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/mobPrefixes.ts) subtracts the no-prefix weight of 100 first and continues on equality. The ten prefixes add another 56. Of 100,000 stat rows, 63,925 had no prefix. These rows include directed cases and cannot estimate the configured distribution.

The first sweep tested each rounded quotient of cumulative weight over 156 and its immediate neighbors. For 135, 149 and 154 the preceding binary64 draw already selects the later prefix because multiplication by 156 rounds up to the boundary. A separate 50-row grid now tests two values on **each** side and the quotient itself for all ten transitions. This covers the last draw selecting the preceding prefix and the first draw selecting the next one in every case.

Rounding the multiplier to binary64 matters before the floor. On row 69, Weak defence is `floor(90 × 0.7)`. The product is 62.99999999999999, so the game returns 62. Evaluating the decimal percentage as 70/100 exactly gives 63. Across the eight integer fields, the rational control changed 1,254 fields in 1,046 rows. The [Python model](../model.py) uses independently tabulated integer coefficients and compares both evaluation orders. Raw bounds are deliberately sometimes inverted. A known prefix enforces an ordered range, while the unprefixed branch simply copies both inputs.

## Which spell survives?

A recognized prefix merges its own spells before the base list, removes invalid and nonpositive rounds, sorts stably by round, then keeps the first action for each round. Even a prefix with no spells can therefore change the base list. Null or an unrecognized key leaves the original list in place. The periodic defaults are Shaman every three rounds from round three, Venomous every four from round two and Spectral every two from round two. A generated spell can occur at round 100. A later base spell can still remain in the merged list.

The priority grid had seven collisions won by a generated spell and nine cases where the first of two round-three base spells survived. A separate 4,096-entry case placed the only valid base action last. The checked lookup distinguishes a generated action, a retained one-based base index and no action. It does not sort the entire list.

## What matched

Both checked O3 variants and the independent model agreed on all five [grids](../grids.sha256).

| Projection | Rows | Evidence |
|---|---:|---|
| Selected prefix and stats | 100,000 | Draw, eight integer stats, type, drop multiplier bits and spell summary |
| Boundary supplement | 50 | Full stat projections around each weighted transition |
| Spell position | 50,000 | Count, round and damage, including out-of-range indices and disabled schedules |
| Priority query | 1,031 | Generated flag and original position, including placeholders for invalid rounds |
| Encounter conversion | 50,000 | Both HP pairs, attack, accuracy, defences, evasion, speed, damage and optional critical values with separate presence flags |

The first 6,600 conversions come from the encounter-order experiment. The fixture separately checks the slot-based ID, name, role, template identity and initial empty effects. Encounter conversion sets dodge to zero and preserves evasion, with speed ten. This differs from the [ordinary monster conversion](../../damage/README.md), which stores evasion in dodge and sets speed to zero. The two paths can agree on avoidance but differ on initiative.

The [alternate](../controls.py) combines type and schedule guards and uses an explicit conditional maximum. Seven test groups passed for both variants. Sixteen deliberate changes failed their intended obligations on two runs. Six changes produced concrete solver assignments, including two failed clauses for an unnormalized upper damage bound. The classifier rejected 64 altered diagnostics on each run.

## Compute benchmark

The game path constructs a monster object, substitutes one random draw, calls the original selector and prefix helper, and projects the results. The game constructs and sorts spell objects. The three numeric paths compute only the returned summary of the generated schedule. All start without base spells and return the same fifteen fields, including the selected key code, drop rate bits, count, first round, last round and damage. The game also builds names and checks the draw count. The table shows median ms per 100,000 rolls and stat projections with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 31.253 (30.332–32.458) | 30.776 (30.086–31.800) |
| Numeric Node | 3.031 (2.970–3.222) | 3.088 (2.998–3.213) |
| Rust | 1.408 (1.386–1.465) | 1.416 (1.393–1.462) |
| Rattle | 2.417 (2.364–2.576) | 2.444 (2.365–2.569) |

The original projection took **12.93×** and **12.59×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.25×** and **1.26×**. Rust led in **128 of 128 ordered** and **128 of 128 shuffled** comparisons. Its numeric work and Rattle’s are closer in scope to numeric Node than to the original object-producing path.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 137.502 | 69.061 | 60.287 | 370.547 | 117.11 |
| ordered | Numeric Node | 140.000 | 71.319 | 10.844 | 316.944 | 116.12 |
| ordered | Rust | 0.891 | 27.909 | 1.417 | 71.484 | 14.45 |
| ordered | Rattle | 0.440 | 20.841 | 2.437 | 54.557 | 11.02 |
| shuffled | Game projection | 139.848 | 67.142 | 59.211 | 366.706 | 117.12 |
| shuffled | Numeric Node | 141.044 | 69.644 | 12.186 | 323.360 | 116.18 |
| shuffled | Rust | 0.863 | 28.022 | 1.407 | 71.377 | 14.44 |
| shuffled | Rattle | 0.452 | 21.114 | 2.432 | 54.818 | 11.02 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 128,144,294,197,866. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

The ratio against the game includes object construction, draw dispatch and spell list materialization. The result cannot isolate an effect of the language or of formal verification. Rust led the warm medians and Rattle led the fresh totals.

## Development cost

The [initial 33.69 s library attempt](build.json) rejected test helper arithmetic and a call without sufficient damage bounds. The tests needed explicit bounds on neighboring bits, arguments and a conversion. The checked kernel was unchanged. The next library and test runs took 13.98 and 19.92 s. The first O3 link failed after 18.99 s because the parser did not expose its bounds in its result contract. Adding the range guarantee let the replay link pass in 17.38 s. The final library theorem and replay verdict actions took 3.568 and 5.305 s.

Review also identified a test example that floored an event update. We changed it to the 85 HP example above, with both positive halves rounded up. Running both native test targets, links and all five replays after that change and the boundary supplement took 42.48 s. The original four input and answer pairs, measured sources and benchmark binary remained byte-identical.

Rust compiled in 0.638 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Build scopes and cache hits differ. The kernel, replay and benchmark authors took about 616, 423 and 88 s including waits for other lab work. These overlapping durations exclude orchestration and review. No production data or deployment was involved.
