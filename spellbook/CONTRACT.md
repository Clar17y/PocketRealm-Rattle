# Complete monster prefix and spell ordering, v1

The [game](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/mobPrefixes.ts#L79-L124) applies a stat change and constructs an ordered spell list. Even a recognized prefix with no generated spells filters, sorts and deduplicates the base list. Keep that path separate from the unprefixed case. Use the [checked multiplier table and formulas](../prefixes/CONTRACT.md) and preserve the first original source position when two base spells share a round.

## Inputs and outputs

The caller maps a known key to 1–10 and any missing or unknown key to 0 using the earlier table. Supply HP, accuracy, defence, magic defence, evasion, low and high damage, XP reward, magic damage type flag and level in that order. All numeric inputs are unsigned integers up to 1,000,000 except the type flag, which is zero or one. Return all ten fields after applying the earlier rule, including the unchanged level. Also return the drop multiplier as binary64.

A base spell is an integral round and a damage amount. Its original one-based index identifies the entire unmodified spell object, including its name, healing and effects. Normalize nonpositive and nonfinite rounds to zero. Positive rounds range through 1,000,000, including rounds beyond the generated schedule. Damage ranges from zero through 1,000,000. The caller encodes a missing amount as zero and retains the original source for decoding. Accept 0–128 base spells. Supply capacity for the base count plus 50 entries, the largest generated schedule.

Return the number of spells, a completion flag and the complete mutable output buffer. Each row is (round, source, damage). Source zero denotes a generated action with its name resolved by the prefix. A positive source identifies an original spell. A row with source zero and round zero is never a valid output entry. Preserve the old values of all positions after the logical end.

## Ordered merge

- With no prefix, copy every base entry in original order, including duplicates and zero placeholders. No generated entries, filtering or normalization of damage bounds occur on this path.
- For an active prefix use its scaled damage interval with the earlier mean or maximum formula. Round the product of the base and factor to binary64, floor it and apply a minimum of one. Shaman emits every third round from 3. Venomous emits every fourth round from 2. Spectral emits every second round from 2. None issues a generated spell after round 100.
- Emit each positive occupied round in increasing order. At a tie a generated spell wins, otherwise keep the first base entry in input order. Other spells at that round disappear. The [formal model](specs/Lib.antt) looks for the next occupied round after the previous one. This must handle large gaps without traversing the intervening empty rounds.
- The completion flag is one when no eligible entry remains. Require a complete result for every replay. The output capacity suffices because each original can appear at most once and the three generated counts are 33, 25 and 50. The formal rule describes the residual case explicitly.

Verify the entire numerical output and termination. Check the generated list against the pinned original helper on all prefixes, optional unknown keys, empty and maximal lists, equal rounds, late entries, large gaps, signed invalid rounds and input reversals. Probe the downstream [template converter](../templates/README.md) for changes in behavior after duplicate removal or sorting. String formatting, action name interning, original object identity, invalid-round normalization and the downstream combat outcome are outside this numerical proof.
