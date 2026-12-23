# Character attributes in the native game

Maintain the [original attribute rules](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/attributesService.ts) and [combat calculation](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts). Continue the current local adventurer. The starting five points are already allocated to vitality for this profile. The existing saved attribute balance records unspent points earned through character levels. Opening or upgrading a campaign never adds or removes those points. The ordinary character level cap is 100. A local character with all 99 earned points spent on vitality can reach 104 vitality.

## Allocation

Track vitality, strength, dexterity, intelligence, luck and evasion independently. A positive integer spend on exactly one attribute subtracts that amount from the unspent balance. Refuse stale, repeated, unknown, unaffordable or malformed requests without side effects. Never conflate individual skill XP, character XP, unspent attributes, talent points or temporary equipment bonuses. Retain old action and campaign histories across changes. New characters in the pinned online game may choose their starting allocation. Preserve the five-vitality local profile for continuity in this step.

## Effects

HP maximum is 100 plus five per vitality point plus health from working gear. Use the original floating-point regeneration and rest formulas, including whole-second sampling and effective maximum, and preserve the original persisted clocks across an allocation. Spending points is not a resource write. Recovery costs the amount stored at knockout. Apply new maxima and rates on reads, potions, healing, recovery and subsequent combat. Never clamp vitality to 100 to reuse an earlier proof.

Default Light Attack uses Melee level, strength and active weapon bonuses. Strength contributes to damage and accuracy. Evasion is a separate attribute from the skill and affects avoidance, initiative and fleeing as in the pinned battle paths. Include luck at its actual cache, resource and other read sites. Dexterity and intelligence affect their respective styles when present. Do not invent a bonus for a stat the current action does not use.

## Evidence

Exercise allocation before and after a level, at zero, at the final point, within recovery, across two submissions and across a restart. Compare the original read, allocation, combat, resource and discovery rules at fixed inputs, including vitality 99, 100, 101 and 104. Check historical fights after later stat changes and new fights immediately before and after a threshold. Keep all earlier proofs, negative controls, saved campaigns and comparisons intact. Pinned services and online data remain untouched.
