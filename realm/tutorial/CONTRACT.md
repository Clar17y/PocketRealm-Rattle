# Lead a new character through the whole tutorial

Finish the guided first steps of the original game in the private native game. A new character learns the core loop in the original's order, can skip at any step, never gets stuck, and gets the same reward. Follow the [step list](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/tutorialConstants.ts), the [texts and highlighted tabs](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/tutorial.ts), the [route that changes the step](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/player.ts#L239-L282) and the [special exploration](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/exploration/startRouteService.ts#L93-L275).

The native game already guides a named character through the welcome, the weapon, equipping it, the first talent and the first combat template. It stops at the attribute points and offers nothing but a skip there. The [first day](../arrival/CONTRACT.md) and the talent and template areas own those five steps. This area keeps them unchanged and adds the rest.

## Steps and what proves them

The original keeps one number per player, zero at birth. Steps 0 to 12 are active, 13 means completed and -1 means skipped. The native record writes 14 for skipped. Any step can be skipped. Otherwise the number only ever grows by one.

The original's server does not check that a step was done. The browser reports each step after it saw the matching answer. The native game has no scripts, so the server decides from the saved character or from the action itself:

| Step | The original advances when | The native game advances when |
|---|---|---|
| 0 Welcome | the player closes the dialog | the player starts the guide |
| 1 Starter weapon | Kessa's weapon was claimed | the player continues with a weapon |
| 2 Equip | any item was equipped | the player continues with the weapon worn |
| 3 Skill points | a purchase leaves no point | the player continues after learning a talent |
| 4 Template | a template was saved | the player continues with a saved template |
| 5 Attribute points | an allocation leaves no point | the player continues with no point left |
| 6 Explore | an exploration ended, won or lost | the guided exploration is saved, won or lost |
| 7 Combat | an encounter site was cleared | a room fight clears the last enemy of a site, automatically or by hand |
| 8 Gather | any deposit was worked | any deposit is worked |
| 9 Travel | a journey ended in a town | a journey ends in a town |
| 10 Refine | anything was crafted | anything is crafted |
| 11 Craft | anything was crafted after that | anything is crafted after that |
| 12 Done | the player closes the last dialog | the player finishes the guide |

Steps 6 to 11 advance inside the same saved change as the action, so an interruption can never separate the two. One action advances at most one step. The original does not look at the recipe in steps 10 and 11. Crafting gear first, or refining twice, also counts. Keep that.

An action that fails, is refused or belongs to another step changes nothing in the guide. A lost guided exploration does advance. A lost room fight, an abandoned site and a journey that ends in the wild do not. Only the place where the journey ends matters. The [travel route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.ts#L650-L686) reports the town where a knocked out character wakes, or the town that a fleeing character left and returned to, and the [browser](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/hooks/useTravelActions.ts) counts both. A knockout outside a journey does not count.

## Refusals

A step request is checked in the original's order. A request other than a skip or the next number is `INVALID_STEP`, also after the end. Then a completed or skipped guide answers `TUTORIAL_COMPLETE`. After a skip, a request for step 0 passes the first check and fails the second, as in the original. The native game adds one more reason for `INVALID_STEP`: the next step is not proven yet. Steps 7 to 12 are never accepted from a form, because only the action itself proves them.

## The guided exploration

At step 6 the next accepted exploration is special, whatever its form asked for. Every ordinary refusal still comes first and in its usual order: a site fight that is not over, recovering, a full backpack, no health, the wrong place, turns outside the allowed range and a locked tier. The turns of the form are checked and then replaced.

* Starting it requires 100 turns. A bank with fewer refuses it.
* Nothing is drawn for the route. Exactly one ambush happens, at turn 50. There is no site, deposit, cache, regional event or random exit.
* The enemy is a Field Mouse without a prefix in its normal role. None of this uses a random draw, so the fight starts with the character's current random state. In a wild region without a Field Mouse it is the first enemy of that region's list.
* [World events](../worldevents/CONTRACT.md) change neither the route nor the enemy. The original [strengthens or weakens](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/explorationOutcome/ambush.ts#L93-L181) only the enemies of an ordinary exploration. It still lists the active events next to the guided fight. The native report names none, because none applied. The clock of the events runs on as with any other action.
* Fight, wear, potions, loot, experience, records and quest progress follow the rules of any other ambush.
* A win uses all 100 turns. A loss stops at turn 50, returns 50 turns and applies the ordinary flight or knockout.
* The turns used count as exploration when the highest open tier was chosen. Reaching full exploration opens the remaining exits as usual.
* The guide moves to step 7 after a win and after a loss.

Any later exploration is ordinary again.

## Rewards

Completing the guide unlocks the achievement `tutorial_complete`, "The Graduate", with its title. It pays no turns, points or items, in the original either. An achievement needs [tracking](../badges/CONTRACT.md), and the guide can be completed only once. So the last section tells a character without tracking and offers to start it first. Skipping unlocks nothing and cannot be undone. Kessa's weapon and the starting buckler, deposits and mouse site keep their own rules.

## Never stuck

Every step can be skipped while the guide is active, also while recovering, without turns or with a full backpack. Only the last step shows no skip, because everybody can finish it. The original covers its skip with the closing dialog there. The server still accepts one, as in the original. The guide names what is missing and links to the page that solves it: finishing a [site fight](../siteplay/CONTRACT.md) that keeps the player from the step, recovering at camp, returning to Forest Edge, exploring for another site or deposit, gathering more logs.

The original can get stuck where the browser's event cannot happen again. One example is a player who spent all attribute points before step 5. There the native game looks at the character and offers to continue.

## Older campaigns

A character's bytes do not change until an action needs the new record. Creation, steps 0 to 5 and a skip from those steps keep the exact bytes of earlier releases. The record `PR50` first appears with the confirmed change from step 5 to step 6. The older record then stays at 5 and `PR50` holds the current step and which saved exploration report is the guided one: none, the Forest Edge report or the report of another region. A later exploration that replaces this report clears the mark. A skip from step 6 or later is stored there as 14.

No record tells a new character that wandered off from an older campaign that played on. So the campaign's own state decides. A campaign has played on when it has any character experience or any journey, hunt or room report, but no `PR50`. The guide then stays as quiet as in earlier releases: its section on the page of the current location and on the pages where the step itself is done, no banner elsewhere and no highlighted tab. It never changes an exploration, because that needs step 6, and only the player's own confirmation leads there. The original did something similar when it introduced the tutorial. It [marked every existing player as done](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/migrations/20260220180951_add_tutorial_step/migration.sql) without the achievement.

The unnamed first campaign has no guide, as before.

## Pages

While the guide is active, every page of the character shows the original's banner for the step and a skip. The page of the current location also shows the original's dialog as an ordinary section. Their words are adapted to the local pages and to the place where the character is. The tab that the original highlights gets a visible and spoken mark. The banner links to the page where the step is done. The original opens that page by itself.

Pages that a party shares, such as Friends, Mail, Rankings and the account page, hold no forms of a campaign. Their banner only links to the guide.

On the Explore page, step 6 offers only the fixed 100 turns, without a choice of turns or tier.

## Hints that appear once

The original explains some features once: the Forge, the town stash, loot overflow, the skill tree, combat templates and the XP rate. Ten more pages use the same component. The [seen mark is kept by the browser](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/common/FeatureTutorial.tsx), not by the player: all characters used in one browser share it and the server never learns it.

Keep that. A hint appears when its page is opened, until the player presses "Got it". The answer to a form shows none. Each confirmation stores a separate mark in this browser so two tabs can confirm different hints at once. Read older combined marks as well. No campaign or shared file changes. Reading a page never sets the mark. No hint appears while the guide is active. The XP rate hint can appear on every page of a campaign, but not on the pages that a party shares. It names the skill with the lowest current rate and needs a rate that is rounded below 100%.

Loot that waits for a choice hides the hints in the original. The hint about loot overflow is part of that choice, so [its own switch](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/page.tsx#L320-L364) hides it too and no player ever sees it. The native game shows this one hint next to the pending loot in Storage, where the original meant it to be. The others wait until the loot is claimed, discarded or expired.

Offer every hint whose page exists natively, with the original's text. A sentence about something the native page does not have is left out or names the native way. The casino's hint appears in a town, where the original shows its table. The World Events page always shows the text of its hint, so it needs none. Areas that arrive later, such as guilds, add theirs to the end of the same list.

## Progress, rates and costs

The Skills page shows the sum of all skill levels. For every skill it shows the [experience of the next level](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/SkillCard.tsx) and both the XP earned in the current window and the current XP rate. The bar shows the total experience as a share of that threshold, as in the original. The rate is the [efficiency](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/skills/xpCalculator.ts#L62) of the skill's rolling window, rounded to whole percent. A window that is over counts as empty. A skill at level 100 shows no next level. The original shows a threshold there that nobody can reach.

The page of a combat template compares [the cost of one pass through all steps](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Templates.tsx#L337-L360) with what comes back in as many rounds. A step with a condition counts with its more expensive action, for stamina and mana separately. A resource is sustainable when a pass costs no more than what comes back. Otherwise the page divides the current pool by the shortfall and rounds up. The original calls this number rounds, but it counts passes. The native page keeps the number and says passes. The original changes the preview while the player edits. The native page shows it for the saved steps.

## Waiting rewards, news and an app

The links to the achievements and to the quest board show how many rewards wait, like the original's [menu](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/page.tsx#L428-L439). An unlocked achievement counts while its reward is unclaimed. A title alone is no reward. A quest counts while it is completed and not claimed. The daily bonus never counts. The original also puts a dot on its Home tab. The native links stand on every page of the character, so it needs none.

"What's New" lists what changed in the native game, newest first, with the revision and date of each change. The [original's list](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/changelog.ts) tells the history of the original, so its entries are not repeated. Its behaviour stays:

* The newest entry appears once for each browser until the player presses "Got it". The native game shows it on the page of the current location. The mark is kept next to those of the hints.
* It waits while the guide is active or loot waits for a choice. It hides the hint on its page meanwhile.
* A new player never sees old news. The original marks them as seen at step 0. Here the first action of a new character does that, because reading a page never sets a mark.
* The full list can be opened at any time from the page of the current location. The original's menu has a dot while news are unread. The native entry stays on the page instead.

A manifest lets a browser install the game as an app. It has the [original's](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/public/manifest.json) name, description, colours, start page and its two large icons. The smaller icons are left out.

## What stays out

Usage analytics, animated dialogs, automatic page changes and the page that the original shows without a connection, which needs a script. Guild tax on explored turns belongs to the guild area. The original takes it from the character without shortening the guided exploration.

## Evidence required

* Compare every pair of current and requested step with the original route, including the achievement call, and every step with the original hook that advances it.
* Run the original exploration service at step 6 and compare cost, events, enemy, draws, refund and progress with the native result for wins, flights and knockouts, in Forest Edge and in a region without a Field Mouse.
* Prove the step rules, the guided cost and refund and the validity of the new record. Deliberate faults must be refused for the stated reason.
* Play the whole guide over loopback HTTP as a solo character and as a party member, with a restart after each step, a skip, refusals, a stale form, a repeated form and an interrupted save. Clear the site of step 7 automatically and round by round.
* Compare thresholds, rates and the cost of a pass with the original's own functions, also at their limits. Check the counts, the news and the manifest over HTTP.
* Open campaigns of earlier releases at every old step. Their bytes stay the same until the player confirms step 6, and exploring stays ordinary.
* The recorded results of existing drivers do not change. The one exception is the comparison of the [first day](../arrival/CONTRACT.md). It stores hashes of whole pages, and those of a new character now show the guide. Record it again and check that only page hashes differ.
