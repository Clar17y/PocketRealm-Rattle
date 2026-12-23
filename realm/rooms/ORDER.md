# Two orders in the same room

The [initial rule](https://github.com/Clar17y/PocketRealm-Rattle/blob/24707d298fad89e289ca86a3de7d237ad440f3e4/realm/rooms/CONTRACT.md) says to retain slot order. The [first implementation](https://github.com/Clar17y/PocketRealm-Rattle/commit/e235ebcc83c8bc7058deb1db3f66e426c61cd53a) also used that order to enter combat. Reading the two [site helpers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combat/helpers.ts) together with [room advancement](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatCore.ts) shows why this needs refinement.

1. Parse and retain original discovery slots. Apply weathering to the first living occupants in slot order. A dead or decayed slot never consumes another removal.
2. Select the first room that still has living occupants. Sort its living occupants by role, ordinary first, then elite. Within each group use original slot order. This is the order the unmodified helper supplies to combat.
3. Resolve the whole room. Transfer deaths from combat positions back to the corresponding original slots. Keep the original slot order for the next decay and for persistent identity.

This rule applies to all previously accepted layouts, including mixed rooms. Preserve the original contract and recorded attempts. Unchanged numerical proof obligations, the entire battle grid and all campaign cases remain required. The independent service fixture must use the original helper's ordering directly.
