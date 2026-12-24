# A workshop with real materials, stations and skill progression

Use every [pinned recipe](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/seed-data/recipes.ts) to build a browsable workshop. Follow the [crafting route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/craftRouteService.ts), [station rules](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crafting/helpers.ts) and [inventory service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/inventoryService.ts). First connect every stackable output to the playable economy. Build equipment from the same catalogue in the next step.

## Catalogue and access

Map the 196 recipes using stable seed keys. Preserve their inputs, amounts, output type, station and skill requirements, costs, XP, family and prior unlocks. Use the seven prior recipe indexes unchanged. Distinguish stackable and individual items. All 59 stackable recipes are in scope for production. Identify the 137 equipment outputs as catalog entries until their durability, rarity, rolled bonuses and owned gear records are wired. Distinguish a missing ingredient, insufficient training, an unlearned recipe and a low-level forge.

All nine production skill tracks are part of the character. Each uses its own XP, level, points and rolling window. Preserve existing Refining and Alchemy history and initialize absent skills at level one. Only credit the actual production skill. Include each level in the same shared talent budget as gathering and combat.

## Transaction

Check recovery and overcapacity before production. Wilderness has no station. The Millbrook forge supports required levels through 20 inclusive and Thornwall permits higher levels. Check the actual skill gate before station level and any advanced unlock. Quantities are integers from 1 to 99,999. Validate every ingredient and the original pre-consumption backpack limit. Adding to an existing carried stack is possible in a full bag. A stashed stack alone is insufficient. Check any reserved or pending capacity under the existing game rules.

Spend base turn cost times quantity, consume the exact materials in creation order across the backpack and stash and credit the result to a carried stack. Respect the earlier inventory and skill limits. No output is granted on refusal. Existing material records must survive a failed attempt, stale form or lost response without double consumption. Preserve the exact starting grant, regeneration, fractional carry and unrelated clocks. Work with both named characters and earlier local saves.

Store new material stacks and the order needed for later use. Old files do not encode the age order of every nonstarter world item. Document the deterministic interpretation of that missing information rather than claiming exact historical reconstruction. Preserve the file size guard. New stock must be visible to the backpack, sale, storage, discard and relevant combat paths. Never create input supplies or rewards solely to make a recipe work.

## Checks and boundaries

Check all recipes against pinned seed rows and exercise the 59 stackable outcomes against actual service calls with isolated inputs. Include missing and mixed materials, multiple stash orders, exact gate levels, both stations, wilderness, quantities and costs, full and overfull bags, cap crossings, twelve-hour skill windows, reset, upgrade, corrupted state and the last available unit in a race. Separate test-supplied inventories and levels from progression reachable in the game. Measure creation and cold reload with a real saved campaign, report proof coverage and keep the original app, databases and deployments untouched.

The local game has no guild or active expedition. Do not apply an invented discount or raise production eligibility. The shared group economy, new sources of boss trophies and all individual equipment rolls are separate integrations.
