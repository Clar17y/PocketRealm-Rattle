# A complete two-fighter template loop, v1

Run the pinned [template combat engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateCombatEngine.ts) with a fixed recorded tape. The goal is to compare whole battles through a knockout or the 100-round limit, including every round’s decisions, damage, healing and closing resources. The proof covers the individual numerical rules. The repeated state machine is checked by replay.

## Inputs and action selection

Each combatant starts with 1–100 HP, 0–100 stamina and 0–100 mana. All caps are 100. Speed is 0–30. Physical and magic defences are 0–100. Damage bounds satisfy 1 ≤ low ≤ high ≤ 60. Both have physical base style, zero additional critical bonuses, no per-action scaling object and no inventory. Use open-world combat with accuracy 10, dodge 7 and evasion zero. The [hit curve](../accuracy/CONTRACT.md) has ratio one and chance 0.5. The recorded tape has 802 integer codes from zero to 999, each representing the rounded binary64 quotient by 1,000. Consume exactly two initiative draws, then at most four per side per round. Greater speed plus d20 acts first for the whole battle, with a tie going to A.

Two unconditional slots alternate, starting with the first. Use the actual base action definitions below. An unavailable or unaffordable action becomes free defend. Potions always fall back to defend here because inventory is empty and slots have no alternate. HP potions require stamina while stamina potions waive that check. Neither potion spends resources when unavailable.

| Code | Action | Stamina | Mana | Behavior |
|---:|---|---:|---:|---|
| 0 | defend | 0 | 0 | Reduce damage by 35% |
| 1 | normal_attack | 20 | 0 | Physical ×1 |
| 2 | fire_bolt | 0 | 15 | Magic ×1.2 |
| 3 | counter | 35 | 0 | Avoid physical |
| 4 | ward | 0 | 30 | Avoid magic |
| 5 | minor_heal | 0 | 20 | Heal self 20, channel |
| 6 | devastating_blow | 35 | 0 | Physical ×2, channel |
| 7 | life_drain | 0 | 35 | Magic ×1, leech 25% |
| 8 | venomous_strike | 25 | 10 | Physical ×0.9, poison |
| 9 | regeneration | 0 | 30 | Regeneration for four ticks |
| 10 | fortify | 15 | 10 | Add 30 physical defence for three rounds |
| 11 | piercing_shot | 35 | 0 | Physical ×1.8 with 50% defence reduction |
| 12 | missing | 0 | 0 | Missing definition |
| 13 | use_hp_potion | 5 | 0 | Empty inventory |
| 14 | use_stamina_potion | 5 | 0 | Empty inventory |

After round one, regenerate ten stamina and five mana at each round start, capped at 100. Resolve both actions against that state. Take effective defences before either executes. Charge each actor immediately before their action. **The second actor still pays if the first actor lands a lethal hit.** In that case no second action executes and no periodic effects tick. A second-action knockout also skips ticks. Keep final resources separate from the last log snapshot.

## Attacks

Counter blocks physical and Ward blocks magic before any attack draw. Otherwise consume a d20 by floor(draw × 20) + 1. One always misses and twenty always hits, neither consumes a hit draw. Other dice use one draw strictly below 0.5. On a hit consume an inclusive damage draw then a critical draw strictly below 0.05. For every listed calculation preserve binary64 operation order.

Scale raw damage by the action multiplier, then by 1.5 if the target channels, and floor. Select physical or magic defence, flooring half of the physical value for Piercing Shot. Use the [checked strike rule](../damage/CONTRACT.md) with the scaled singleton range, recorded critical roll and zero additional bonuses. Then, only for defend, floor damage times (1 − 0.35) with minimum one. Life Drain heals the attacker by floor(final damage / 4) up to the cap. Record full damage even on overkill. Every hit by A, including poison ticks, contributes to its melee scaling bucket because the base style is physical and no per-action scaling object is supplied. Resource attribution buckets remain zero.

## Active effects and ending

An applied effect starts on its execution turn. Fortify influences attacks only after a new snapshot. Poison captures 5 + floor(final damage / 5) on a successful Venomous Strike and lasts three ticks. Each tick uses the target's magic defence, with no stance reduction. Regeneration heals up to eight per tick. Same-name effects refresh the value and duration **in place**, so preserve the first insertion order until expiry. At most these three effects per target can be present. Process ticks in insertion order, including on the turn applied. If poison has just reduced HP below zero, apply any later healing to that signed value before deciding death. Decide simultaneous tick deaths as a draw. If both survive, decrement timers and expire at zero.

After 100 completed rounds with both alive the outcome is a draw. Compare terminal outcome, draw count and A's damage total. For every round compare chosen actions, which sides executed, damage dealt including ticks, actual healing including leech, HP, stamina and mana. Test initiative ties, roll consumption, opposite actor orders, simultaneous ticks, refreshed effects, dead-actor costs, fallback and long draws. The selected action set, fixed hit inputs and absence of inventory are explicit bounds. The original game and its live storage are unchanged.
