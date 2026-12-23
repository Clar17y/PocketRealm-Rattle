# One combat reward can consume three XP Boost Scroll uses

The [shop definition](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed.ts#L393) describes a 10% bonus for the next 100 XP-granting actions. In a [synthetic call](../service.mjs) to the game's combat reward splitter, one 300 XP reward divided equally among melee, ranged and magic left **97 uses**. Each skill received 110 XP. Each had its own successful grant and consumed one use.

## The last use can go to a capped skill

Give a player one use, a capped melee window and a fresh ranged window. Both skills request 100 XP at the same instant. The [splitter](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combatOrchestrationService.ts#L289-L340) processes melee before ranged. In the pinned [grant service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/xpService.ts#L33-L94), the [buff decrement](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/buffService.ts#L57-L76) happens before the efficiency calculation.

| Calls | Melee credit | Ranged credit | Character XP | Remaining uses |
|---|---:|---:|---:|---:|
| Game split, melee first | 0 | 100 | 30 | 0 |
| Same two grants in reverse order | 0 | 110 | 33 | 0 |

The second row calls the grant service directly in the opposite order. The splitter itself keeps melee first. The first row was reproduced by both the splitter and direct calls. The [saved log](reference.json) also shows what happens for zero raw XP. No contributors or one contributor led to one zero-value grant and one use consumed. With two positive contributors and zero total XP the splitter issued no grants.

The probes load the actual game modules by pinned hash. They use an in-memory transaction client and a fixed clock for the splitter. Other service calls are stubbed to throw. The examples exercise the splitter and the functions it invokes for XP. They do not execute loot or a whole combat route. No live player or database was involved.

## How many uses produced zero base credit?

The [fixture](../reference.mjs) compares the calculator projection with the two-skill grant and buff services after each successful call. It contains 12,000 synthetic histories with 74,687 grant events and 33,621 uses consumed. The input distribution deliberately includes capped and zero-amount requests.

| Reason for zero base XP on a consumed use | Uses |
|---|---:|
| Zero raw request, including capped cases | 3,931 |
| Positive raw request at zero efficiency | 4,799 |
| Positive raw request and efficiency, rounded to zero | 796 |
| Total | 9,526 |

These categories are disjoint. One example starts at 6,999 of 7,000 combat XP, then requests one XP. Efficiency is positive but the rounded amount is zero. The last use in another step of that history follows a reset. A raw request of 8,000 credits 8,800 with the scroll and records 8,000 toward the 7,000 window cap. The cap affects efficiency for subsequent calls. It does not clip the current grant.

## The window starts when the next grant arrives

The [calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/skills/xpCalculator.ts#L75-L154) divides 24 by 12 to obtain two windows per day. Combat has a 7,000 XP window cap. Gathering, processing and crafting have 10,000. Local hour gives a display index. Actual resets compare timestamps.

Take an anchor at zero. A player returns after 36 hours and five seconds and fills the new window. At hour 48 another grant still gives zero. Five seconds later the full 12 hours have elapsed and 500 XP is credited. The first delayed grant set the anchor to the time of that grant. The histories include 39,204 resets, of which 34,320 occurred more than 12 hours after the stored anchor.

The [independent model](../model.py) recomputed the exact binary64 decisions with integer ratios and compared the trace and final state for every history. It then changed one rule at a time.

| Hypothetical change | Histories with a different output | Histories with different total credited skill XP |
|---|---:|---:|
| Reset on a change of epoch-aligned 12-hour bucket | 4,619 | 2,865 |
| Advance by whole elapsed windows on reset | 9,850 | 1,216 |
| Preserve a use when base XP is zero | 5,819 | 2,281 |

The bucket variant resets even when crossing backwards into a different bucket. The second rule still checks elapsed time and moves the anchor by a multiple of 12 hours. The third changes only which uses carry forward. These counts describe the fixture. They are not estimates of player behavior.

## What the proof covers

The [kernel](../src/lib.rt) proves the two windows per day, category caps, rolling balances and timestamps for both skills, every credit and exact efficiency, and consumption of the shared uses across up to 256 grants. A separate [formal rule](../specs/Lib.antt) defines the trace. The proof assumes ordered successful calls, fixed percentages and the supplied initial state. It excludes real locking, failure and rollback, upstream splitting, persistence and level recalculation. The three-skill example is service evidence outside the two-skill theorem.

## Compute benchmark

The [game projection](../game.mjs) runs the pinned reset, award and character calculators, creates Date objects and computes the rolling update. It supplies zero prior skill XP and level one for the independent award projection. The calculator still computes a level that the trace omits. The numeric workers compute just the selected credits, balances and flags. The synthetic transactions, service imports and combat split probes are outside all timings. The table shows median ms per 12,000 histories with the middle 50% in parentheses. Warm timings include only computation and output stores.

| Worker | Ordered | Shuffled |
|---|---:|---:|
| Game projection | 19.400 (18.663–20.409) | 20.392 (19.627–21.536) |
| Numeric Node | 2.299 (2.183–2.443) | 2.335 (2.235–2.487) |
| Rust | 1.157 (1.121–1.227) | 1.196 (1.141–1.276) |
| Rattle | 1.880 (1.813–2.014) | 1.902 (1.807–2.057) |

The game projection took **10.32×** and **10.72×** the Rattle time for ordered and shuffled inputs. Direct numeric Node took **1.22×** and **1.23×**. Rust led Rattle in **128 of 128 ordered** and **127 of 128 shuffled** pairs. In the fresh-process results, Rattle finished earlier than Rust in both orders by median.

### Fresh processes

Medians in ms except peak memory. The filesystem cache was warm. Both Node modes load the pinned game code using Git. The native programs were already compiled. Node and Rust parse whole buffers, and Rattle streams lines. Total includes startup, validation, buffer setup, first pass, checksum, output, memory sampling and exit. The full hash check follows shutdown. Peak is the worker’s own Linux `VmHWM` after output and before exit. Git child processes are excluded.

| Order | Worker | Startup | Parse | First pass | Total | Peak MiB |
|---|---|---:|---:|---:|---:|---:|
| ordered | Game projection | 127.630 | 40.118 | 69.073 | 315.692 | 153.45 |
| ordered | Numeric Node | 128.818 | 28.987 | 11.628 | 259.028 | 130.61 |
| ordered | Rust | 0.952 | 5.238 | 1.145 | 32.917 | 8.39 |
| ordered | Rattle | 0.484 | 7.402 | 1.907 | 29.087 | 7.71 |
| shuffled | Game projection | 131.158 | 48.303 | 154.530 | 419.421 | 152.88 |
| shuffled | Numeric Node | 127.350 | 35.418 | 9.415 | 264.552 | 131.11 |
| shuffled | Rust | 0.984 | 5.335 | 1.158 | 34.211 | 8.39 |
| shuffled | Rattle | 0.470 | 7.619 | 1.998 | 29.862 | 7.71 |

The fresh totals depend on parsing and formatting as well as computation. They do not predict request latency.

### Measurement protocol

The [matched driver](../../measure/matched.py) pinned all workers to Linux CPU 15 under Ubuntu 24.04 on WSL 2, Ryzen 7 5700X3D. Each order used eight process groups with twelve discarded and sixteen measured passes each, then thirteen fresh groups with the first discarded. Positions and immediate neighbors were balanced. Passes in the same process are correlated. Ordered inputs ran first. Shuffling permuted intact input and answer pairs with seed 20261222. All 1,896 checksums matched 119,155,793,992,502. The checksum folds each floating result by XOR of its two unsigned 32-bit halves. All 168 full output files matched, including exact floating-point bits. [Raw data](timing.json) and [reader](check.py).

## Cost, corrections and controls

The [first two attempts](build.json) stopped after 17.32 and 10.48 seconds. The specification needed a type annotation for the pair containing the next timestamp and balance. [The correction](https://github.com/Clar17y/PocketRealm-Rattle/commit/62e2559106384af1e7edfac1448db3fd983ccc95) changed neither component. The original implementation then passed seven native groups. The library and test commands took 23.34 and 30.04 seconds. Linking took 18.36 seconds and peaked at 1,397,080 KiB. The library and test theorem actions took 4.99 and 14.02 seconds. The replay theorem and verdict took 5.19 and 5.77 seconds. Cached dependencies and overlapping actions limit comparisons with the 0.48-second Rust build.

Both implementations passed whole-program O3 verification with fallback disabled and matched every history. The [alternate](../controls.py) uses saturating subtraction for remaining uses and different branches for reset and skill choice. All 18 deliberate faults reached the expected proof failures twice. Five failures included concrete witnesses. The checker refused 72 damaged diagnostics per run and the adapter refused 14 malformed histories.

Exposing six earlier arithmetic functions changed their visibility only. Both previous progression implementations passed their original 1,000,502 curve rows, 200,000 grants and two threshold probes. All eight previous faults were still rejected. The earlier linear worker reproduced its exact executable hash.

The library, replay and benchmark authors took about 517, 383 and 91 seconds respectively, including tool waits. This excludes the host's type annotation, final checks, service probes, report and review. No human code repair was needed. [Reproduction](../README.md).
