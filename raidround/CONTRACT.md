# A whole expedition round with two ordered groups, v1

Prove a complete numerical transition for a party against multiple enemies in the [pinned resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts). This adds group targeting, ordered healing, taunts, defensive actions, forced skips and a shared draw position to the [earlier one-on-one study](../raid/CONTRACT.md). Keep that study and its inputs intact. The [formal model](specs/Lib.antt) describes this new comparison.

## Input

Use one through eight participants in threat-table order and one through eight ordinary enemies. Use unique nonempty IDs and one-based positions. Zero means absent and one beyond the respective list means unknown. All participants and enemies have maximum HP 1,000. Use expedition mode, hit score 3 against zero avoidance, physical attacks for players, zero extra critical bonuses, zero magic defence and no extra equipment. The original chance is 0.5. Turn is 1–65,535 for the room and every player. Each combatant has a single unconditional slot.

Each player supplies eleven numbers in order. They are current HP 0–1,000, stamina and mana 0–100 each, action code, physical defence 0–1,024, preferred enemy position, manual heal position, initial threat in half units 0–1,000,000,000, taunt timer 0–3, rooted flag and one-round magic burn 0–1,024. Root and burn effects, if present, expire this round. Use the following codes from the [boss table](../boss/CONTRACT.md).

| Code | Choice | Cost |
|---:|---|---|
| 0 | Defend | Free |
| 1 | Normal attack | 20 stamina |
| 4 | Counter | 35 stamina |
| 5 | Ward | 30 mana |
| 6 | Heal Ally | 35 mana |
| 7 | Minor Heal | 20 mana |
| 8 | Taunt | 20 stamina |
| 11 | Missing definition | Falls back to defend |

Each enemy supplies HP 0–1,000, physical defence 0–1,024, magic attack bit, pinned bit and one-round magic burn 0–1,024. Every unpinned enemy has one single-target boss physical or magic attack with multiplier one. No summoned IDs.

Provide one roll triple per player plus one per enemy on one shared tape. Each has a hit code 0–999 representing the binary64 quotient by 1,000, raw damage 1–1,024 and a critical bit. Index by calls to the hit callback across both groups. On a hit take the corresponding raw value and, for players only, the corresponding critical flag. Do not advance again until the next hit check. A miss uses only the hit callback. Blocking, pinning and absent targets consume no roll.

## Transition

1. A dead player records defend without exhaustion. A living participant with insufficient resources or an unknown action falls back to exhausted defend. A current root forces free defend and clears exhaustion. Apply Taunt to the resolved users, adding 1,000 half units and setting their timer to two.
2. Resolve [player attacks](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidPlayerPhase.ts) in order. Use the current live preferred enemy or the first living minimum by HP. If none remains, retain the chosen action with no target or roll. Otherwise record the target even on a miss. Hit below 500. Preserve the [checked critical and armour formula](../raid/specs/Lib.antt). Subtract with saturation. Credit full damage and twice that much half-unit threat, including overkill.
3. Heal in party order using the [checked healing rule](../healing/CONTRACT.md). Heal Ally restores up to 300 to a live explicit target including self, otherwise the current lowest live other, otherwise self. Minor Heal restores up to 200 to self. Use the actual capped gain for healing and half-unit threat. Record the selected healing target only for a positive log entry. Both heals channel even when the gain is zero.
4. Process [enemies](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidMobPhase.ts) in order. A dead enemy has no action. A living pinned enemy skips. Before every remaining attack, select again from the players still alive. Prefer positive taunt timers, then higher updated threat, then earlier position. If all players have fallen, record no target. Counter blocks physical and Ward blocks magic. Otherwise take one hit check. On a hit apply armour to the raw value without a critical, using zero defence for magic. When channeling take floor of 1.5 times the mitigated amount. Defend takes at least one and floors 65% of the mitigated amount. With this raw range the earlier exhaustive stance check applies. Retain full damage taken and clamp HP to zero. The next enemy can select a different target.
5. Charge resolved costs even when attacks found no enemy or a player died. Regenerate ten stamina and five mana up to 100 each and increment every player’s template turn, including dead players. For each side still alive after direct damage apply that combatant’s burn in full, including overkill. Record player burns in damage taken. Award no threat for burns. Tick every taunt and remove 1,000 half units with saturation if it was expiring. A room clear and a wipe may coincide.

## Projection

Return one header with player count, enemy count, players alive, enemies alive, enemies killed this round, clear, wipe, hit callbacks, raw damage callbacks and critical callbacks, in order. Count only initially living enemies as possible kills. Record every original player and enemy at its own position. Arbitrary initial output contents must have no influence.

| Record | Ordered fields |
|---|---|
| Player, first group | Resolved code, exhausted, target enemy, hit, critical, damage dealt, healing done, logged heal target |
| Player, second group | Damage taken including burn, burn taken, ending HP, stamina, mana, next template turn, dead, final half-unit threat, remaining timer |
| Enemy | Response code, target player, damage dealt, burn taken, ending HP |
| Response code | 0 dead before action, 1 pinned, 2 no target, 3 blocked, 4 missed, 5 hit |

Prove the complete numerical result, termination, one row per position and sufficient tape capacity. Exercise reverse orders, full parties, ties, manual targets that die, blocked and unavailable attacks, healing, cumulative damage, unchanged inactive inputs, simultaneous terminal outcomes and repeated calls with reused buffers. Verify the original game’s callback order separately. The caller owns object decoding, one-slot definitions, text and mapping IDs. Other action types, area attacks, splash cascades, phase changes, summons, potions, multi-round effects, environmental damage, storage and services are excluded.
