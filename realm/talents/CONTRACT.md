# Spend a shared talent budget across four trees

Follow the [original skill point service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/skillPointService.ts), [node definitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/talentTreeDefinitions.ts) and [action registry](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/combatActionDefinitions.ts). Give both original and named local characters a persistent choice of talents and show what is available, what it costs and why an option is locked.

## Balance and purchase

Each character earns five points plus the sum of the levels above one in all fifteen skills. Untrained skills count as level one. Neither character XP, equipment, individual skill counters nor the attribute budget supplies any additional points. A level increase contributes immediately, even with points already invested. Do not give old saves a second reward on read.

Use all 68 nodes from Melee, Ranged, Magic and Survival in the original order. Each purchase is a single, permanent allocation of the node's full cost until reset. Deduct no turns. Preserve exact level gates, prerequisite sets including both branches of a join, action IDs and costs. Before purchase show the action's stamina and mana costs, damage multiplier and area of effect where applicable. After ordinary form and revision checks, reject an unknown node before a duplicate, then insufficient points, an unmet prerequisite and finally an unmet skill level. A missing combat skill is level one. Do not require an equipped weapon.

## Reset and continuity

Resetting an empty allocation fails without spending. Otherwise spend 50,000 turns through the existing turn bank at the submission clock, then release all allocations and the resulting action unlocks together. Neither allocation nor reset changes the earned budget, attributes, equipment, skill counters, earlier logs or another character. Preserve the current combat rotation. Check a balance one turn short, an exact spend, a regenerating balance and the stored initial grant above the free cap. Test repeated, simultaneous and lost responses. Invalid requests, bad saves and unsuccessful commits leave the last accepted bytes intact.

Read the previous campaign formats unchanged. Reject unknown bits, duplicates, missing dependencies, insufficient skill levels or overspending in stored allocations. A reset can leave a later tutorial step with no points invested. Never infer a second tutorial reward. Permit a named player to advance from the talent step after purchasing and reach the combat template step. Preserve the ability to skip.

## Evidence and limits

Compare purchases, resets and action availability with the pinned original service using synthetic players and clocks. Cover all fifteen first choices, each tree, all five tiers, each two-parent join, leveling after investing, all 38 unlocked actions and the twelve default actions. Separate real progression from high-level fixtures. Verify the game through HTTP, fresh processes, restart, legacy saves, independent characters and refused transitions. Report local cost, verifier coverage, deliberate faults and remaining gaps.

The original node descriptions include thirty passive bonuses. A purchase counts for prerequisites and balance. Do not invent a numerical effect without finding a consumer in the pinned game. Display the distinction. Executing a saved action rotation is a separate integration step. The player must be able to see the new unlocks and their costs here, without implying that the current automatic fight already uses them.
