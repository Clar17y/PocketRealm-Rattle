# Conditional actions, fallback and costs, v1

Compare the pinned [condition evaluator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/conditionEvaluator.ts), [action resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/actionResolver.ts), [two effect predicates](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateEffects.ts#L231-L237) and the initial choice and cost phases of [combat helpers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/combatHelpers.ts). Round all floating operations separately to binary64. Boolean flags are zero or one. The [formal predicates](specs/Lib.antt) define the numerical behavior.

## Conditions on a supplied list of effects

Represent an effect relative to a selected actor and requested name. Add the following bit values when true. Each category is resolved by the caller.

| Bit value | Meaning |
|---:|---|
| 1 | Effect targets this actor |
| 2 | Same name |
| 4 | Positive modifier |
| 8 | Negative modifier |
| 16 | Potion sickness |
| 32 | Pinned stat |
| 64 | Positive rounds remaining |
| 128 | Positive resolved damage per round |
| 256 | Magic damage type |

Missing and zero damage are equivalent. Negative damage is excluded. Effect tests require this actor. Mode 0 matches the requested name regardless of modifier. Mode 1 additionally needs a positive modifier. Mode 2 is a negative modifier excluding potion sickness and positive periodic damage. Mode 3 is positive magic damage per round. Mode 4 is a pin with positive rounds. Only mode 4 tests the duration. Check single entries and the existence of a match in an arbitrary finite list.

Condition 0 means absent and always fails. Conditions 1 and 2 respectively use strict below and above comparisons against a whole percentage threshold from 0 to 100. The caller supplies the chosen HP, stamina or mana pair. Current and maximum each range from 0 through 1,000,000. Use zero for a zero maximum and otherwise divide first, then multiply by 100. Conditions 3–6 are has buff, has debuff, no buff and no debuff. A named debuff test uses mode 0 even if the modifier is positive. Named buff tests use mode 1. Condition 7 is any stat debuff or magic damage over time. Condition 8 is any magic damage over time.

## Decision for a living actor

For a nonempty template of 1 through 64 slots and one-based round from 1 through 4,294,967,295, use zero-based (round minus one) modulo length. The caller supplies the selected slot. It contains a base action, an optional then action and a condition. Resolve the then branch only when present and the condition is true. A missing condition implies false. A missing definition is distinct from a missing then branch.

Each action descriptor identifies an absent definition (0), ordinary action (1) or stamina potion (2) with costs from 0 through 1,000,000 each. Stamina and mana are whole amounts from 0 through 1,000,000. Either branch is affordable when the definition exists, mana suffices and stamina suffices or is waived for a stamina potion. The stamina waiver never waives mana.

* Report the intended branch (0 base or 1 then), even on failure. A current pin forces the shared free defend fallback before affordability, with forced flag one, exhaustion zero and no alternate. Otherwise an unavailable or unaffordable intended action falls back to defend with exhaustion one. Reason 0 is none, 1 stamina, 2 mana, 3 both, 4 invalid action. For an unaffordable potion whose mana is short, the reason still considers both **unwaived** deficits. A missing definition has reason 4.
* Return the actual branch (0 base, 1 then, 2 fallback). An affordable definition on the other branch is exposed only on success and only when both a condition and a then ID exist. Alternate codes are 0 absent, 1 base, 2 then. Never silently select the other action on exhaustion.
* The shared defend fallback is a zero-cost defensive action with 0.35 reduction. Record and check the original constant separately.

## Pair interactions and resource state

For one side, an offensive nonmagic action against physical avoidance guarantees a miss. Magic against resistance guarantees a miss even if the action is nonoffensive. Against a channeling defender an offensive action gets 1.5 times damage, otherwise 1.0. The two flags are independent. Return the supplied defender reduction or zero if absent. Apply the rule symmetrically.

A defined action deducts its cost only when not exhausted and not already paid. Add the per-round regeneration after deduction and cap at maximum. Do not insert a lower clamp. Model one resource at a time with current, maximum and cost integral from 0 through 1,000,000 and a nonnegative finite binary64 regeneration value up to 1,000,000. Return the exact amount including possible negative values. The helper advances the template round by one unconditionally. Test both resources and the round together. This is a projection of one helper, not a claim that every artificial combination can occur after a real potion use.

Replay the pinned pure APIs and participant helper branches including pins, invalid IDs, effects on other actors, threshold neighbors, actual fallback object, exhausted and paid cases. Keep string-to-flag conversion, object mutation, action definition lookup, alive filtering, potion application, supportive targeting, damage application, storage and the rest of the combat loop outside this proof. Never change a gameplay rule to make a test pass.
