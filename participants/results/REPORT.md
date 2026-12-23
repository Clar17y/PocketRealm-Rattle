# Array order decides the next action

**Sorting a template before calling the game changed the action ID for 14,152 of 70,105 living participants.** The [pinned helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/combatHelpers.ts#L58-L119) fills missing slot IDs. The [resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/actionResolver.ts) indexes the array it receives using (round − 1) modulo the array length. No sorting takes place there.

In [example five](reference.json), round one selects ID 2 from the first slot. Sorting by the supplied metadata puts ID 4 first. The paired grid deliberately gives slots descending sort values, so this change reverses each template. It changed one or more of the seven fields in **48,077** records, including the 14,152 changes to the action itself. The sample exaggerates disagreement by design. It tells us nothing about how often a live caller passes an unsorted template.

## What the game writes

In [example two](reference.json) the first two players have 50 HP out of 100. The condition is below 70%, and the requested action with handle 3 has no definition. Handle 1 denotes the shared defend definition. The second player has an active pin. The third entered dead with old action fields still populated.

| Actor | Actual ID | Exhausted | Actual definition | Intended ID | Intended definition | Reason | Alternate |
|---|---:|---|---:|---:|---:|---|---:|
| Missing definition | 1 | Yes | 1 | 3 | 1 | Invalid action | None |
| Same request, pinned | 1 | No | 1 | 3 | 1 | None | None |
| Dead | 8 | Yes | 8 | 9 | 9 | Both resources | 13 |

A missing definition preserves the requested ID. The stored intended definition becomes defend. The pin takes priority over exhaustion. In the full replay, 22,709 living actors requested a missing definition. Of these, 6,836 were pinned and the other 15,873 got the invalid action reason. Treating those states as interchangeable would lose the reason for the fallback.

The [fixture](../reference.mjs) trapped assignments on the original game objects and checked the field order. It observed **490,735 assignments**, seven for each living actor and zero for all 13,699 dead actors. Other state values and the participant inputs stayed unchanged. The 20,000 parties contain 83,804 participants. The grid includes an empty party and a 32-member case with 64 slots and 64 effects per member. The [model](../model.py) reproduced every final state and both sorting counts. Removing pins from forced-defend cases changed 20,944 records.

The game also resolves a positive effect named `focus` as both a named buff and a named debuff. Example three exercises both tests. Example six puts 29 HP out of 100 below a threshold of 29 because the binary64 calculation divides before it multiplies. These behaviors agree with the [earlier isolated rules](../../actions/results/REPORT.md).

## What the proof establishes

The [complete party rule](../specs/Lib.antt) specifies the resulting mutable slice in order. It composes slot indexing, resource choice, effect searches, branch selection, affordability, pin precedence and definition handles. Every dead participant retains the entire old seven-word record. The theorem constrains **final values**. The assignment count and JavaScript reference identities were observed separately.

The [defend definition](reference.json) has six strings totaling 112 ASCII bytes. Its ID and action type are `defend`, its name is `Defend`, its category is `defensive`, and its scaling stat is `weapon`. Its description reads “Brace for impact. Reduces incoming damage. Free fallback when out of resources.” The proof covers every byte, zero stamina and mana costs and the binary64 value of 35 divided by 100. The replay checks that the game points to the shared base definition and compares the exact numerical bits.

The [contract](../CONTRACT.md) assumes consistent definition handles and encoded effects relative to the actor and requested name. The wire replay reserves zero for absence and one for fallback. Raw dictionaries, ID resolution, arbitrary JavaScript values, charging resources, further combat and persistence remain outside the result. The game fixtures use synthetic definitions and a bounded set of effect masks. Twenty malformed or out-of-range single-row requests to the compiled adapter failed without output, including zero rounds and complete zero-slot and 65-slot payloads.

## Compute benchmark

The game worker starts with objects already prepared. It calls the pinned helper, including slot normalization and per-actor effect conversion, then converts the returned strings and definitions to integer fields. The three numerical workers receive slots, definition kinds, costs and effect flags in compact form. They avoid object lookup and string conversion. The fallback definition check runs separately. The table shows median ms per 20,000 parties with the middle 50% in parentheses. Warm timings include the computation and the stores for that worker. All passes reuse inputs. Living actors overwrite their previous result each time. Dead actors retain the same prior state.

Rust and numeric Node copy a dead actor's seven fields into a separate output buffer and write each party size. Rattle updates the state slice in place and emits the party size outside the timed loop. We did not isolate the timing effect of this difference. Both Rattle versions use the same buffer layout.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 61.608 (58.033–65.447) | 60.372 (59.269–62.260) |
| Numeric Node | 5.956 (5.750–6.311) | 5.928 (5.732–6.214) |
| Rust | 2.657 (2.578–2.785) | 2.661 (2.593–2.820) |
| Rattle | 3.179 (3.056–3.344) | 3.170 (3.077–3.329) |

The original helper with projection took **19.38×** and **19.04×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.87×** and **1.87×**. Rust led Rattle in **126 of 128 ordered** and **123 of 128 shuffled** pairs. The gap between the two Node workers shows how much the representation and the work included in each path matter.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 239.968 | 758.670 | 182.039 | 1252.682 | 401.59 |
| ordered | Numeric Node | 239.877 | 119.719 | 31.103 | 449.880 | 127.56 |
| ordered | Rust | 0.918 | 55.305 | 2.683 | 78.319 | 32.15 |
| ordered | Rattle | 0.429 | 65.744 | 3.050 | 80.286 | 26.99 |
| shuffled | Game projection | 240.494 | 709.318 | 170.372 | 1215.257 | 402.97 |
| shuffled | Numeric Node | 236.697 | 117.934 | 20.955 | 430.190 | 127.98 |
| shuffled | Rust | 0.850 | 54.935 | 2.753 | 77.885 | 32.13 |
| shuffled | Rattle | 0.453 | 64.108 | 3.157 | 78.733 | 26.98 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Ordered inputs ran first. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 30,074,570,903. Each checksum sums the integer outputs excluding row IDs. All 168 full output files matched byte for byte. [Raw data](timing.json) and [reader](check.py).

## Which effects must be scanned?

The [first implementation](https://github.com/Clar17y/PocketRealm-Rattle/blob/fe0e9bf7e0e9e8f861ec6d971da0f4d9e77cf197/participants/src/lib.rt) checks five predicates for every living actor. The [revised version](../src/lib.rt) always checks for a pin. It consults no other effects on a resource threshold and at most two other categories for any condition. Both satisfy the frozen rule. The [comparison](../contrast.py) restored the original source exactly. Both checked executables reproduced the original link hashes.

| Order | All scans ms | Focused ms | Time saved | Range across eight groups | Focused faster |
|---|---:|---:|---:|---:|---:|
| Ordered | 4.512 | 3.130 | 30.6% | 29.6–32.7% | 128/128 |
| Shuffled | 4.539 | 3.143 | 30.7% | 26.1–32.7% | 127/128 |

The [second panel](contrast.json) kept numeric Node, Rust and the focused implementation on the same inputs and rotation schedule, replacing the game worker with the original implementation. It passed the same 1,896 checksum and 168 full-output checks. Savings compare medians within this panel, and the ranges use each group's medians. The first exploratory four-way run omitted the termination helper from its source list. We repeated it with that file included for the main table. All executable hashes were unchanged.

## Effort and checks

The two versions passed the same seven native groups, including multi-round updates, missing definitions, stale state, extreme inputs and all fallback bytes. Both whole-program O3 verdicts matched the respective executables with optimization fallback disabled. The [17 deliberate faults](../controls.py) targeted indexing, effects, pins, missing handles, stale state, skipped actors, bytes, costs and the reduction. Each failed its intended proof obligation twice. Four cases included explicit solver witnesses. The checker rejected 68 damaged copies of the diagnostics per run.

With cached dependencies, the [initial library, tests and link](build.json) took 21.86, 22.02 and 19.32 seconds. The revised version took 17.69, 19.49 and 15.68 seconds. Its link peaked at 1,399,024 KiB. The library and test theorem actions took 4.60 and 5.46 seconds and the final verdict action took 5.99 seconds. The original 5.02-second adapter theorem was reused. Actions can overlap. Rust compiled in 0.80 seconds with different checks.

The initial library and test author took about 595 seconds, the replay author 234 seconds and the benchmark author 139 seconds. These times include tool waits, can overlap and exclude the specification, game fixtures, focused-scan change, report and review. No human code repair was needed. [Reproduction](../README.md).
