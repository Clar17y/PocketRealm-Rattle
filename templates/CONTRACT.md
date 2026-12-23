# Monster combat rotations and definitions, v1

Use the pinned [monster converter](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/mobTemplateConverter.ts). It builds a list of slots and a dictionary of action definitions. Those lookups have different precedence. Exercise the result in the pinned template combat engine on a recorded tape. Keep the rules of the converter separate from the earlier prefix merger.

## Identifiers and positions

Append any caller-supplied prefix spells to the monster’s existing spell list. Keep the original order. For spell names of 0–256 ASCII bytes, map uppercase letters to lowercase, retain lowercase letters and digits, and replace every other byte independently with an underscore. Prepend `mob_spell_`. Do not collapse repeated separators. The caller compares resulting identifiers exactly and assigns equal positive integer keys to equal normalized spell names. Zero represents a basic attack. Check repeated names, punctuation collisions, and an optional empty prefix list. Non-ASCII names belong to a separate caller check.

Monster spell rounds are integers from -1,000,000 to 1,000,000. Normalize nonpositive rounds to zero before the numerical kernel. If the concatenated list is empty, return one basic attack. Otherwise use the largest normalized round as the rotation length. A nonempty list containing only nonpositive rounds therefore has length zero. For every one-based round through the length, use the **first** matching spell, or a basic attack if no spell matches. Resolve a chosen identifier using the **last** matching definition across the entire concatenated list, including unused rounds and overridden spells. Use one-based source positions, zero for no match. Also test the action actually chosen on later cycles of a nonempty rotation.

## Action fields

The caller projects optional numerical fields, whether an effects array is missing, empty or populated, and the first effect if present. Damage and heal amounts are nonnegative integers through 1,000,000. Missing amounts behave as zero for truth tests. Preserve the difference between an absent heal and a present zero. The modifier is finite binary64 in [-1,000,000,1,000,000] with positive zero for either sign. Duration and encoded stat are unsigned through 1,000,000.

* Nonzero damage produces an offensive damage spell with multiplier **one**, regardless of damage magnitude. Otherwise a nonzero heal gives self-heal. All other cases are buffs. Both latter cases are supportive and have no multiplier.
* The underlying definition keeps the optional flat heal even on an offensive action. It copies the first effect only, including its stat, duration and modifier, and marks a debuff when the modifier is negative. Emit zero fields when absent.
* The channeling flag is set for a nonzero heal, or when an effects array is present and damage is zero. An empty array is present. All generated definitions have magic type and zero stamina and mana costs.

Verify the individual byte mapping, maximum, first and last positions over arbitrary finite slices, cycle index and numeric definition fields against [the rules](specs/Lib.antt). Test string concatenation, interning, object and list assembly, base definitions and the collision behavior using actual engine calls. For the full combatant also compare the [existing mob stats projection](../damage/CONTRACT.md) within that domain, the original monster identity and name, infinite current and maximum stamina and mana, and zero per-round recovery. No proof is claimed for the entire combatant or for a full battle.
