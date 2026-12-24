# Fight a hunt with the selected combat template

Connect the active template to real direct hunts at Forest Edge and in all later wilderness areas. Follow the pinned [combat engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateCombatEngine.ts), [combat service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combatOrchestrationService.ts) and [potion service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/potionService.ts). Preserve existing no-template campaigns and their logs.

## Before the first roll

Honor the current player, revision, location, recovery, admission, 50-turn cost, old injury, exact prefix and draw cursor. Begin with the actual physical and working equipment, attributes, three combat levels, live talent unlocks, ordered slots, pool values and carried consumables. The absence of a saved template still selects Light Attack. Previously saved choices remain present after a talent reset. For direct fights filter the registry to the actions the player can currently use.

## Each round

Resolve the selected slot and its optional second branch on every pass, including the actual fractional stamina and mana. Use the original pre-round regeneration, effect ticks, pinning, affordability, potion fallback, initiative, damage, hit checks, damage channels, armor, healing, effects and expiration. Keep original action identities, including selections that cannot execute, the cost paid on a lethal first strike, per-hit equipment wear and the exact random cursor after battle. Enforce the original round limit. Track the effects of all 50 player action definitions in ordinary solo hunts, including the actual behavior of ally and group actions used alone.

A potion action may use only the available quantities of consumables the native player carries, never the stash. Preserve potion sickness and selection order. Record which items were actually consumed and verify balances on victory, defeat and draw. The application does not fabricate an item to make an action useful. Additional recipes and acquisition paths can extend the available pool.

## Payout, restart and evidence

Preserve loot, flee, gold, injury, resource write and cooldown rules. Compute Melee, Ranged and Magic contributions using damage plus half the resource costs, including the original handling of effects and non-damaging actions. For a victory distribute raw XP in proportion, floor each share and give the remainder to the highest contribution in the source tie order. Apply grants separately in service order. No win means no XP. Preserve each per-skill window, total levels and character points. Never allow a refusal or half-complete write to charge any part of the action.

Retain the two direct reports across later template edits, retirement, respec, potion or gear changes and skill advances. Capture only the original inputs needed to replay, preserve the earlier formats and validate every persisted field before use. A new log must show the actual choices, both pools, damage, healing, effect outcomes, item use and XP per skill. Older reports still use their recorded inputs. Compare selected real outcomes with the original game using identical inputs, including missing resources, locked slots, initiative, channeling, effect expiry, partial inventories, mixed XP and terminal cases. Exercise browser actions, exact writes, restart, stale and simultaneous forms. Identify unproved properties and measured performance.

Travel and exploration have distinct shared-resource and tape rules. Automatic and manual sites also have a different engine. Integrate those paths separately and label what still uses the default on player screens. Never imply that a template changed a battle on a path that does not consume it.
