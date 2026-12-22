# spendTurns v1

The caller supplies a displayed balance and a positive whole cost. Each fits in an unsigned 32-bit integer. The balance can be zero. This includes every positive cost and balance in the pilot, even a cost above the largest bank cap.

The function must terminate without a panic. When the cost exceeds the balance it must return None. Otherwise it must return Some with a nonnegative remainder that, added to the cost, equals the original balance. An exact spend must succeed with zero remaining. All sums in the specification use mathematical natural numbers.

The caller rejects a zero cost before calling the function. The pilot makes no statement about negative or fractional costs, how a displayed balance was generated, persistence, entitlements, time or concurrent updates. The replay represents None by -1 only on the wire.

The specification is Spend in specs/Lib.antt. Apply it to the balance, the cost and the returned value. Require 0 < cost, mark the function total and explicitly guarantee that equal inputs return Some 0.

The reference behaviour is the pure function in packages/game-engine/src/turns/turnCalculator.ts at 49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31. The interface is for the research worktree only.
