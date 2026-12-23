# Combat stats and physical damage arithmetic, v1

Use the pinned [calculator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts). Test the original functions with recorded uniform draws and preserve the order of binary64 operations. This expands the earlier [raid damage case](../raid/CONTRACT.md) to cover weapon scaling, stat conversion, bonus crit rates and multipliers. Hit probability curves with fractional powers are a separate experiment.

## Stats

All integer inputs are nonnegative through 1,000,000 unless stated. Skill codes are 0 melee, 1 ranged, 2 magic. Scaling mode 3 means weapon. Weapon code 3 means no weapon skill.

* An explicit scaling skill wins. Weapon mode selects the equipped skill if present, otherwise the highest level with ties broken in melee, ranged, magic order. Use three independent levels, three weapon powers and three corresponding attributes (strength, dexterity and intelligence).
* For the selected skill, total attack is level plus weapon power plus the attribute. Accuracy is floor(level divided by two) plus equipment accuracy plus the attribute. Minimum damage is one plus floor(attack divided by five), maximum five plus floor(attack divided by two). Return the selected skill and all four numeric fields. The per-action calculator and player builder must agree on shared values with the same inputs.
* For a player, clamp current HP to maximum. Pass through maximum HP, armor as defence, magic defence, dodge and attribute evasion. Speed is floor(evasion divided by ten). Use magic damage only for magic style. Copy the supplied crit chance and damage bonuses, using zero for an absent bonus. Equipment health is already represented by the supplied maximum. For a mob, an optional current-HP override and an optional maximum-HP override individually replace template HP. A current override is **not** clamped to maximum. Attack and accuracy both use template accuracy. Pass through defences, both damage bounds and the damage type. Template evasion becomes dodge. The separate evasion and speed fields are zero.

## Rolls and mitigation

Inputs are inclusive integer damage bounds with 0 ≤ low ≤ high ≤ 1,000,000, speed, dodge and evasion, a finite defence from -1,000,000 through 1,000,000, finite crit chance and crit damage bonuses each from -10 through 10, and four independent binary64 draws in [0,1). The caller maps missing or nonfinite defence and bonuses to zero before the checked kernel and tests that normalization with the original API.

1. The first draw gives floor(draw times 20) plus one. Apply the same d20 formula to the second and add speed. The third gives floor(draw times (high minus low plus one)) plus low. Always consume that draw even if the range is a singleton. The fourth draw is a critical hit strictly below the sum of 0.05 and the crit chance bonus, clamped to [0,1]. Add dodge and evasion for avoidance.
2. Use the nonnegative part of defence. Divide it by itself plus 100 for reduction. Multiply raw damage by one minus reduction, floor and raise to at least one for the unmodified hit.
3. For a critical hit, add the damage bonus to 1.5 and clamp at zero. Multiply raw damage by this multiplier and floor **before** applying the same defence rule. A noncritical hit reports multiplier one. Return the two d20 results (the second with speed), raw damage, crit flag, actual multiplier bits, reduction bits, avoidance, unmodified hit and final hit. Compare exact bits of returned doubles. Directed cases must include damage bonuses coming from the earlier ordered equipment addition rule.

The [formal predicates](specs/Lib.antt) use nonnegative integers for converted and floored quantities, widening when necessary. Test the score and stat helpers on actual pinned objects and exercise the stat-to-roll flow with coupled inputs. String decoding, object defaults, nonfinite normalization, random generation, hit curves, weapons being equipped, actual opponent selection, damage application and storage are outside the proof. The projection is of the numerical functions, not a full combat round.
