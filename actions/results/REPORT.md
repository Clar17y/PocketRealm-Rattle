# When a positive buff counts as a debuff

The pinned [condition evaluator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/conditionEvaluator.ts) uses different rules for a named debuff and any debuff. With one matching, positive attack modifier on the actor, both `has_buff` and `has_debuff` are true. The broader `any_debuff` test is false. This can change which branch a template takes.

| Query | What the pinned implementation requires for this actor |
|---|---|
| Has buff | Matching name and positive modifier |
| Has debuff | Matching name |
| Any debuff | Negative stat effect without periodic damage or potion sickness, or positive magic damage over time |
| Any magic damage over time | Positive periodic damage with magic type |
| Pinned | Pinned stat with positive remaining duration |

The first four tests do not inspect remaining rounds. The replay deliberately includes zero-duration entries to test the predicates. This does not establish which entries remain in an active fight. In 267 named-debuff samples a positive named buff matched while the broader debuff test failed. [Example 877](reference.json) contains only the positive attack modifier.

## Arithmetic at a strict boundary

At 29 out of 100 HP the calculation `(29 / 100) * 100` gives 28.999999999999996. The below-29% test is true. Comparing integer cross-products would treat those values as equal. Across the 36,784 condition rows, that substitution changed 64 resource decisions. The reference also repeated each condition with the chosen values assigned to stamina and mana. A zero maximum yields zero percent.

## Selection and payment are different decisions

Pins force the shared defend action before the affordability checks. In 7,657 pinned rows the intended ID had no definition, yet exhaustion stayed false. An unaffordable or missing definition without a pin takes the exhausted fallback. In 6,272 such rows the other branch was affordable but unavailable as an alternate in the result. The resolver exposes a usable alternate only after the selected branch succeeds.

The original stamina potion has a cost of five. With zero stamina it is still selected because admission waives that requirement. Passing its definition directly to the [cost helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/combatHelpers.ts#L245-L278) with ten regeneration and an unpaid action leaves five. This isolates the two helpers. It excludes potion application, recovery of stamina by the item and any earlier payment.

A property-write recorder observes the original helper’s optional subtraction and the final regeneration assignment separately for both resources. The charge flag encodes whether the first assignment occurred, even at zero cost. The resulting resource bits and next round come directly from the helper. The separate cost grid gave 790 negative resource outputs from synthetic combinations. The helper applies the upper cap after deduction and regeneration and has no lower clamp. A negative result on a directly supplied state is not evidence of a reachable player balance. The checked arithmetic preserves this behavior.

## What matched

Both checked O3 programs and the [independent model](model.json) matched the [pinned reference](../reference.mjs) byte for byte on these rows.

| Grid | Rows | What was observed |
|---|---:|---|
| Conditions | 36,784 | Five effect flags and the condition result, including a 4,096-entry list with the first magic match last |
| Choices | 160,000 | Index, intended and actual branch, forced and exhausted flags, reason and alternate |
| Paired interactions | 12,288 | Both directions, hit overrides, multiplier and defender reduction bits |
| Resource cost | 21,600 | Charge gate, output bits and next round for a single resource, with the game’s two resource outputs checked against each other |

The fixture checked 8,640 directed choices through the participant helper too. All participants in this comparison were alive. The shared fallback object was the original free defend definition with 35% reduction. In the paired interaction grid both directions guaranteed a miss on 1,728 rows. Another count, 2,880 rows, had at least one side whose guaranteed miss coincided with its channeling bonus. These flags are computed independently. Some synthetic flags deliberately combine properties absent from standard action definitions.

The [proof](../specs/Lib.antt) includes the effect existence scan for any finite list of encoded entries. It checks the stated numeric rules under their [contract](../CONTRACT.md). Participant object mutation, string resolution, the mapping of action descriptors and service orchestration remain empirical. All counts refer to designed cases.

Seven native test groups passed in both variants. The alternative changes the branch and debit guards. Thirteen [edits](../controls.py) were rejected on their designated goals twice. They alter effect targeting, empty-list behavior, the named test, the percentage evaluation order, indexing, potion admission, joint resource deficits, pinning, the alternate, ward behavior, channeling, prior payment and regeneration. The solver supplied assignments for slot indexing, magic misses, alternate suppression and double charging. A failed proof without a witness remains a failed proof attempt.

## Compute benchmark

All timed rows supply a slot count, round, condition flags, costs and two action descriptors. The game projection creates a template with the test action at the expected index, evaluates a representative HP condition and calls the original resolver. It maps the result back to integer fields and checks that the selected ID came from that slot. The other workers start from the resolved condition and pin flags. These timings exclude scans of variable-length effect lists, the participant helper, interactions, costs, damage and inventory. The table shows median ms per 160,000 choices with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 48.975 (47.804–50.213) | 49.058 (48.220–49.872) |
| Numeric Node | 4.285 (4.192–4.485) | 4.349 (4.266–4.552) |
| Rust | 2.216 (2.178–2.306) | 2.279 (2.258–2.324) |
| Rattle | 2.122 (2.078–2.224) | 2.200 (2.173–2.272) |

The game projection took **23.07×** and **22.30×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **2.02×** and **1.98×**. Rust beat Rattle in **30 of 128 ordered** and **29 of 128 shuffled** paired warm passes. Rattle had slightly lower warm medians, with overlapping middle ranges. Rust finished the fresh batches sooner. The game worker’s extra object construction, validation and condition evaluation mean its ratio cannot measure a language-only advantage.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 189.239 | 126.637 | 78.426 | 470.008 | 128.90 |
| ordered | Numeric Node | 190.469 | 126.578 | 15.011 | 396.940 | 128.72 |
| ordered | Rust | 0.852 | 18.587 | 2.154 | 48.462 | 17.89 |
| ordered | Rattle | 0.440 | 29.824 | 2.098 | 51.514 | 13.14 |
| shuffled | Game projection | 190.943 | 128.396 | 68.574 | 464.497 | 128.83 |
| shuffled | Numeric Node | 189.622 | 131.709 | 8.342 | 399.321 | 128.66 |
| shuffled | Rust | 0.840 | 19.669 | 2.296 | 50.809 | 17.92 |
| shuffled | Rattle | 0.456 | 30.147 | 2.206 | 53.008 | 13.14 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 3,056,695. All seven integer choice fields contribute to the checksum. All 168 output files matched in full. [Raw data](timing.json) and [reader](check.py).

## Development cost

With an existing compiler and shared action cache, the [initial library and tests](build.json) took 21.43 and 19.95 s. Both passed on the first attempt. Simplification combined branch and debit guards, reduced nesting and extracted a [shared loader](../../measure/combat.mjs). Repeating the earlier threat reference reproduced its two grids and all boss outcomes. The final library, tests and link took 16.18, 17.73 and 18.74 s. The library theorem and verdict actions took 3.613 and 5.316 s. A first mutation setup contained a trailing newline outside the function body. It stopped before compilation. Correcting the edit location enabled all thirteen controls.

The Rust worker took 0.519 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Caches and build scopes differ. The kernel author took about 343 s and the benchmark worker 69 s. Total orchestration and review time were not measured.
