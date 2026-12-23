# The bonus the game discards still affects the next craft

Consider two pairs of gloves with the same template, skill and requirement of ten, zero effective luck and no Champion multiplier. The first six draws are 0.025, 0.89, 0, 0.00025, 0.99 and 0.8. The [first two saved results](reference.json) show how the game uses them.

| Draws | What the original calculation does |
|---|---|
| 1 | 0.025 is below the 5% critical cutoff. The first item is uncommon. |
| 2–3 | The initial critical calculation rolls eight luck. The caller discards that bonus. |
| 4–5 | The separate rarity call gives the stored item 0.05 crit chance. |
| 6 | 0.8 misses. The second item is common. |

Eliminating the discarded pair would put the second item's critical draw at position four. At 0.00025 it would be **epic**. The [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts#L158-L185) calls the two functions consecutively for each non-stackable result. The [fixture](../game.mjs) calls the same two original functions in that order and compares the numerical results. It does not run a transaction.

## How often the change mattered in the fixture

The [main grid](../reference.mjs) covers 100,000 items in 25,293 series. There are 74,707 continuations in which the next input window begins where the previous item stopped consuming draws. The [independent model](../model.py) checks the item fields and every nonempty overlap. In the 211 continuations after epic items, the preceding craft uses the entire nine-draw window. At those boundaries adjacency is established by the [shared stream in the generator](../reference.mjs), with no overlapping draws to cross-check. Each comparison below changes only the immediately preceding pair of discarded draws and leaves the recorded stream intact for the next comparison.

* Of 31,424 critical items, **29,030** would have a different stored bonus total for at least one key if the rarity calculation started two draws earlier.
* Of 23,365 items following a critical result in the same series, **12,173** would receive a different tier. Both the original game functions and the integer-fraction model gave the same counts.

The constructed levels and luck deliberately include many capped chances. These figures are properties of the test inputs. They are not estimates of live player incidence.

| Result | Items | Generated draws per item |
|---|---:|---:|
| Ineligible | 12,498 | 0 |
| Eligible miss | 56,078 | 1 |
| Uncommon | 28,540 | 5 |
| Rare | 2,511 | 7 |
| Epic | 373 | 9 |

The initial function consumed 150,350 draws and both functions together consumed 219,712. Each timed row has space for nine. Only the recorded prefix counts as consumed.

## Partial supply and multiplier precedence

The separate bonus grid covers **65,536** items. It includes every combination of three item kinds, thirteen slot codes, five ranks and 256 presence masks. A set bit supplies one stat or amount draw. Missing and nonfinite inputs use the generator. Across the grid, 19,640 rows consumed an odd number of generated draws and 14,108 picked at least one repeated key. Treating any incomplete array as entirely absent changed the stored totals in 34,999 of 65,030 rows with a mixed mask.

For example, mask 153 supplies positions 0, 3, 4 and 7 in the eight draw positions for a legendary item. The four picks were 0.05 crit chance, 0.19 crit damage, eleven luck and 0.05 crit chance. Only four generator calls were needed. The two crit chance amounts add to 0.1 in their original positions. The [older accumulation study](../../bonuses/results/REPORT.md) shows why other sets of values cannot be summed in arbitrary order.

The critical function grid has **50,003** rows. Both multiplier sources were present on 12,359. Reversing their priority in the model changed 1,731 tiers. Direct checks also exercised null options and null input multipliers. A nonfinite option can override a valid input of ten, then normalize to one. With a roll of 0.1, the result changed from uncommon when the option was absent to common when it was infinite.

One failed native test revealed a rounding boundary. With skill ten, requirement zero, zero luck and an override of 2.5, the critical cutoff is computed as (0.05 + 10 × 0.01) × 2.5. The game returns **0.37500000000000006**. The test had multiplied 0.15 by 2.5 and expected 0.375. The exact draw 0.375 succeeds in the original. We corrected the test, added that draw and its two binary64 neighbors to the game comparison and preserved the original implementation.

## What the proofs establish

The [public operations](../src/lib.rt) use the [original frozen rules](../specs/Lib.antt) to derive eligibility, the multiplier, all chances, tier, first key, amount and draw count. The rarity function derives all four ordered pick records, their cursors, all twelve totals and the final draw count. An inactive or missing selection has key and value zero. Empty results correspond to no picks. The earlier [roll](../../rolls/README.md) and [bonus](../../bonuses/README.md) proofs supply the underlying calculations.

The two implementations passed six native groups and both whole-program O3 verdict checks with fallback disabled. Each matched the pinned game projections on all 215,539 rows. The [independent model](model.json) uses earlier integer-fraction routines to round intermediate calculations and a stateful draw iterator. [Sixteen deliberate faults](../controls.py) reached the targeted proof failures twice. Three cases supplied explicit witnesses. The diagnostic checks refused 64 damaged records per run.

The proofs start from decoded integer bases, a presence mask and separate tapes. They do not decide whether a JavaScript object property exists, validate missing or malformed inputs before encoding, generate randomness or prove the order of database writes. The two-call handoff and consecutive items are replay checks. No real inventory or service write occurred.

## Compute benchmark

The game worker prepares the item objects before computation. Each measured run calls both original functions for every item with a fresh cursor into its nine-value window. The three numeric workers directly compute the same 22 output fields. Only the service-order grid is timed. The table shows median ms per 100,000 items with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 54.296 (51.868–57.248) | 54.641 (53.133–56.953) |
| Numeric Node | 6.965 (6.696–7.488) | 7.474 (7.257–7.778) |
| Rust | 2.351 (2.278–2.456) | 2.513 (2.452–2.621) |
| Rattle | 5.376 (5.139–5.843) | 5.678 (5.399–5.946) |

The original game calculation took **10.10×** and **9.62×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.30×** and **1.32×**. Rust beat Rattle in **127 of 128 ordered** and **128 of 128 shuffled** passes. It used less than half the warm time on either input order. The gap between the original game and numeric Node is much larger than that between numeric Node and Rattle. This comparison changes representation and object handling as well as language.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. The game worker constructs objects after parsing and before readiness. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 139.781 | 249.083 | 127.868 | 776.271 | 213.59 |
| ordered | Numeric Node | 135.122 | 243.686 | 21.229 | 555.687 | 168.93 |
| ordered | Rust | 0.911 | 111.481 | 2.280 | 174.287 | 39.31 |
| ordered | Rattle | 0.481 | 71.711 | 5.312 | 128.302 | 27.93 |
| shuffled | Game projection | 134.840 | 242.841 | 124.831 | 762.939 | 213.59 |
| shuffled | Numeric Node | 136.420 | 242.010 | 20.203 | 560.890 | 168.93 |
| shuffled | Rust | 0.912 | 111.345 | 2.512 | 176.035 | 39.30 |
| shuffled | Rattle | 0.448 | 72.717 | 5.508 | 128.720 | 27.93 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 711,688,648,157,091. The checksum adds integer fields and folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

## Does skipping inactive picks help?

Version one performed selection and amount calculations even for a slot that could not receive a bonus. The early return leaves its key and amount zero and preserves the cursor. This is different from eliminating a **required** pair whose output is later discarded. The [first comparison](contrast-first.json) and its [repeat](contrast.json) put both verified versions in the same rotation alongside the numeric Node and Rust controls. Inputs and outputs match the main panel. The saved comparisons reproduce the original source and executable hashes. The repeat also records the three scripts that construct the comparison.

| Series | Order | Initial ms | Early return ms | Median time saved | Per-group savings | Early return faster |
|---|---|---:|---:|---:|---:|---:|
| First | Ordered | 6.333 | 5.293 | 16.4% | 2.2–24.7% | 119/128 |
| First | Shuffled | 6.647 | 5.448 | 18.0% | 13.1–22.1% | 124/128 |
| Repeat | Ordered | 6.507 | 5.497 | 15.5% | 14.1–18.5% | 124/128 |
| Repeat | Shuffled | 6.931 | 5.634 | 18.7% | 13.0–22.7% | 123/128 |

Per-group savings compare the two medians within each group of sixteen passes. In the third ordered group of the first comparison, the gain was only 2.2%. That group accounted for seven of the nine slower passes. All eight group medians favored the early return in each order of both series.

The [build record](build.json) separates the first and final code. A missing test-helper bound stopped the first build after 22.22 seconds. The next build took 16.99 seconds and its test command failed the rounding assertion after 22.58 seconds. With the corrected tests, library, test and link took 15.15, 19.91 and 20.33 seconds. The early-return version took 17.75, 20.89 and 17.73 seconds with the existing cache. The last link peaked at 1,442,028 KiB. Selected library and test theorem actions took 4.22 and 6.21 seconds and the verdict action took 6.29 seconds. The adapter theorem took 6.01 seconds in the first link and was reused. Actions can overlap. The Rust benchmark worker compiled in 0.73 seconds in the primary series, with a different assurance level.

The initial kernel, benchmark controls and adapter generation tasks took about 537, 84 and 299 seconds respectively, including tool time and waits. They exclude the subsequent optimization, orchestration, model and report. No human changes to the code or game were needed. [Reproduction](../README.md).
