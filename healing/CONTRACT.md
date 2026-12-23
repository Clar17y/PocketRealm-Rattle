# A complete supportive phase, v1

The pinned [helper](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/combatHelpers.ts#L127-L182) changes participant HP, healing credit, the last ally target and [heal threat](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/threatSystem.ts). This study extends the [previous per-caster rules](../support/CONTRACT.md) to the entire ordered update. The full final HP list and the credit for every caster have to match the [formal result](specs/Lib.antt), independent of prior output buffer contents.

## Inputs and identifiers

Use zero through 4,096 participants with matching input and state order, unique nonempty player IDs and at most one threat entry per player. Resolve identities to one-based positions. Zero is absent and one beyond the party is an unknown request. The caller supplies twelve fields per position.

| Fields in order | Range and meaning |
|---|---|
| Entry HP and cap | HP 0–1,000,000, cap 1–1,000,000. Zero HP means dead. Over-cap HP is allowed. |
| Supportive and kind | A zero or one category flag, then 0 missing, 1 self, 2 ally, 3 other action. |
| Manual request | Zero through party size plus one. |
| Flat and fraction | Integer 0–1,000,000 and finite binary64 in [0, 10]. Absent amounts map to zero. |
| Threat entry and prior | Zero or one for presence and 0–1,000,000,000 half points. When absent preserve the supplied placeholder. |
| Old recorded target and healing | A prior target handle and the positive and negative parts of the prior healing amount. All three fit unsigned 32 bits. At most one part is positive. |

## Processing order

1. Initialize the entire HP list from the supplied entry values. Process each participant exactly once in input order. A dead caster, a non-supportive category or an action other than self or ally heal leaves the current HP list and all the caster's old fields in place.
2. A self-heal selects its caster and **preserves any previous ally target**. An ally heal first consults the manual request against the **entry** HP list. A valid live request wins, including self or a full player. Otherwise scan the **current** HP list after earlier casts, ignoring dead participants and the caster. Pick the first lowest absolute HP or the caster when nobody qualifies. An ally heal stores that choice even if it changes no HP.
3. Use the caster's cap for the requested amount. Add the flat amount to the floor of the binary64 product of fraction and caster cap. Clamp the new HP at the recipient's cap. Only that position changes. An over-cap recipient can lose HP. Healing done replaces the caster's previous amount with the signed change, including zero. A matching threat row receives half that change in points. Timers are unchanged.
4. Return the final HP list and, in caster order, the recorded target, gain, debit, nonnegative threat in half points and magnitude below zero in half points. Gain and debit are the positive and negative parts of healing done. An earlier participant can receive more healing after its own turn. Do not emit an intermediate HP snapshot as its final HP.

## Evidence required

Prove initialization, ordered traversal, exact final slices and termination. Reuse the checked single-step arithmetic and lowest-HP scan. Compare both a new and the earlier implementation on the original 30,000 parties. Add checks for prior state, earlier and later recipients, a newly formed tie, invalid and self requests, overhealing, negative threat, missing entries, zero amounts, empty and maximal parties and multiple calls. Compare an equivalent implementation under the same specification and challenge wrong updates, including incorrect preservation of old fields.

Action selection, player-ID interning, constructing a threat lookup, resource charging, potion substitution, orchestration of later phases and persistence remain caller responsibilities. The [earlier raid probe](../support/results/REPORT.md) observes a separate fallback after this helper. Preserve it without changing the game's rules.
