# Expedition generation and phase transitions, v1

Preserve the [room generator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/expedition/roomGenerator.ts), [compositions and themes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/expeditionDefinitions.ts) and [boss phase check](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidPlayerPhase.ts). The public game tier starts at one and the generator’s composition index starts at zero. Treat a direct generator call separately from a valid service launch.

## Order and random draws

Use the four pinned themes. Each contains two trash entries, two elites, a mini boss, one ordinary add, one caster add and one final boss. Check all three compositions with each roster. Supply binary64 draws in [0,1). Missing keys in the caller’s template-ID map become empty strings. Each instance has its own room and mob index, HP from its roster entry, null prefix and empty active effects.

| Index | Starting sequence excluding final boss | Shuffle draws | Mob draws | Total mobs |
|---:|---|---:|---:|---:|
| 0 | trash, trash, trash, elite | 3 | 15 | 16 |
| 1 | trash, trash, trash, elite, mini | 4 | 22 | 24 |
| 2 | trash, trash, trash, elite, elite, mini, event | 6 | 30 | 32 |

Keep the final boss last. For the remaining rooms run descending Fisher–Yates. At position i swap with floor of the binary64 product of the next draw and i+1. Check the source index of **each destination** by following the swaps in reverse. The caller names the draw used at step i as dᵢ independent of its time on the tape. The formal model clamps an index to i for totality outside the draw domain. Compare the result with the actual shuffle, including every possible sequence of swap indices, equality boundaries and near-one draws.

Use room codes 0 trash, 1 elite, 2 mini, 3 event, 4 final boss. The event has 0.03 environmental damage. Tier interpolation uses the lower count on index zero and the upper count on indices one and two, since the midpoint rounds up. Trash has four or five draws, elite and event have three or four, mini has two or three adds after the fixed first mob, and the final boss is fixed. A fixed slot takes no draw. For each random slot choose the first or second item by floor(draw × 2). Roster codes are 0–1 trash, 2–3 elite, 4 mini, 5 ordinary add, 6 caster add, 7 final. Event uses the trash roster. Compare all room and mob positions, the event flag, total RNG use, initial boss actions and thresholds, including retry generation on the same theme with a new tape. A bad composition index must fail before drawing. Template lookups, strings, object copies and service state are tested outside the numerical proof.

## Phase identity

The final boss starts with phase one. The two conditional entries are phase three at HP ≤ 25% of maximum and phase two at HP ≤ 50%, in that order. Consider live bosses with HP and positive maximum each through 1,000,000. Tests can put HP above maximum. Current phase is 1–3. A flag indicates whether the current array is the same object as that phase’s entry. An eligible entry is skipped when its template is already the current object. Select the first remaining match or keep the current phase. Preserve this rule even if it changes phases without damage. Compare an in-memory handoff to a JSON round trip. Identify which kind of handoff is visible in the pinned service without changing the deployed game.

Verify the numerical positions, counts, individual roster choice and phase transition against the [formal rules](specs/Lib.antt). Test the linked tape, objects and successive raid rounds separately. No proof is claimed for randomness quality, the full raid, databases or actual launch eligibility.
