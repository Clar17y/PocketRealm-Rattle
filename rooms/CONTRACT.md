# One complete expedition from a sequential tape, v1

The pinned [room generator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/expedition/roomGenerator.ts) shuffles rooms before assigning mobs. Extend the [previous numerical rules](../expedition/CONTRACT.md) from individual queries to the entire ordered result and the final draw cursor. The [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionService.ts#L139) calls the generator with the displayed tier minus one.

## Record layout

Use the three zero-based composition indices 0–2. A tape holds nonnegative binary64 draws below one, with either sign allowed on zero. The caller resolves an ordered roster of eight pairs in the earlier code order. Each pair contains HP and an interned template identifier, both unsigned 32-bit values. Identifier zero represents the empty string when no mapping exists. The four pinned themes have different rows. The caller is responsible for theme eligibility, key and string decoding, and consistency of the other fields associated with each code.

Supply an output slice of eight room records. A room contains kind, number of mobs, event flag and five fixed-width member records. Each member contains its roster code, initial HP and resolved template identifier. Position encodes the zero-based room and mob indices. Roster code 8 with zero HP and zero identifier is padding within a used room. Preserve all prior contents of unused rooms. The event flag denotes the pinned environmental damage fraction 0.03. Code 7 denotes the final boss, including the initial phase-one action table and the phase-three and phase-two thresholds in the earlier contract.

## Consumption

| Generator index | Rooms | Shuffle draws | Member draws | Required prefix |
|---:|---:|---:|---:|---:|
| 0 | 5 | 3 | 15 | 18 |
| 1 | 6 | 4 | 22 | 26 |
| 2 | 8 | 6 | 30 | 36 |

For an unknown unsigned index or a tape shorter than the required prefix, return zero rooms, zero consumption and the unchanged buffer. This is the offline interface's explicit failure result. The game throws for an unknown index and asks its callback for draws as needed. No compatibility claim covers an exhausted random source.

Read the shuffle choices in descending order from the beginning of the tape. Follow the original index at each destination using the earlier inverse permutation. Generate members in that **shuffled** order. A mini-boss at slot zero and the final boss are fixed and consume no roll. Each other member advances the cursor once. Fill in the exact code, HP and template mapping. Return the active room count and the final cursor. Extra draws must have no effect. The formal total read returns zero beyond the tape. Check separately that none of the actual shuffle paths requires any missing draw. No slot may rely on a padding value.

Prove the complete output relative to the [ordered model](specs/Lib.antt), including invalid requests, old suffixes, roster lookups and termination. Check the finite set of all legal shuffle indices independently for required prefix sizes. Retain the original reference grid and also compare different room permutations on the same member stream, optional mappings, full and empty tapes, exact capacity and extra values. Benchmark compatible projections with the earlier worker. Numerical roster selection and placement are the theorem's scope. Object construction, HP and action content of the original definitions, service eligibility, active effects, raid transitions and persistence are observed separately or outside scope.
