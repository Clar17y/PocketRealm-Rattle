# Matching a runtime has a price

With hit score 121 and avoidance 163 in PvP, the old native calculation hit at a roll of 0.31268073770273663. PocketRealm missed. The new Rattle path computes the same probability bits as the game and **misses on that exact tie**. It gets the two scores and the roll without any recorded power or chance.

| Value on original row 24,364 | PocketRealm | Built-in Rattle | New Rattle |
|---|---:|---:|---:|
| Power | 2.1981503157085838 | 2.1981503157085833 | 2.1981503157085838 |
| Chance | 0.31268073770273663 | 0.3126807377027367 | 0.31268073770273663 |
| Decision | Miss | Hit | Miss |

The [first experiment](../../accuracy/results/REPORT.md) found 104 differing powers, 24 differing probabilities and 32 changed decisions near the cutoff. The [second](../../exploration/results/REPORT.md) found 72 differing powers and 17 differing exploration probabilities. Both findings still describe the unchanged built-in function.

## Which behavior to match

The [pinned Node release](https://github.com/nodejs/node/blob/v24.24.0/deps/v8/src/numbers/ieee754.cc) uses a special case for squares and can select the system math library or the older V8 implementation. On this machine the default was the standard math path. The default and explicit `--use-std-math-pow` runs agreed on every tested power. Running the same inputs through `--no-use-std-math-pow` changed **67,462** powers. At base 15 and exponent 2.4 the two results were 664.6898112891248 and 664.6898112891247.

A plain host-library call would still miss a case. In exploration row 90,424 the base was 0.9054154238579476 and the exponent was two. The direct product was 0.8197770897598669. Python’s `math.pow` on the same host gave 0.819777089759867. The [host comparison](model.json) reproduced all outputs once it used multiplication for that exponent. The same witness appears in the direct power grid. This is a shared-library cross-check, with no independent claim of mathematical correct rounding.

We used the MIT-licensed [Arm scalar method](https://github.com/ARM-software/optimized-routines/blob/v23.01/math/pow.c), including its [logarithm](https://github.com/ARM-software/optimized-routines/blob/v23.01/math/pow_log_data.c) and [exponential](https://github.com/ARM-software/optimized-routines/blob/v23.01/math/exp_data.c) data. The 128 entries in each table are coefficients for reducing a continuous domain. We checked all 640 words and 17 scalar constants against the selected upstream configuration, including operand order and the two uses of the rounding shift. They contain no game outcomes. An [upstream C probe](../arm_probe.py) using GCC 13.3 at O3 on x86-64-v3 with contraction enabled matched all 200,000 prior combat powers and all but the square above among 190,068 prior exploration powers. Disabling contraction changed those mismatch counts to 122 and 109. The [saved C comparison](arm.json) matched all 390,068 powers with contraction enabled and the square specialization. The [frozen graph](../specs/Lib.antt) explicitly fixes which multiplies and adds round together.

## Test before drawing a conclusion

The [input converter](../history.py) uses the earlier pinned fixtures and checksums. It removes the power fields and issues separate requests at the previous, equal and next representable rolls around each combat cutoff. The [new fixtures](../reference.mjs) add fractional scores, every positive turn count through 2,500, base limits, logarithm table edges and their neighbors, estimates of exponential reduction boundaries, and seeded exponent and significand combinations.

| Input set | Rows | Powers evaluated | New Rattle differences | Legacy Node power differences |
|---|---:|---:|---:|---:|
| Original combat | 200,000 | 200,000 | 0 | 19,443 |
| New combat | 131,072 | 131,072 | 0 | 13,004 |
| Original previews | 200,098 | 190,068 | 0 | 17,048 |
| New previews | 62,500 | 62,500 | 0 | 1,932 |
| Direct power | 301,608 | 301,608 | 0 | 16,035 |
| Total | 895,278 | 885,248 | 0 | 67,462 |

Early returns bypass power on 10,030 original previews. Among direct inputs, 133,040 results were zero, 385 subnormal and 168,183 ordinary positive numbers. The counts include deliberate repeats. They describe test coverage and cannot estimate the frequency of player-visible differences. [Reference counts](reference.json), [standard Node](runtime.json), [older V8](legacy.json) and [all grid hashes](../grids.sha256).

Both checked programs matched all seven output files byte for byte. The table covers the five files containing power results. Two more contain 200,000 ordinary combat decisions and **600,000 directed decisions**. Each combat input traverses the earlier checked score preparation and finalization. Each preview traverses the earlier checked branch and complement. The test compares chance bits as well as the mixed decisions on the full combat files, so a disagreement hidden by a clamp or a nonseparating roll cannot pass unnoticed.

## Matched benchmark

We reused the earlier 200,000 ordinary hit requests, the original Node and Rust workers, and the same built-in Rattle binary. The fourth worker uses the new Rattle function. Timing covers normalized hit, avoidance and roll, and one hit flag per input. The workers compute the chance but do not store it as a timed output. This allows the original Rattle control to participate on rows where its **decisions** agree. Only the separate compatibility comparison checks power and chance bits.

Each number below is median milliseconds per 200,000 requests, with the middle 50% in parentheses.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 16.039 (15.845–16.534) | 17.940 (17.639–18.408) |
| Rust | 3.396 (3.327–3.520) | 3.375 (3.317–3.534) |
| Built-in Rattle | 3.127 (3.051–3.285) | 5.203 (5.067–5.356) |
| Compatibility Rattle | 4.828 (4.709–5.034) | 8.094 (7.966–8.311) |

The new path took **54.4%** more time than built-in Rattle in original order and **55.6%** more shuffled. It was slower in every paired warm pass. The game took 3.32× and 2.22× the new Rattle time. Rust was faster than the new path on 127 of 128 ordered and 128 of 128 shuffled passes. These results measure one implementation, representation and runtime. They cannot isolate the speed benefit of a proof.

A [second series](repeat.json) retained all source and executable hashes. Built-in Rattle ordered 3.099 ms, Compatibility Rattle ordered 4.816 ms, Built-in Rattle shuffled 5.226 ms and Compatibility Rattle shuffled 8.226 ms. The premiums were 55.4% and 57.4%.

### Fresh processes

Medians in milliseconds except peak memory. Node loads the pinned game using Git. Native programs were already compiled. Totals include starting the worker, input parsing, buffer setup, calculation, checksum, output and shutdown. The driver verifies the full output file afterward. Worker peak is Linux `VmHWM` before exit. The Node figure excludes Git child processes. Filesystem caches were warm.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 231.461 | 503.477 | 33.777 | 867.532 | 133.10 |
| ordered | Rust | 1.002 | 28.447 | 3.360 | 67.009 | 21.44 |
| ordered | Built-in Rattle | 0.446 | 25.913 | 3.113 | 60.299 | 12.55 |
| ordered | Compatibility Rattle | 0.445 | 26.639 | 4.774 | 61.635 | 12.53 |
| shuffled | Game projection | 235.848 | 581.247 | 24.135 | 947.510 | 133.00 |
| shuffled | Rust | 0.967 | 28.150 | 3.411 | 66.860 | 21.46 |
| shuffled | Built-in Rattle | 0.448 | 25.846 | 5.294 | 62.087 | 12.55 |
| shuffled | Compatibility Rattle | 0.452 | 27.238 | 8.219 | 66.434 | 12.54 |

The [matched driver](../../measure/matched.py) used Linux CPU 15 on Ubuntu 24.04 under WSL 2, Ryzen 7 5700X3D. Node 24.24.0 reported V8 13.6.233.17-node.66. The library was glibc 2.39. The [worker setup](../benchmark.py) records Rust version and compiler options. Each order had eight process groups with twelve discarded and sixteen retained warm passes each, then thirteen fresh groups with the first discarded. Positions and adjacent pairs were balanced. Within-process timings are correlated. Seed 20261222 shuffled entire input and answer pairs. Per series, 1,896 checksums matched 932,308,358,592,981 and all 168 file comparisons passed. [First series](timing.json) and [offline reader](check.py). These measurements exclude external request routing, persistence and network activity.

## What the verifier checked

The [numerical theorem](../src/lib.rt) covers the complete operation from two 64-bit words to a binary64 value. The [proofs](../proofs/Lib.antt) connect both array lookups to the frozen rows, establish a canonical key even for a NaN and assemble the exact staged result. The compatibility claim is limited to the [two input domains](../CONTRACT.md) on the tested platform. The theorem does not state that the graph equals real exponentiation, a C library or an arbitrary JavaScript implementation.

The alternative checks the square before identity, uses wrapping multiplication for scale placement and reverses the normal and subnormal branches while preserving the unordered comparison. Both variants passed the five native test groups and whole-program optimized verdict checks with fallback disabled. The [arithmetic controls](../controls.py) rejected fifteen changes, including an unfused multiply and add, a one-bit coefficient adjustment and loss of compensation. The scale-shift case also produced a solver witness. The [other three controls](../lookup_controls.py) changed one word in each table and changed the square dispatch. Both table identity proofs failed and the public theorem could no longer be established for the altered square. The harness accepted only the targeted diagnostic for each edit and refused 72 corrupted copies. All eighteen challenges were run twice.

The [build record](build.json) shows 21.53 seconds for the library, 19.19 seconds for the test command and 18.66 seconds for the optimized replay link with a peak of 1,422,860 KiB. Selected theorem actions took 3.47, 5.40 and 5.37 seconds for library, tests and replay. The verdict action took 5.53 seconds. Parallel actions overlap and earlier dependencies came from the existing cache. The first recorded Rust control compiled in 0.55 seconds. Those commands do different work.

The kernel generation task took 338 seconds including tool calls. Its child process could not open the Linux lab. The host ran the original candidate successfully without a kernel repair. Preparing the graph, tracing the runtime, generating reference inputs, review and reporting are outside the generation timing. The first comparison launch could not find a cached intermediate verdict. A shell quoting error interrupted the next launch. Explicitly materializing verdict files fixed the setup, and both recorded runs checked them before timing. No compiler bootstrap, human repair or production change was required.

This experiment makes the platform dependency explicit. A future runtime change requires repeating the comparison. The [score rules](../../accuracy/CONTRACT.md), [preview rules](../../exploration/CONTRACT.md) and power graph have separate proofs. Their calling sequence is compared by replay. Other runtimes and a single theorem connecting the whole game API remain open. [Reproduction](../README.md).
