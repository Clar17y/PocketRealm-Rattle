# One recorded raid round, v1

This experiment covers a synthetic one-on-one case of [PocketRealm's raid resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts). The domain and [predicates](specs/Lib.antt) are fixed before writing the implementation. The input generator and expected answers are separate from the Rattle author.

## Domain

Both combatants start alive. All inputs are unsigned integers. The sole player requests `normal_attack` and the sole ordinary enemy uses `boss_physical_attack` in expedition mode. Each template has one slot. Both have accuracy 3, dodge and evasion 0. With bias 3 the hit curve gives exactly 1/2. There are no stat bonuses, pins, summons, target choices, potions, buffs, phase changes or environmental damage.

| Input in wire order | Inclusive bounds | Meaning |
|---|---|---|
| hp, mob_hp | 1–4,096 each | Current HP, maximum 4,096 |
| stamina, mana | 0–100, 0–50 | Current resources with these maxima |
| defence, mob_defence | 0–1,024 each | Physical defence. Magic defence is zero. |
| threat, taunt | 0–1,000,000, 0–3 | Player threat and remaining taunt rounds |
| turn | 1–65,535 | Template and encounter round |
| player_dot, mob_dot | 0–1,024 each | Zero or a single magic damage effect expiring this round |
| player_roll, raw, critical, mob_roll, reply | 0–999, 1–1,024, 0–1, 0–999, 1–1,024 | Recorded hit draws in thousandths, damage draws and the critical callback answer |

The last five fields are addressed by role. The RNG callbacks must consume only the applicable entries, in order. Never reroll. A draw of 499 hits and a draw of 500 misses.

## Required transition

1. At stamina below 20, defend without spending or drawing for the player. Otherwise spend 20 even on a miss or knockout. The attack first draws hit, then damage and critical only on a hit. A critical multiplies raw damage by 1.5 and floors before armour. The amount credited as damage and added to threat includes overkill.
2. Armour uses exactly the binary64 evaluation of `max(1, floor(scaled * (1 - defence / (defence + 100))))`. Round each operation separately. The formal definition uses the unsigned 16-bit truncation of the nonnegative product and a minimum of one. The largest possible scaled input is 1,536. Exhaustively compare all 1,024 × 1,025 × 2 raw, defence and critical combinations with the pinned TypeScript function. Treat replacing the expression by an exact rational division as a separate experimental control.
3. A mob killed by the attack cannot retaliate or consume a roll. Otherwise it draws hit, then damage only on a hit. It never draws a critical. A defending player takes the greater of one and floor(65 × mitigated damage / 100) on a hit. Check this rule against the actual floating-point stance for every possible mitigated mob damage from 1 through 1,024.
4. Deduct the action cost once, add 10 stamina and 5 mana, clamp to 100 and 50 respectively and advance the template round by one, even if the player died. For each target that survived direct damage, apply its one-round magic tick, including overkill. These ticks add no threat. Damage taken includes the player's tick. Direct and tick damage saturate each HP at zero. Simultaneous player death and room clearance are both possible.
5. After adding player attack damage, decrement the taunt timer to a minimum of zero. If the incoming timer was one, remove 500 threat, also saturating at zero.

## Proof and observations

The two public entry points must be total. The armour function must return exactly `specs.damage` for all raw, defence and critical inputs in the domain. The round function's return clauses must cover every named output below with the corresponding functions in the fixed predicates. No assumptions about an expected event, branch, surviving HP or particular RNG outcome are permitted.

The TSV lines use one-based row ID first and LF endings. Outputs after the ID, in order, are `action, response, trace, dealt, counter, player_tick, mob_tick, taken, hp_after, mob_after, stamina_after, mana_after, threat_after, taunt_after, turn_after`. Action codes are exhausted defend 0, miss 1, normal hit 2 or critical 3. Response codes are skipped 0, miss 1 or hit 2. The trace is the decimal concatenation of consumed draw tags 1 through 5 in the role order above. Thus 145 means a player miss followed by a successful counter. Zero would mean no draw.

Compare this output to the actual resolver, checking its action flags, draw order, resource and threat changes, surviving mob list, damage, tick records, knockout, room-clear, wipe and kill counts. A series of rounds may feed surviving state into the next call. The proof covers this one transition, not the TypeScript, the harness, stochastic distribution of draws, arbitrary raid configurations, database writes or the rest of the game.
