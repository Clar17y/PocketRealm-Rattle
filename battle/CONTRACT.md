# A bounded template battle from the first draw to the last round, v1

Prove the complete numerical trace of [the earlier open-world duel](../duel/CONTRACT.md), including how its steps connect. Preserve that study’s inputs, action table, binary64 arithmetic, tie rules, resource accounting, effect order, and every observed output field. Its log projection and [the game](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateCombatEngine.ts) are independent replay references. The theorem concerns the [numerical model](specs/Lib.antt).

## Request and result

Each of A and B supplies ten unsigned fields in order. HP is 1–100. Stamina and mana are 0–100. Speed is 0–30. Defence and magic defence are 0–100. Damage satisfies 1 ≤ low ≤ high ≤ 60. First and second slot are base action codes 0–14 from the earlier table. The slots are unconditional, inventory is empty, base attacks are physical, extra critical bonuses are zero and both hit chances are 0.5. The caller supplies 802 draws encoded as integers 0–999, in order. Each draw represents that number divided by 1,000 with binary64 rounding.

Allocate 100 output records with arbitrary old contents. Return the outcome (1 victory for A, 2 defeat, 3 draw), number of completed rounds including the terminal round, total number of draws consumed including initiative, and all damage credited to A. Store each active record with fourteen fields in this order, A then B for each pair.

| Pair | Contents |
|---|---|
| 1 | The resolved codes, including both decisions on a first-action knockout |
| 2 | Execution flags, one only when the actor got to act |
| 3 | Damage credited to the actor, including critical, overkill and periodic damage |
| 4 | Healing received, including actual leech and regeneration |
| 5 | HP after both actions and applicable effects, clamped at zero |
| 6 | Closing stamina, including the cost of a skipped second action |
| 7 | Closing mana with the same rule |

Keep the suffix after the last record unchanged. The four scalars followed by the active rows reconstruct the [original projection](../duel/game.mjs). Use wide enough totals that adding a tick to direct damage or adding 100 rounds cannot wrap. No sentinel outcome or partial prefix is a valid answer for an accepted battle.

## Round order

1. Consume two initiative draws once, A then B. A acts first on a tie. Keep that order throughout the battle. Regenerate stamina by ten and mana by five up to 100 at round start, skipping the first round. Both participants select from the odd or even slot before either acts. The earlier fallback rules map unaffordable, missing or unavailable actions to defend. Snapshot both fortify timers at this point.
2. Charge each actor immediately before its turn, even if the first attack already reduced the second actor to zero. A dead participant cannot execute, roll, apply an effect or heal. Keep A and B in their original output positions whichever side acted first.
3. Use the [duel steps](../duel/specs/Lib.antt) with the [interaction](../actions/specs/Lib.antt) and [damage](../damage/specs/Lib.antt) rules. Counter and Ward can suppress all attack draws. Otherwise take one die, a hit draw except on a forced 1 or 20, and damage then critical draws only on a hit. All rolls share one advancing position. Use the defence snapshot and the earlier binary64 sequence through scaling, mitigation, stance reduction and leech. Poison stores the potency of the hit that applied or refreshed it.
4. An immediate knockout skips periodic effects. Otherwise tick both sides before deciding death. Preserve each effect’s original place through a refresh, distinguish a new application after expiry and order the two actions within a round. Regeneration can follow poison even if HP temporarily fell below zero. A simultaneous death is a draw. Decrement surviving timers for the next round. At round 100 decide deaths before the timeout draw.
5. Stop on the first terminal result. Check the result, the complete mutable buffer, termination, the tape bound of two plus eight per round and the 100-record bound. No retrieval beyond the supplied tape may influence the answer.

Test coupled transitions including both initiative directions, blocked and forced attacks, lethal costs, empty inventory, effects refreshed and expired, lethal ticks, finite tapes, timeouts, and dirty output reused after a longer battle. Compare every byte against both original grids. Probe full-game behavior at the boundaries separately. The caller still owns decoding, checking the input domain, building game objects and rendering messages. Longer templates, other hit chances, general item use, database state and live services are excluded.
