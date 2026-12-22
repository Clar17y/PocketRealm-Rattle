# Turn regeneration experiment

The [contract](CONTRACT.md) and [formal predicates](specs/Lib.antt) were fixed in commit `8f4e075` before the [Rattle implementation](src/lib.rt) was written. The implementation agent received the read contract and example inputs separately from the test grids. The goal is to check the exact read and the minimum number of whole seconds needed to reach capacity for both PocketRealm tiers.

**Both implementations passed the native verifier and matched TypeScript byte for byte.** The original candidate at `2890646` passed on its first native attempt. The [alternative](alternative.rt) passed with the same preconditions, postconditions, AnTT definitions, default tactic and tests. On the free tier it adds whole ticks directly. On Champion it counts down from the first full tick and reconstructs the balance from the deficit.

The proof covers the two total read functions across the [bounded domain](CONTRACT.md) under the [pinned trust assumptions](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md). The capped quantity must reconstruct exactly from whole turns and hundredths. For any present wait, credit at the indicated tick reaches the limit and stays strictly below the limit plus one tick of credit. This makes one fewer tick insufficient. The existing [spend](../CONTRACT.md) has a separate proof. Tier dispatch, parsing, composition, persistence and TypeScript equivalence have no end-to-end functional proof.

The [benchmark report](results/REPORT.md) compares five implementations and separates verification costs from runtime. For the million-row warm loop the speedup over the game API was 12.61× in original order and 6.18× shuffled. The numeric Node and Rust controls substantially change what one can infer from those ratios.

## Check the reference behaviour

Follow the [root setup](../README.md#reproduce-from-source) to pin the game checkout. Node 24.24.0 can run this check without the Rattle compiler.

```bash
node measure/check-regeneration.mjs game
```

The [additional cases](../measure/check-regeneration.mjs) compare the actual TypeScript calculator and service reads against a binary search for the first tick that fills the bank. All service probes use synthetic rows in memory.

| Tier | Reads | Full | Waits checked for minimality | Composed spends |
|---|---:|---:|---:|---:|
| Free | 74,100 | 52,300 | 21,800 | 365,200 |
| Champion | 81,180 | 39,770 | 41,410 | 400,700 |
| Total | 155,280 | 92,070 | 63,210 | 765,900 |

The grid covers every initial hundredth, both sides of the first full tick, millisecond boundaries around powers of two and the upper elapsed-time bound. The TypeScript run on 22 December 2026 found zero mismatches. Of the 765,900 rows, 747,578 had input combinations absent from the original million. The row counts measure test coverage on selected inputs.

## Two observations from the service

- A free bank that starts at 64,799 reports 1,000 ms to capacity at 999 ms elapsed. One millisecond later it reads as full. The reported wait measures whole ticks from the credited snapshot.
- A Champion starts at 95,039 with zero carry. After nine seconds the displayed balance is 95,040. Spending two turns leaves 95,038 and the write stores 90 hundredths. A further 110 hundredths fills the bank in one second. Clearing progress at the cap would require two seconds. This is a recorded write behaviour, outside the read proof.

## Check the arithmetic model

With Python 3.11 or later and `z3-solver==4.13.3.0` in an isolated environment, run the [model checker](check_model.py).

```bash
python3 regen/check_model.py
```

The independent integer model passed for the full pilot domain, including intermediate unsigned bounds and the redundant early exit. It produced ten witnesses across two tiers. Native Rattle proof results below come from separate Bazel builds.

## Verify the Rattle source and replay

After the compiler and baseline setup in the root instructions, run the [verification script](../scripts/verify-regeneration.sh).

```bash
bash scripts/verify-regeneration.sh
```

This builds the checked library, runs [14 assertions in three tests](src/tests.rt) and checks the linked [adapter](replay/src/main.rt). The script compares every byte of the balance, effective carry, time to full and remaining balance after spending. The original 1,000,000 and additional 765,900 rows each contain distinct input tuples. They share 18,322 tuples. Both matched in full for the original, alternative and both early-exit variants.

## Where the tests and proofs disagree

The pinned [calculator tests](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/turns/turnCalculator.test.ts) all passed on the original. The same suite passed when the wait was rounded down. A bank with 64,799 turns and one hundredth still needs 99 hundredths. The faulty calculation reports a present wait of zero, yet the next tick is required. Two [additional tests](cap-wait.test.ts) now expose that fault without changing the game.

| Change | Failures in 28 original tests | Rows different in original million | Native Rattle evidence |
|---|---:|---:|---|
| Round elapsed milliseconds to nearest tick | 1 | 170,400 | Credit fails at (0, 0, 500) for both tiers |
| Discard the stored fraction | 1 | 422,235 | Credit fails at (0, 1, 0) for both tiers |
| Round the wait down | 0 | 421,750 | Earliest fails at (64,799, 1, 0) free and (95,038, 91, 0) Champion |
| Reject a spend equal to the balance | 1 | 113,189 | Outcome and exact spend fail with balance 1, cost 1 |
| Use a strict stored-balance shortcut before the final clamp | 0 | 0 | Inclusive and strict shortcuts both prove and replay |
| Make the final clamp strict | — | — | At either exact cap with zero carry and zero elapsed, returns a present zero wait |

Each read example lists stored turns, hundredths and elapsed milliseconds. The TypeScript counts come from independent source edits and refer to the selected grid. The last row is an extra Rattle fault. Rejected Rattle programs never reached runtime tests. The [control runner](controls.py) requires the failed theorem, the affected clauses and concrete witnesses from both tiers or the spending rule. A build failure alone cannot pass this check. Local diagnostics go in `ordered/controls/`.

With the pinned Vitest 4.0.18 available, run `node measure/vitest-controls.mjs game /absolute/path/to/node_modules`. This optional check uses Git archives of the pinned sources, the actual Vitest configuration and [the same five edits](../measure/turn-mutations.mjs) as the model comparison. The second argument defaults to `game/node_modules`. No server or database is involved. An isolated run of the unmodified game-engine suite passed 806 tests in 34 files. This was the engine suite only.
