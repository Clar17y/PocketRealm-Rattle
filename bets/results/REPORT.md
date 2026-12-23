# A one-digit edit can invalidate a split

**The game accepts `1.0000000000000001,2` and rejects `1.0000000000000002,2`.** The first number in the accepted pair rounds to exactly one. In the second pair it rounds to the next representable binary64 value above one. It is still numeric, so the game reports an adjacency error.

## The same characters can mean different things

The [game validator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/casino/roulette.ts#L54-L95) uses decimal `parseInt` for a straight and `Number` on each comma field for splits and corners. Here are selected [recorded examples](reference.json) for an amount of ten units of virtual gold.

| Kind | Raw value | Result |
|---|---|---|
| Straight | `1e2` | Decimal prefix 1 is valid |
| Split | `1e2,2` | 100 and 2 fail adjacency |
| Straight | `0x10` | Decimal prefix 0 is valid |
| Split | `0x10,19` | Hexadecimal 16 and decimal 19 are adjacent |
| Split | `,1` | The empty field becomes zero |
| Split | `1e-324,1` | The first number rounds to zero and the pair is valid |
| Split | `3e-324,1` | The first number rounds to a positive subnormal and the pair fails adjacency |
| Split | `Infinity,1` | A numeric value fails adjacency |
| Split | `+0x1,2` | The signed hexadecimal token is malformed |
| Corner | `1,02,4.0,5` | Four legal positions |
| Column | `col01` | Invalid label |

Amounts have priority. With an invalid value, 1000.5 gives the minimum error because it is fractional. The integer 1001 gives the maximum error. Infinity and negative zero both give the minimum error. The [HTTP route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/casino.ts#L48-L64) supplies a typed kind and requires a positive integer amount. The experiments exercise the engine directly, including values that would fail earlier in the route.

## Deriving the numerical result

For list fields the only outputs needed are an integer 0–36, a different numeric value, or an invalid conversion. The [new library](../../numerals/src/lib.rt) computes these classes without a general decimal-to-binary64 conversion. It trims ECMAScript whitespace, checks complete syntax and handles decimal exponents, signed infinity and unsigned binary, octal and hexadecimal forms. A 32-digit decimal coefficient fits an unsigned 128-bit integer.

A value rounds to a small positive integer if it falls within the interval bounded by the halfway points to the adjacent floats. For a coefficient divided by D, where D is a power of ten, the implementation finds the quotient q and remainder r. It compares r and D − r with the allowed distances in integer units. The spacing changes at powers of two. For example, immediately below one, the halfway distance is 2⁻⁵⁴. Immediately above one it is 2⁻⁵³. Ties at these small integers round to the integer.

A nonzero magnitude at most 2⁻¹⁰⁷⁵ rounds to zero. To check the boundary at decimal scales 324 through 355 the classifier divides an [integer constant](../../numerals/specs/Lib.antt) by the required power of ten. The [independent model](../model.py) recomputes that constant from the exact ratio and evaluates the test cases with a separate grammar and rational arithmetic.

## Evidence and limits

The original game and the [reference driver](../reference.mjs) produced the following validation outcomes. The grid deliberately emphasizes split syntax and amount boundaries. These are counts of generated inputs.

| Code | Outcome | Cases |
|---:|---|---:|
| 0 | Accepted | 49,703 |
| 1 | Minimum | 8,917 |
| 2 | Maximum | 2,713 |
| 3 | Straight | 1,863 |
| 4 | Split syntax | 28,534 |
| 5 | Split adjacency | 6,936 |
| 6 | Dozen | 4,727 |
| 7 | Column | 4,549 |
| 8 | Corner syntax | 1,992 |
| 9 | Corner layout | 2,550 |
| 10 | Unknown type | 7,516 |

The model matched all 120,000 reasons, including 2,197 maximum-length strings, all 120 orderings of legal splits and all 528 orderings of legal corners. The 200,000 token rows include each of the 65,536 UTF-16 code units alone and before the digit one, 2,217 decimal boundary cases and 163 cases around the zero-rounding threshold. Of these token rows, 190,627 converted to NaN and 4,532 were numeric but outside the 37 legal positions. All positions occurred at least once. The [game counts](reference.json) and [model counts](model.json) agree on every class.

The [outer theorem](../specs/Lib.antt) composes the checked [token rules](../../numerals/specs/Lib.antt) and [earlier wheel geometry](../../roulette/specs/Lib.antt). It covers amount classification and the exact reason for each input within the [contract](../CONTRACT.md). The link to JavaScript semantics is a separate derivation and empirical comparison. The bound is 32 UTF-16 code units. A supplementary character uses two units, and a request string may exceed the bound. The [storage definition](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma#L1792) uses a 32-character field. The route, error wording, persistence and settlement are outside the theorem. The [previous study](../../roulette/results/REPORT.md) followed a stored value through settlement with synthetic balances.

## Compute benchmark

All four workers start from a decoded kind, the amount and the original value. The two Node modes construct JavaScript strings during parsing. Rust stores a fixed array of 32 code units per row. Rattle stores a common buffer and a slice per request. All value interpretation and reason selection happen inside each timed pass. The separate token grid is outside the benchmark. The table shows median ms per 120,000 validation requests with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 26.544 (25.729–27.742) | 29.489 (28.486–31.042) |
| Numeric Node | 5.588 (5.351–5.883) | 6.128 (5.894–6.516) |
| Rust | 3.911 (3.766–4.125) | 4.608 (4.344–4.925) |
| Rattle | 6.263 (6.012–6.628) | 7.056 (6.868–7.525) |

The original game validation and error projection took **4.24×** and **4.18×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **0.89×** and **0.87×**. Rust led Rattle in **128 of 128 ordered** and **128 of 128 shuffled** pairs. Direct Node uses built-in JavaScript number conversion and decimal prefix parsing, while Rust checks the grammar and uses its standard binary64 parser for decimal values. The Rattle version makes the classification explicit with integer arithmetic. Numeric Node had a lower median than Rattle in both orders.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 129.226 | 225.427 | 52.239 | 430.175 | 110.58 |
| ordered | Numeric Node | 129.419 | 229.778 | 20.875 | 404.779 | 110.59 |
| ordered | Rust | 0.874 | 17.514 | 3.952 | 29.780 | 17.88 |
| ordered | Rattle | 0.459 | 26.867 | 5.935 | 37.878 | 6.65 |
| shuffled | Game projection | 130.226 | 221.155 | 55.763 | 429.120 | 110.47 |
| shuffled | Numeric Node | 132.420 | 220.210 | 32.502 | 400.291 | 111.20 |
| shuffled | Rust | 0.906 | 17.710 | 4.361 | 29.832 | 17.93 |
| shuffled | Rattle | 0.441 | 27.039 | 6.976 | 39.319 | 6.64 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Ordered inputs ran first. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 342,999. Each checksum sums the integer outputs excluding row IDs. All 168 full output files matched byte for byte. [Raw data](timing.json) and [reader](check.py).

## Verification and authoring

The [first token build](build.json) stopped after 17.81 seconds. The out-of-range field accessor needed the standard theorem that an out-of-bounds list access returns no element. With that lemma the library and tests took 15.01 and 22.23 seconds. The outer library and tests passed in 22.69 and 20.71 seconds. Sharing one checked accessor and rejecting amount errors before parsing brought the final commands to 17.87 and 19.48 seconds on a warm cache. These durations do not isolate the effect of the edits.

Both checked programs matched every token and validation row. The [alternative](../controls.py) delays the amount rejection until after value parsing and uses [different arithmetic branches](../../numerals/controls.py). Eight token and five validation test groups passed on both versions. The original bodies rejected all 28 targeted proof faults. We checked the 13 token failures before sharing the accessor and again after integration. Both runs rejected all 15 outer faults. Four faults included concrete witnesses. The two classifiers rejected 52 and 60 damaged log copies per run. Four valid and 18 invalid [framing cases](../wire.py) distinguished malformed text inside a valid record from an unreadable record. An initial integration launch omitted the token contract from the local snapshot. Restoring the pinned file allowed the complete verification script to run.

The link took 16.51 seconds at 1,419,680 KiB peak. The final validator and test theorem actions took 4.50 and 5.41 seconds, its adapter theorem 4.42 seconds and the verdict 5.52 seconds. Actions overlap and can reuse cached dependencies. Rust compiled in 0.63 seconds at a different assurance level.

The numeric, outer validator, replay and benchmark authors took about 436, 335, 359 and 105 seconds respectively including tool waits. These tasks can overlap and exclude the host's specification, reference, simplification, reports and review. No human code repair was needed. [Reproduction](../README.md).
