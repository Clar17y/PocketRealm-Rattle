# Equipment bonus selection and accumulation, v1

Use the pinned [stat pools](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L73-L92), [crafting helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/crafting/craftingCrit.ts#L86-L173) and [rarity helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/items/itemRarity.ts#L134-L164). Preserve order and duplicate rolls.

## Input and eligible pool

Item kind is 0 for a non-equipment item, 1 for a weapon and 2 for armor. Rank is 0 common, 1 uncommon, 2 rare, 3 epic or 4 legendary. A flag indicates explicit roll arrays (1) or calls to the generator (0). All eight recorded draws are finite nonnegative binary64 values below one, in stat, amount order for each of four possible picks. A complete tape is provided. Stat codes and base fields are as follows.

| Code | Stat | Code | Stat |
|---:|---|---:|---|
| 1 | attack | 7 | accuracy |
| 2 | magicPower | 8 | luck |
| 3 | rangedPower | 9 | magicDefence |
| 4 | armor | 10 | critChance |
| 5 | health | 11 | critDamage |
| 6 | dodge | 12 | inventorySlots |

The ten ordinary bases are independent integers 0 through 1,000,000 in code order, skipping 10 and 11. Missing and nonpositive ordinary bases have already been normalized to zero. Fixed-range stats ignore their base. The wire representation of a pool packs one four-bit code per stat starting with the first in the least significant position. Zero encodes the empty pool or an unused pick.

For a non-equipment item the pool is empty regardless of slot. Otherwise use the following order, even for an unusual combination of item type and slot. For the offensive subset retain only codes in [1,2,3] with a positive base, or all three if none are positive. The defensive subset does the same with [4,5]. The remaining named pools have no filtering.

| Slot | Name | Ordered codes |
|---:|---|---|
| 0 | missing or unrecognized | weapon offensive subset or armor defensive subset, then 6,7,8 |
| 1 | main_hand | offensive subset, then 10,11,7,8 |
| 2 | off_hand | 4,9,6,5,8 |
| 3 | head | 4,9,5,7,8 |
| 4 | chest | 4,9,5,8 |
| 5 | legs | 4,9,5,6,8 |
| 6 | boots | 6,4,9,8 |
| 7 | gloves | 10,7,11,1,8 |
| 8 | neck | 5,8,7 |
| 9 | belt | 4,9,5,8,12 |
| 10 | ring | 8,7,10,11,6 |
| 11 | charm | 8,7,6,10,11,5 |
| 12 | backpack | 12,8 |

## Picks and totals

* An empty pool or common rank gives no picks and a null result. Otherwise make exactly as many picks as the rank, sampling **with replacement**. Generated rolls consume two draws per pick. Explicit roll arrays consume no generator calls. Clamp each explicit draw to at most 0.999999999. Use generated values unchanged.
* Select the zero-based index by flooring the product of the stat draw and eligible count. For the amount draw interpolate as low plus draw times (high minus low). Round every intermediate to binary64 and preserve the subtraction. Nearest rounding on nonnegative amounts sends half ties up.
* For critChance use low 0.03 and high 0.05. For critDamage use 0.10 and 0.20. Multiply the interpolation by 100, round to nearest integer, then divide by 100. For an ordinary stat interpolate from 0.10 to 0.30, multiply by the base and round to nearest integer, with a minimum of one even at zero base.
* Retain each selected code and exact amount bits, padding unused picks with zeros. Accumulate matching values in pick order for each of the twelve keys, beginning at zero. Never deduplicate or round the final sum to hundredths. Report all twelve totals as exact bits. Zero means the key was absent.

The [formal definitions](specs/Lib.antt) govern the pure pool, count, per-pick and per-key aggregation functions. The adapter can compose those functions for the four positions and twelve keys. Its wiring and mapping of JavaScript objects to numeric codes are tested independently. This excludes malformed or incomplete arrays, arbitrary user-defined pools, normalization of nonfinite or fractional bases, the source of randomness, persistence and the surrounding transaction. Test a linked craft using the earlier [tier and draw model](../rolls/CONTRACT.md) and the observed first bonus that the service discards.
