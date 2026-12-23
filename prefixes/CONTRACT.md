# Monster prefixes, spells and encounter stats, v1

Compare the pinned [prefix helpers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/mobPrefixes.ts), [prefix definitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/mobPrefixes.ts) and [encounter conversion](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/encounterRaidMob.ts). Preserve separately rounded binary64 arithmetic, including the order of all reductions and floors.

## Selection and scaling

The pinned table totals 156. Take exactly one uniform draw in [0,1), multiply it by 156 and subtract the weights below in order. Select the first negative remainder, or the last entry if none. A zero remainder continues to the next entry. Input stats are unsigned integers through 1,000,000. The multiplier columns in this table are tenths.

| Code | Key | Weight | HP | Accuracy | Defence | Magic defence | Evasion | Min | Max | XP | Drop |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | none | 100 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| 1 | weak | 15 | 6 | 8 | 7 | 7 | 10 | 7 | 7 | 6 | 8 |
| 2 | frail | 8 | 8 | 10 | 5 | 5 | 5 | 10 | 10 | 9 | 10 |
| 3 | tough | 8 | 15 | 10 | 13 | 13 | 10 | 11 | 11 | 13 | 12 |
| 4 | gigantic | 4 | 20 | 10 | 12 | 12 | 5 | 13 | 13 | 16 | 13 |
| 5 | swift | 6 | 8 | 10 | 8 | 8 | 20 | 9.5 | 9.5 | 12 | 10 |
| 6 | ferocious | 5 | 12 | 14 | 9 | 9 | 10 | 14 | 14 | 14 | 12 |
| 7 | shaman | 3 | 10 | 8 | 8 | 13 | 10 | 8 | 8 | 15 | 13 |
| 8 | venomous | 4 | 11 | 10 | 10 | 10 | 10 | 10 | 10 | 13 | 12 |
| 9 | ancient | 1 | 15 | 13 | 13 | 13 | 13 | 13 | 13 | 20 | 20 |
| 10 | spectral | 2 | 7 | 10 | 5 | 15 | 30 | 6 | 6 | 17 | 15 |

Use integer hundredths in the [formal rules](specs/Lib.antt) to express all multipliers, including swift's 0.95. For a known prefix, multiply each stat by its binary64 factor, floor, and impose a minimum of one for HP, both damage bounds and XP, zero otherwise. Raise maximum damage to at least the new minimum. Copy level. Use magic for shaman and spectral, otherwise preserve the incoming type. Return the drop multiplier separately. Missing, null or unknown prefix maps to zero, which leaves even zero HP, inverted damage bounds and the original spell list unchanged.

## Spell priority and schedule

For unsigned damage bounds through 3,000,000, the formula selects minimum, maximum or floor of their mean. Multiply by a finite binary64 factor in [0,10], floor and impose a minimum of one. Normalize nonpositive integral starts or intervals to zero. Valid starts and intervals are at most 1,000,000. Generate no spells if either is zero or start exceeds 100. Otherwise emit the start round then add the interval through round 100 inclusive. Check count and the exact round at each zero-based position with zero after the end.

Shaman starts at 3 every 3 rounds with mean times 1.2. Venomous starts at 2 every 4 rounds with maximum times 0.9. Spectral starts at 2 every 2 rounds with mean times 0.8. Use the **scaled** damage range. For any recognized prefix merge generated actions before the original actions, remove invalid or nonpositive rounds, sort by increasing round stably and retain only the first per round. A generated spell wins ties. For integral round queries from 1 through 1,000,000, check generated eligibility and first matching base position on arbitrary ordered slices, with zero denoting absence. Keep invalid base rounds as zero placeholders after decoding. The unprefixed path does no sorting or deduplication.

## Encounter conversion

For supplied stats through 3,000,000, the [raid adapter](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/exploration/encounterRaidMob.ts) initializes both sets of HP and maxima from template HP, maps accuracy to attack and accuracy, preserves defence, magic defence, evasion, damage bounds and type, uses dodge zero and speed ten, and maps optional crit chance and multiplier to crit chance and crit damage. Preserve presence separately from a numeric zero. Supplied optional critical values are finite in [-10,10]. Use positive zero for either input sign.

Check the numerical fields and spell choices. Use the real helpers to compare string keys and display names, round list assembly, static templates, canonical slot IDs, roles, empty effects and action template identity. Compare real event and prefix application in both orders. Decoding, service wiring, persistent state, generation of independent random values and the downstream combat engine remain outside the proof.
