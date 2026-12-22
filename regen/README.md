# Turn regeneration experiment

The [contract](CONTRACT.md) and [formal predicates](specs/Lib.antt) were fixed in commit `8f4e075` before the [Rattle implementation](src/lib.rt) was written. The implementation agent received the read contract and example inputs separately from the test grids. The goal is to check the exact read and the minimum number of whole seconds needed to reach capacity for both PocketRealm tiers.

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

The solver checks the integer arithmetic and intermediate unsigned bounds for the full pilot domain. It also checks the effect of changing a redundant early exit and gives concrete examples for faulty changes. The solver works on a separately written model. Rattle must still check the source and its own proof obligations.

## Verify the Rattle source and replay

After the compiler and baseline setup in the root instructions, run the [verification script](../scripts/verify-regeneration.sh).

```bash
bash scripts/verify-regeneration.sh
```

This builds the checked library, runs [boundary tests](src/tests.rt), then passes the two grids through the [adapter](replay/src/main.rt). Every output row must match the pinned TypeScript reference byte for byte, including the balance, effective carry, time to full and remaining balance after spending. The original million and additional grid overlap, so their row counts should be reported separately.
