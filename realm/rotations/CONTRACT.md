# Save a combat template and try its decisions

Bring the original [template service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combatTemplateService.ts), [route constraints](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/templates.ts), [action definitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/combatActionDefinitions.ts) and [action chooser](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/actionResolver.ts) into the local game. A player can save, edit and compare conditional rotations, select the active template, try its choices and advance the guide. Isolate each character's templates. Preserve old campaign formats.

## State and transitions

A character with no templates uses one implicit Light Attack slot. Save the first template as active. A subsequent creation leaves the selected template unchanged. Preserve creation order and stable local IDs. An active template cannot be deleted. Renaming or replacing slots preserves identity and active status. Clear only the requested inactive template. Do not reuse its ID for a fresh creation. Creating, editing, activating and deleting consume no turns, items, gold, skill points or combat XP. Require the recipient and revision on every write. Check a concurrent choice and a lost reply. Unsuccessful submissions cannot change the stored file.

Check the free limit of five and the active Champion limit of twenty on creation. Expiring Champion status leaves earlier choices intact. Keep names and labels as data and escape them on every screen. Enforce the original one to 64 character API name limit. The original editor trims the name and restricts it to 40. The local game uses per-slot editing and the existing request and campaign size limits. A saved rotation must contain at least one slot. Keep the visible order for play. Test insertion, removal, replacement and swapping.

## Availability and conditions

Start from all twelve default actions, including the six consumables. Unlock the other 38 using the actual talent allocation. Check both the normal and conditional actions on creation and slot replacement in their original order. Reject unavailable and unknown actions separately. A later talent reset can leave references to previously available choices. Renaming or activating such a template stays possible. Slot edits must pass current validation. A stored action must still exist in the pinned registry.

Represent each slot as a normal action with an optional condition and then-action. Support HP, stamina and mana below or above an integer percentage from zero to 100. Also support presence or absence of a named buff or debuff, any debuff and any magic damage over time. Reuse the checked action logic. Step through the ordered slots cyclically. Keep original threshold arithmetic, named-effect semantics, pin precedence, resource exhaustion, the stamina potion exception and any affordable alternative. Show which action would be used, why Defend can replace a choice, and how much it costs. Expose the active choice on an actual player screen with the character's resources. Preserve the default when no template has been set.

## Evidence and boundaries

Compare the catalogue, transitions, failure priority and choices with pinned game functions under deterministic inputs. Exercise old and named campaigns, multiple templates, stale and malformed requests, invalid stored data, restart, retained unlock references, exact limits and reset. Measure local request cost and report what the verifier proves.

This step covers editing, activation and action selection in a preview. Previewing is free and cannot consume a potion or change the saved character. Continue to label the existing automatic battle rotation until it also executes these choices, their effects and mixed skill awards throughout direct fights, ambushes and sites. Record this distinction on the player screens and in the results.
