# World boss resolution across a whole party, v1

Prove the numerical output of one [world boss round](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/bossRoundResolver.ts) for the entire party. Adopt the input domain, action codes and corrected health potion rule of the [previous round study](../boss/CONTRACT.md) unchanged. Its per-action proofs and complete numerical replays are available. The new obligation is the exact composition of all phases, including order, selection, callback counts and every final row. Use the [formal model](specs/Lib.antt) as the comparison target.

## Request

The caller supplies one through eight participants in threat-table order with matching unique IDs, current template round 1–1,000,000, boss HP 1–10,000, reply code 0–8 and raw reply damage 1–100. Use the previous fixed stats, one unconditional slot per participant and the 0.5 hit point of the boss curve.

Each input row contains a player record and a separate roll record. The player supplies current HP 0–1,000, stamina and mana 0–100, desired action 0–13, physical and magic defence 0–200, magic style bit, one-based manual heal request, half-unit threat 0–1,000,000,000 and taunt timer 0–3. Zero means no manual request. One past the last player means unknown. The roll record contains a d20 in 1–20, a binary64 hit draw in [0, 1), raw damage in 1–1,000 and a critical bit.

**Roll records belong to attacking positions in the sequence.** If the first player defends and the second attacks, that attack uses the first roll record. Each attack advances this index once even when the die forces a miss. A natural one or twenty uses no hit draw. Other dice consume a hit draw even on a miss. Only a hit consumes damage and critical callbacks. All unblocked boss hits share the supplied reply value and each costs one damage callback.

## Required transition

1. Decide affordability from the initial resources. A dead player records defend without exhaustion. A live missing or unaffordable action becomes exhausted defend. Health potions require five stamina. Count active Rallies. Apply taunts and process all offensives, including those after a lethal hit. Use [boss scaling](../boss/specs/Lib.antt) and the [exact critical and armour operations](../damage/specs/Lib.antt). The actor takes full damage credit and threat even on overkill. Boss HP saturates at zero.
2. Apply healing in input order. The current lowest live other participant can change after each heal. A living explicit request wins, with self permitted. If no other player qualifies use self. Personal healing uses 20% of 1,000 and ally healing 30%, capped by missing HP. Credit the actual gain. Apply Fortify and Rally to living players. Retain this work after a boss defeat.
3. Resolve threat in half units. Before expiry, a taunter outranks all other live participants and the earliest participant wins a threat tie. Taunt adds 1,000 half units and resets duration to two. Damage earns two half units per point and healing one. Subtract 1,000 on expiry with saturation at zero. Apply the [original priority rule](../threat/specs/Lib.antt) to the live table before the boss reply.
4. If the boss lives, apply the selected reply to the holder or the entire live party according to the earlier table. Count targets before Counter and Ward. Both zero-power debuffs can still deal one. Use the current physical bonus, defence, magic defence and stance in the original order. Attribute absorption only to the holder. Respect the boss healing cap and never revive a defeated boss. Charge the executed player costs, regenerate and advance every slot, including dead ones. Round effects on players are recorded numerically but do not enter the next input automatically.

## Result

Return ten header fields in order. They are party size, closing boss HP, defeat flag, all-dead flag, target count, die calls, hit calls, outgoing damage calls, critical calls and reply damage calls. Record each player at the original position with eighteen fields, grouped here for readability.

| Positions | Fields |
|---|---|
| 1–6 | Resolved action, exhausted, hit, critical, damage dealt, actual healing done |
| 7–12 | Damage taken, damage absorbed, closing HP, stamina, mana, next template round |
| 13–18 | Dead, half-unit threat after expiry, remaining timer, targeted, added effect count, added defence |

Supply exactly one result position per input. Initial result and scratch contents must have no effect on the projected answer. Prove termination and the complete ordered mapping. Test mixed and full parties, unknown or dead targets, duplicate priorities, expired taunts, ordered healing, dead-player regeneration, exact costs, blocked and absent replies, area buffs, attack ordinal, overkill and continued transitions. Compare every byte to all three previous grids. The theorem covers one bounded numerical transition. String and object decoding, other actions, arbitrary initial effects, arbitrary hit scores, logs, service transactions and cross-request ordering remain external.
