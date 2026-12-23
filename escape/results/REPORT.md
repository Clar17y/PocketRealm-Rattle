# When an extra millisecond changes the next encounter

An enemy with **28 of 105 HP** should gain 77 HP in 4,400,000 ms under exact proportional arithmetic. The pinned game divides milliseconds by 60,000 first. After the following multiplication and division the gain rounds down to 76. The read therefore produces 104 HP, one short of deletion. A draw of 0.30 re-encounters the enemy. One millisecond later it heals fully, so the service deletes the record without consulting the generator.

| Elapsed ms | HP | Deleted | Generator calls | Returned HP |
|---:|---:|---|---:|---:|
| 4,399,999 | 104 | No | 1 | 104 |
| 4,400,000 | 104 | No | 1 | 104 |
| 4,400,001 | 105 | Yes | 0 | — |

The initial 120,000 enemy cases produced **zero** differences from the integer expression that floors only at the end. We followed up with a separate search over maximum HP from 1 through 4,000. For every needed gain from 2 through maximum minus one we selected exact full-heal times that land on an integer millisecond. We checked one millisecond before, at and after each of the resulting 96,757 targets, always with an existing record and a draw of 0.30.

At **2,087 targets** the original program was one point short and consumed a draw. None healed early at the preceding millisecond or remained injured at the following millisecond. These are selected thresholds, with no estimate of how often they occur in play. Changing the formula could also shift subsequent replay decisions by changing draw consumption.

## Escape quality depends on division

With evasion 5 and opponent level 10 the escape chance is 0.35. The game first decides whether the player escapes, then divides the draw by that chance. A ratio at least 0.8 gives a clean escape. Directly comparing the draw to 0.8 times chance is mathematically equivalent over real numbers, but can round differently.

| Draw | Outcome | Remaining HP of 200 | Lost gold of 100 | Gold left |
|---|---|---:|---:|---:|
| 0.27999999999999997 | Wounded | 1 | 15 | 85 |
| 0.28 | Clean | 30 | 5 | 95 |

The two draws are adjacent binary64 values. The first equals the rounded product, while its normalized ratio is 0.7999999999999999. The product comparison would give a clean escape. The separate two-row follow-up confirms both results using the pinned helper, the independent model and both checked implementations. The main defeat grid had 252 changed outcomes on 101,307 directed inputs and none on the other 98,693 mixed inputs. The API’s separate [PvP loss rule](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/challenge.ts#L229-L247) guarantees escape and does not debit gold.

## Replay and challenges

The [observations](reference.json) and [integer model](model.json) agreed on every grid. Both variants passed six test groups and matched every output byte. The [contracts](../CONTRACT.md) cover numerical results and projected effects. The [synthetic fixture](../service.mjs) observes helper calls in the original service. Storage, actual timing and concurrent requests are outside the proof.

| Grid | Rows | Evidence |
|---|---:|---|
| Player defeat | 200,000 | Chance bits, outcome, HP, cost, debit, resulting balance and call trace |
| Enemy lookup | 120,000 | Current HP, deletion, generator consumption, return decision and returned HP |
| Boss contribution | 100,000 | All bits of the weighted score |
| Full-heal follow-up | 290,271 | Three reads around each exact target |
| Player follow-up | 2 | Adjacent draws with a nonzero gold consequence |

There were 87,218 knockouts, 65,020 wounded escapes and 47,762 clean escapes. Equality at the flee chance knocked the player out on all 12,664 ties. A gold update was skipped on 49,190 zero-loss calls. The fixture recorded four paths, distinguished by debit and recovery. On knockout the observed order after any debit is recovery, respawn and death tracking.

The initial enemy grid had 27,841 absent rows, 45,782 deletions, 31,399 unsuccessful draws and 14,978 returned enemies. Among the eligible lookups, all 697 draws exactly equal to 0.30 returned the enemy. Truncating elapsed time to whole minutes changed 44,359 standalone HP calculations, including counterfactual inputs for absent rows. There were 911 existing records with a positive sub-minute gain. For a 10-HP enemy saved at one, successive reads at one and two minutes both return two. The minimum of one is applied to the calculation since the recorded injury. Reads leave the stored value and injury timestamp untouched.

For the separate boss score, substituting exact tenths followed by one final rounding changed 287 bit patterns. No claim about reward rankings follows from this test.

### Faults rejected

The [control script](../controls.py) changes one function at a time. Twelve bad edits failed their precise clauses twice. The integer model supplies a replay witness for each. The solver itself printed assignments for zero recovery cost, unconditional gold updates and consuming a draw on deletion. The other nine failed proofs are distinct from the independently calculated examples.

| Fault | Example |
|---|---|
| Discard a negative level difference | defeat 1 |
| Treat a tie as an escape | defeat 6 |
| Replace the normalized comparison by a product | defeat 47,883 |
| Drop recovery cost | defeat 6 |
| Charge a wounded player the minor rate | defeat 33 |
| Always issue a debit | defeat 1 |
| Use only whole minutes | enemy 9,009 |
| Delay the one-point minimum | enemy 10 |
| Divide elapsed minutes by 100 before multiplying | healing 128 |
| Skip a 0.30 draw | enemy 127 |
| Consume a draw for a healed record | enemy 100 |
| Give full weight to absorbed damage | score 11 |

The alternate uses a wide sum before applying the HP cap and interval tests for deletion. The original uses a saturating sum and an equality test. Both retained the same formal clauses and matched their O3 verdicts with fallback disabled.

## Compute benchmark

The game worker calls the pinned chance and result calculators and projects the balance and trace. The result calculator computes the chance internally and omits it from the return value. Exporting the chance bits therefore computes the chance twice in this worker. The other three workers compute it once. The cost of the duplicate work was not isolated. Numeric Node, Rust and Rattle compute the same output fields. The timed path excludes the service fixture, persistent enemy reads and boss scoring. The table shows median ms per 200,000 player defeats with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game calculators | 6.147 (5.907–6.410) | 8.366 (8.133–8.673) |
| Numeric Node | 2.981 (2.907–3.109) | 5.136 (5.028–5.316) |
| Rust | 1.690 (1.669–1.745) | 3.270 (3.237–3.340) |
| Rattle | 2.082 (2.051–2.157) | 3.836 (3.801–3.970) |

The game calculators took **2.95×** and **2.18×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.43×** and **1.34×**. Rust was faster than Rattle in **127 of 128 ordered** and **128 of 128 shuffled** warm trials. Rattle had the lowest median fresh total in each order.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game calculators | 127.137 | 69.694 | 11.475 | 303.640 | 121.12 |
| ordered | Numeric Node | 124.673 | 74.559 | 6.532 | 301.412 | 121.01 |
| ordered | Rust | 0.865 | 16.225 | 1.692 | 59.330 | 14.12 |
| ordered | Rattle | 0.431 | 20.660 | 2.045 | 54.794 | 10.99 |
| shuffled | Game calculators | 124.759 | 77.189 | 14.024 | 325.135 | 136.80 |
| shuffled | Numeric Node | 124.277 | 74.326 | 8.515 | 321.716 | 136.65 |
| shuffled | Rust | 0.872 | 18.584 | 3.266 | 64.738 | 14.15 |
| shuffled | Rattle | 0.427 | 23.315 | 3.873 | 60.584 | 10.99 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 455,080,741,442,134. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

### Implementation cost

With a prebuilt compiler and local action cache, the [first checked library](build.json) took 21.22 s. The first test command took 20.74 s and exposed a mistaken test expectation. A missing-row example still computes a counterfactual HP value. The test expected 50. With 50 maximum HP, zero saved and 1,000,000 elapsed ms the result is 8. Correcting that expectation left the kernel unchanged. The corrected library and five test groups took 14.48 and 17.88 s.

After simplifying the HP clamp and deletion flag and adding a sixth test for the observed boundaries, the library, tests and link took 15.90, 17.95 and 18.87 s. Bazel attributed 3.377 s to the library theorem and 5.255 s to the verdict. The Rust worker compiled in 0.529 s with rustc 1.99.0-nightly, edition 2021, opt-level 3 and x86-64-v3. Build scopes and caches differ. The kernel agent took about 432 s and the comparison worker agent 85 s. The measurements exclude orchestration, review and total human time.
