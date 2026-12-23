# Combat hit curves and the power boundary, v1

The [pinned TypeScript](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts#L33-L84) computes a nonlinear hit chance and compares a recorded roll with a strict inequality. Its runtime supplies binary64 exponentiation. [Rattle’s ordinary power implementation](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/library/core/src/num/elementary/power.rt#L135-L144) has its own model. The study tests whether those operations are interchangeable. Do not assume bit agreement, hide discrepancies behind a tolerance or fit an implementation to a reference grid.

## Fixed rules

All values in this section are separately rounded binary64 unless an integer mode or flag is specified. Hit and avoid scores are finite in [-1,000,000,1,000,000]. Use at least one for the hit score and at least zero for avoid. A guaranteed hit returns those scores, chance one, roll zero and true. A regular hit uses the following mode table.

| Code | Mode | Minimum | Maximum | Bias | Exponent |
|---:|---|---:|---:|---:|---:|
| 0 | pvp | 0.10 | 0.95 | 5 | 2.4 |
| 1 | pve_open_world | 0.25 | 0.95 | 3 | 1.5 |
| 2 | pve_expedition | 0.20 | 0.95 | 3 | 1.8 |
| 3 | pve_boss | 0.35 | 0.98 | 4 | 1.35 |

Add bias to the safe avoid score and divide by the safe hit score. Raise this ratio to the indicated exponent. Add one to that power and divide one by the sum. Clamp the result to the mode bounds. Clamp a supplied finite hit roll to [0,1]. Missing hit rolls consume one generator value. Supplied nonfinite hit rolls normalize to zero without consuming a draw. Only a strict comparison of roll below chance counts as a hit. The normal calculator maps nonfinite hit and avoid scores to one and zero before the score bounds. Leave these nonfinite input normalizations in the caller and replay them separately. No normalization of nonfinite scores is claimed for the guaranteed path.

The [math utilities](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/utils/math.ts) clamp with max(lower, min(upper, value)), including inverted finite limits. For randomUnit a supplied finite roll is clamped to [0,0.999999999]. A missing or nonfinite roll obtains one generator draw without that clamp. Use a resolved flag and two recorded values. Supplied numeric rolls are finite from -2 through 2 after normalization, generated values are nonnegative and strictly below one. Treat signed zero as ordinary positive zero on input.

## What to verify and challenge

1. Prove score normalization, ratio, mode parameters, clamping, guaranteed results and decision functions against the [formal rules](specs/Lib.antt). Check the native power call against Rattle’s standard power model. Keep the caller’s conversion from the prepared floats to the power function’s arguments visible. No axiom equating another engine’s power operation to this model.
2. Run a native end-to-end comparison. Record differences in power bits, final chance bits and decisions. Evaluate draws at bounds, at the reference cutoff, immediately on both sides and away from cutoffs. Check all modes. Characterize any disagreement with high-precision arithmetic on the same rounded base and exponent. A near result is not exact replay.
3. Independently test the boundaries around exponentiation. Feed the recorded intermediate power from the pinned runtime to the checked finalizer to isolate all the other operations. Compare every field exactly. Label any timing of this path as excluding exponentiation, and time end-to-end runtime calls separately if feasible. An externally supplied intermediate is not an independent native implementation of exponentiation.

The full native replacement passes its compatibility test only if all compared final chance and decision fields agree. A negative result still belongs in the research record. Do not merge it into gameplay. The source port is offline. No proof covers Node, code outside the numerical functions, actual generator quality, service I/O or the caller’s object mapping.
