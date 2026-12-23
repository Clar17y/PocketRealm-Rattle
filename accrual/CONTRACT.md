# Signed turn accrual and valid amounts, v1

Study the pinned [turn calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/turns/turnCalculator.ts) and [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/turnBankService.ts). Earlier [capped read](../regen/CONTRACT.md) and [conditional write](../bank/CONTRACT.md) contracts deliberately excluded negative elapsed time. Keep those studies unchanged. This experiment checks the uncapped helper including clock reversal, and separately probes calls to the real service with synthetic rows.

## Time and credit

A caller supplies elapsed milliseconds as an absolute integer through 31,536,000,999 and a direction flag. Backward means the supplied last regeneration time is later than now. Start with zero stored whole turns and 0–99 hundredths of progress. The nonnegative rate is finite binary64 in [0,1,000]. The default rate is one and the Champion rate is 1.1. Treat signed zero as positive.

Multiply rate by 100 in binary64, round the product to the nearest integer with positive half ties up and use that fixed rate for every whole second. The number of ticks is floor of signed elapsed milliseconds divided by 1,000. For a backward interval use the negative ceiling of the magnitude divided by 1,000. Negative one millisecond therefore counts as a full negative tick.

Form signed hundredths by adding progress to ticks times the rounded rate. This domain never reaches Number.MAX_SAFE_INTEGER turns and the helper's cap is inactive. Whole credit is the mathematical floor when dividing signed hundredths by 100. Progress is the Euclidean remainder from 0 through 99. Return the magnitude of the tick count, rounded rate, nonnegative whole credit, nonnegative whole debt, and progress. Credit minus debt is the signed result. At most one can be positive. Their difference times 100 plus progress must reconstruct the signed hundredths exactly. Compare both public functions with this decomposition even for timestamps in the future.

## Amount validation

The amount, lower bound and upper bound are finite binary64 in [-2⁵³,2⁵³]. Both bounds are inclusive and may be fractional, negative or inverted. Accept the amount exactly when it is integral, at least the lower bound and at most the upper bound. No independent positivity test applies here. Check nonfinite arguments separately at the API boundary. This is a helper predicate, not a spending decision.

The [formal predicates](specs/Lib.antt) cover normalized numeric inputs. Date construction, resolving service tiers, persistence and transaction behavior stay outside the proof. Compare caller-visible consequences of a future timestamp with the unmodified service in isolation. Preserve all disagreements and do not change the gameplay.
