# From caller inputs to probability results, v2

Compose the [score](../accuracy/CONTRACT.md), [exploration](../exploration/CONTRACT.md) and [power](../power/CONTRACT.md) rules in a single checked library. Previously the power calculation had its own proof and replay checked how callers used it. The new postconditions must start from the caller's inputs. No supplied ratio, exponent, power, rate, probability or decision may stand in for a calculation.

All numerical fields described as bits are unsigned 64-bit binary64 encodings. Use the pinned arithmetic graph, including every individual rounding and fused operation. Use positive zero for optional defaults. Compare returned floating fields by their bits. The rule is total over the encoded arguments. Runtime compatibility is tested only within the following bounds on the pinned platform.

## Correcting the treatment of zero

The [first rule](https://github.com/Clar17y/PocketRealm-Rattle/blob/ca67e9d3237e089a8e6e263b3b1899c1adbd1fc1/curves/CONTRACT.md) reused Rattle's maximum with the input as second operand. This preserves negative zero on a tie. The game's maximum with positive zero returns positive zero. In the hit calculation, convert either sign of zero to positive zero before clamping any supplied score or chosen roll. This applies to a generated roll as well. Preserve every previously accepted bit pattern, including both signs of zero, infinities and NaNs. The change fixes the returned encodings while preserving the draw counts and hit decisions in the failing grid.

## Hit breakdown and roll

Use the [pinned damage calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts#L33-L84). Mode 0 is PvP, 1 open world, 2 expedition, 3 world boss. Each score may be finite with magnitude through 1,000,000 or a nonfinite binary64 value. Normalize nonfinite hit scores to one and nonfinite avoidance to zero. Clamp hit to at least one and avoidance to at least zero. Return both normalized scores and the actual chance. Apply the mode bias, exponent and two-sided chance clamp from the earlier contract, using the verified compatibility power function directly on the rounded ratio and exponent.

A missing or null roll consumes one supplied generator draw from [0,1). A present roll consumes none, even if it is NaN or infinite. A present finite roll has magnitude through two. Replace a nonfinite chosen roll with zero before clamping to [0,1]. A hit requires the resulting roll to be strictly below the returned chance. Return the three breakdown fields and the roll bits, landed flag and draw count. Probability-only queries use no randomness.

## Cumulative probability and exploration estimate

Use the [pinned estimator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/probabilityModel.ts#L40-L119). Turns are integers from zero through 2,500. For a finite rate from −1 through 1,500, zero turns or a nonpositive rate gives zero. At least one with positive turns gives one. Otherwise use one minus the verified power of the rounded complement to the turn count. The inactive branches must bypass exponentiation.

A numeric third argument gives the spawn multiplier. Default a missing third argument to numeric one. The numeric form ignores object site, resource and cache values and takes an optional fourth argument as the cache rate. The object form defaults each absent or null multiplier to one and takes the cache override from its own field, ignoring the fourth argument. In either form, use 0.0002 only when the selected cache override is absent or null. Explicit zero must survive. Model presence with flags, where zero means absent and one means supplied. In the numeric form an absent spawn means the default argument.

Use finite multiplier inputs in [0,1,000], optional cache rates in [−1,20] and an already resolved exit input in [−1,400]. Map an absent or null exit to positive zero. Inputs to the estimate use positive zero for either signed zero. Do not apply a second progress bonus. Ambush rate is 0.005 times spawn. Site rate is 0.0015 times spawn, then times site. Resource rate is 0.0005 times resource. Expected ambush and site counts multiply those actual rates by turns, with no clamp. Return turns, five cumulative probabilities in ambush, site, resource, cache and exit order, and both expectations. Prove every returned field from the flags, rates and turns.

## Limit of the claim

The formal result describes these numerical projections. It excludes JavaScript property and type inspection, null decoding, the actual random generator, effectful getters, string mode mapping, serialization and surrounding game state. Power equivalence to another runtime remains an empirical question. Test the original API against both checked implementations on the earlier fixtures and additional cases for omission, conflicting overrides, nonfinite values, both signed zeros in hit inputs, ties, tiny probabilities and extreme products. Preserve all inputs, every recorded disagreement and the original programs.
