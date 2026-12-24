# A scroll can appear on the receipt and still be available

A character with **38 quest tokens** bought Forge Luck for 35 and returned to the Forge with three charges. A common Copper Helm had a 60% base chance. The scroll took the quote to 100%. Confirming the upgrade left three tokens, two charges and 64,496 turns. The sacrifice was gone. A private narrow-screen walkthrough ended with the exact file the independent campaign forecast.

The [original Forge handler](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts) can name Protection when the upgrade succeeds. The player keeps that charge. **Only a failure spends Protection.** Charging every effect named in the response would take away a player's next protected attempt.

[Player guide](../README.md) · [Frozen rules](../CONTRACT.md) · [Native decisions](../src/lib.rt) · [Purchase ledger](../../app/src/scrolls.rt) · [Forge transaction](../../app/src/smithy.rt) · [Build record](build.json)

## Where tokens come from

[Quest awards](../../quests/results/REPORT.md) remain cumulative. The shop records lifetime purchases, purchases this week and the remaining Forge charges. It derives the available balance from gross awards less the total cost of purchases. A reset of weekly counts leaves historical costs intact. Otherwise the start of each week would give previously spent tokens back.

The [purchase service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts) checks availability and balance before weekly and lifetime limits, then checks for an existing effect. The order matters. An underfunded player with a duplicate active effect can receive a different error if those checks are reversed. All eighteen catalogue entries participate in the reference comparison. The local shop sells the three products whose effects are implemented in this release.

A Talent Reset costs 40 tokens even when the character has spent no points. We preserved that result and added an explicit warning with the cost and refund. In an ordinary reset the previously earned experience and combat reports remain. A template can still contain an action that the character can no longer perform.

## Which attempts use a charge

The quote and the confirmed attempt use the same [Forge calculation](../../forge/src/lib.rt). Luck doubles the chance after adjustments and caps it at one. Each completed attempt, even a free one, uses an active Luck charge. On a protected failure the survivor retains the same location, condition and bonuses. A previously unnumbered stock piece can survive too. Rerolls leave both effects alone. A refused purchase or upgrade cannot change either stream of random draws.

The local game stages changes to inventory, turns, purchase history and effects on a private copy. It must be able to reopen that copy before committing the file. This checks a different failure boundary from an online service with a database and separate effect calls.

## What we tested

| Recorded check | Coverage |
|---|---|
| [Original services](token_replay.json) | 868 rows, 20 lookups, 578 admission checks, 131 purchase cases and 139 charge cases |
| [Saved campaigns](token_restart.json) | 8 groups, 26 writes, 42 refusals, 31 boundary checks and 25 damaged files |
| [Character creation](arrival_compare.json) | 16 saved snapshots |

The [original fixture](../../checks/token-reference.mjs) exercises the services with private players, transaction substitutes, purchase histories and consumption choices. The [comparison](../../checks/token_replay.mjs) checks catalogue entries, admission, purchase results and charges. Thirteen damaged versions of the expected replies were detected. These service rows supply consumption decisions. The [campaign tests](../../checks/token_restart.py) make actual Forge requests and check the resulting save bytes.

The eight groups use supplied levels, equipment, objective progress, calendar dates and random inputs. Original quest claims and bonuses fund the shop. The cases include a reset, exact payment, simultaneous scrolls, a zero-turn attempt and a protected stock item. Two submission races, two conflicts, two lost replies and a clock rollback check the transition across save and restart. The tests do not model a physical drive failure.

## Checks and corrections

The native obligations cover the purchase gates, remaining funds, weekly counters and charge decisions. They do not prove the UI, disk replacement, clock or external transactions. The [mutation controls](../../checks/controls.py) rejected thirteen new faults and produced twelve concrete witnesses. The first run expected solver examples on different clauses. We aligned those expectations with the actual diagnostics and checked that 52 altered diagnostics also failed. The final implementation shares gross-award and charge calculations across the board and shop.

## Build cost

The first library and probe run took 60.27 seconds. The final game build took 217.07 seconds and reached 5,869,052 KiB. All 556 tests across 43 targets passed, including 188 application tests. The 2,170,192-byte program matched the verification output with no outstanding axiom file. The [build record](build.json) binds 723 inputs, three observation files and four successful build attempts.

The [full verification script](../../../scripts/verify-realm.sh) took 7,222.43 seconds and reached 1,569,576 KiB. It rejected all 275 deliberate faults across the native game and completed the historical replays with the same executable.

Builds used a shared cache and could run alongside other compilation. Separate workers implemented and tested the rules, shop, transaction fixtures and timing workload. The timings exclude the time to design, generate, inspect and correct the change.

## Local requests

[First run](timing.json) · [Repeat](repeat.json) · [Driver](../../checks/tokens_bench.py) · [Check the tables](check.py)

| Measurement | n per run | timing median | timing p95 | repeat median | repeat p95 |
|---|---:|---:|---:|---:|---:|
| Quest board (ms) | 128 | 0.3564 | 0.4253 | 0.3606 | 0.4625 |
| Token shop (ms) | 128 | 0.3658 | 0.4471 | 0.3677 | 0.4345 |
| Buy Forge Luck (ms) | 128 | 3.2443 | 3.4651 | 3.2444 | 3.5259 |
| Open Forge (ms) | 128 | 0.3510 | 0.4127 | 0.3595 | 0.4445 |
| Review boosted upgrade (ms) | 128 | 0.3660 | 0.4529 | 0.3693 | 0.4433 |
| Use Forge Luck (ms) | 128 | 3.2591 | 3.5526 | 3.2629 | 3.5227 |
| Reload token shop (ms) | 128 | 0.3547 | 0.4470 | 0.3611 | 0.4367 |
| Ready (ms) | 8 | 0.5607 | 0.7690 | 0.5753 | 0.7888 |
| First quest board response (ms) | 8 | 1.0273 | 2.3418 | 1.0156 | 2.5099 |
| Process elapsed (ms) | 8 | 403.6477 | 411.7359 | 409.3302 | 410.4528 |
| Server peak (KiB) | 8 | 2222.0 | 2224 | 2218.0 | 2224 |

Each run used eight separate Linux processes on CPUs 14 and 15. In each process twenty characters spent 700 tokens on twenty purchases, consumed twenty charges and twenty sacrifices, spent 2,000 turns and advanced the adventure stream by sixty draws. Four warmups left sixteen timed cycles per process. An untimed restart and two stale submissions checked the saved outcome. Elapsed process time includes checks between requests. The server peak is the process high-water mark.

A purchase took a median of 3.2443 and 3.2444 ms. A successful upgrade took 3.2591 and 3.2629 ms. These are loopback requests with a prepared save and a local file replacement. There is no measurement of online transactions or a matched TypeScript server here.

## Checking the release after review

The preceding Forge release corrected a duplicate listing for transformed starter-region drops. The measured game included both the grouped count and the individual entry. This release includes the [inventory correction](../../forge/results/REPORT.md#checking-the-release-after-review).

One additional review case exposed a broken link after a protected failure. Two pristine pairs of Common Rat Hide Gloves had numbers 1 and 21. We selected 21 and sacrificed a different piece. Protection kept the target, but Equipment grouped both pairs under number 1. The receipt linked to a nonexistent row for 21. It now opens the exact selected copy at the Forge. Counted world items still return to the stack because those selectors can change when another copy is removed.

The [four receipt cases](protected.py) try each pair with a different sacrifice and with the other pair. They check the protection charge, lost sacrifice, surviving selection, stale submission and restart. Every resulting file had the same digest before and after the navigation change. The [release record](release.json) includes those results and the hashes of all four changed inputs relative to the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/505d3c2cbe72c064ef517154c2070b0fcd51cea7). The [inventory check](../../forge/results/inventory.py) still showed 4, 3, 2 and 0 pairs on the separate destruction path.

The last rebuild took 391.58 seconds and reached 5,952,652 KiB. All 188 application tests passed. Eight affected comparisons matched their earlier files byte for byte. The timings and full verification above refer to the measured program. The release checks cover the later display and navigation repairs.
