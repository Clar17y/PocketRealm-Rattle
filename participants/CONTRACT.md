# Assigning actions to an ordered party, v1

The [combat helpers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/combatHelpers.ts) assign an action to each living participant. The [action resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/actionResolver.ts) evaluates a condition, checks for pins and affordability and sometimes exposes a second action. Use the [earlier numerical rules](../actions/CONTRACT.md), including the stamina-potion exception and the named debuff test. Prove the complete ordered update, including actors whose old fields are left untouched.

## Inputs

The two equally long slices have 0–32 entries. The input for each position is the one-based template round through 4,294,967,295, current and maximum HP, stamina and mana in that order, a template of 1–64 slots in array order and a list of encoded effects. Each current value and cap is independent in 0–1,000,000. Each effect uses the [earlier mask](../actions/CONTRACT.md#conditions-on-a-supplied-list-of-effects) relative to this participant and the requested name. The caller maps a boss effect to this actor (bit one set), maps its duration and periodic damage, and resolves name equality. A pin needs positive rounds. Other conditions use the earlier rule irrespective of remaining duration.

A slot has eleven unsigned values. They are condition code 0–8, selected resource 0 HP, 1 stamina or 2 mana, integer percentage threshold 0–100, base ID, definition kind, stamina cost, mana cost, then ID, definition kind, stamina cost and mana cost. Kind 0 is an invalid lookup, 1 ordinary and 2 a stamina potion. Costs range from 0 through 1,000,000. Action IDs are interned handles. Zero is absent and one denotes the shared fallback. Caller definitions use IDs from two upwards, with a one-to-one mapping between valid IDs and definition objects. A base ID is nonzero. A zero then ID makes that branch absent. Missing definitions keep their requested nonzero IDs. String decoding, interning, definition-table construction and raw object identity are checked separately by observation.

## The seven state fields

The mutable output contains the previous actual ID, exhaustion flag, actual definition handle, intended ID, intended definition handle, reason and alternate definition handle. Old values are arbitrary unsigned 32-bit words, allowing stale entries to be detected. The game skips a dead participant entirely. Every one of these fields must remain unchanged at that position. For a living participant overwrite all seven fields and keep party order.

* Select slot (round − 1) modulo length in the supplied order. Ignore slot IDs and sort metadata when indexing. Use the chosen resource and its cap, the current actor's effects, and the request threshold. The then branch requires a condition, a true result and a nonzero then ID.
* A pin always selects fallback, without exhaustion or alternate. Otherwise an unaffordable or missing definition selects the same fallback with exhaustion and the exact reason. The intended ID still denotes the requested branch. Its definition is the requested definition if present, or the actual fallback when the lookup failed.
* On success use the selected ID and definition. Only an affordable other branch may be exposed as an alternate, and only if both branches and a condition exist. Encode absent alternates and no exhaustion reason as zero. Use the earlier reason codes 1 stamina, 2 mana, 3 both, 4 invalid. The helper does not store a separate pin reason.
* The numerical model leaves an invalid-length template or zero round unchanged as a total extension. These cases are outside the game compatibility domain. They must not be silently accepted in the wire replay.

## Fallback object

The fallback refers to the shared base definition, even if the caller supplies other definitions. Its ID and action type are `defend`, its name is `Defend`, category `defensive`, scaling stat `weapon`, and its description is “Brace for impact. Reduces incoming damage. Free fallback when out of resources.” Preserve all six strings as exact ASCII bytes, both costs zero and the binary64 reduction 0.35. The formal result must cover the numerical values and every returned byte. Reference tests also check the original singleton by identity.

The separate replay runs the actual participant helper on decoded objects with both slot shapes, ordinary and missing definitions and previously populated participant states. It checks which fields the helper writes and that other state fields and input objects stay unchanged. Later phase costs, inventory and storage are outside this rule.
