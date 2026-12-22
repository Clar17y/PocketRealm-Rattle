# Regeneration and time to cap, v1

The pinned [calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/turns/turnCalculator.ts) reads two fixed tiers. Its [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts) uses zero effective progress for a full bank when calculating the wait. We preserve that behaviour in this read experiment.

| Function | Cap in whole turns | Rate in hundredths per second |
|---|---:|---:|
| `read_free` | 64,800 | 100 |
| `read_champion` | 95,040 | 110 |

Both functions accept a stored balance from 0 to 95,041 inclusive, a carry from 0 to 99 inclusive and elapsed milliseconds from 0 to 31,536,000,999 inclusive. All are unsigned integers. These bounds include initially overfull banks and elapsed times beyond 32-bit milliseconds.

## Required result

1. Each function must terminate without a panic on this domain. Credit only complete seconds. The credited quantity in hundredths is the smaller of the scaled cap and `100 * stored + carry + floor(elapsed_ms / 1000) * rate`.
2. Return whole turns and a remainder below 100 that reconstruct that quantity exactly. A bank at capacity always has zero effective remainder, including when stored turns already exceed the cap.
3. Return no wait exactly when full. Otherwise return a positive multiple of 1,000 milliseconds. Adding that many whole seconds of credit must reach or exceed the cap. One fewer second must fall short. This is the minimum wait from the credited snapshot. A partial second already elapsed since the last tick does not reduce it.
4. In the replay, pass only the displayed whole balance to the existing [spending rule](../CONTRACT.md) with a positive cost up to 95,042. Check this composition against TypeScript. The wire format uses `-1` for absent values.

The [formal predicates](specs/Lib.antt) describe the read in natural numbers. The pure spending function retains its existing contract. The command-line parser, tier dispatch, composition in the adapter and service write path are outside the read proof.

## Boundaries of this experiment

A simulated free balance of 86,400 reads as 64,800 immediately. We have made no decision about protecting a starter grant. A simulated Champion with 95,039 turns and no carry reaches the cap after one second. A subsequent spend can save fractional progress from the uncapped calculation. The read contract makes no claim about the persisted fraction. Entitlement changes, negative elapsed time, clocks, transactions and races are outside this pilot.
