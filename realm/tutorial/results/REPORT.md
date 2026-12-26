# A guide that believes only what happened

[Player guide](../README.md) · [Contract](../CONTRACT.md) · [Rules](../src/lib.rt) · [Saved step](../../app/src/guide_store.rt) · [Pages](../../app/src/guide_page.rt) · [News](../../app/src/news.rt)

## Who decides that a step is done

In the original, the browser watches the player and reports each finished step. The server only checks that the number grows by one. The native game has no scripts, so its server decides alone.

- **Up to the attribute points** the player confirms each step. A form can only claim a talent, a template or spent points that the saved character shows.
- **From the first exploration to the second crafting** no form can move the guide. The action does it, inside the same saved change. An interruption can't separate the two.
- **At the end** the player confirms once more, and the achievement is saved with that confirmation.

## The saved step

A new record appears with the confirmed step to the first exploration, and never before. Until then a save has the same bytes as in earlier releases. The record holds the step and which exploration report is the guided one.

Loading checks both against the rest of the save. Every step needs a minimum number of revisions. The guided report must describe exactly one fight at turn 50 of 100, against the right enemy. A step after the exploration needs an exploration report, and a step after the site needs a room report, because the game replaces these reports but never removes them. A record that no play of the game leaves is refused, and the other characters still open.

A character from an earlier release has nothing that tells whether its player still follows the guide. The game looks at its experience and its reports. If it has already played on, the guide keeps quiet, and an exploration stays ordinary until the player continues.

## Compared with the original

The [comparison](../../checks/tutorial_replay.mjs) runs the pinned step route, the browser's hook with the calls of every action that uses it, the texts and the exploration with its special branch, up to its first fight. Two more scripts supply the campaign: [complete guided explorations](../../checks/tutorial-plans.mjs) with fight, loot and flight, and the [texts, XP rates and template costs](../../checks/guide-pages.mjs) that the original's pages show.

| Recorded check | Coverage |
|---|---|
| [Step requests](tutorial_replay.json) | 225 pairs of the current and the requested step, and 120 pairs of a step and an action |
| Requests from a form | 1,800 combinations with what the character shows |
| Guided explorations | 582 in every region, 318 of them count as exploration, and 624 ordinary ones |
| Saved records | 17,680 combinations of old step, new step, report and revision |
| Altered copies | 14, all noticed by the comparison itself |
| [Played over HTTP](tutorial_restart.json) | 13 guided explorations: 4 won, 3 ended in a knockout, 3 in an escape with wounds and 3 in a clean one |
| Actions next to a twin without the guide | 26, both saves equal except for the step |
| Refused requests | 45 repeated or old forms, 620 wrong steps |
| Damaged records | 23, each refused for a page and for a form |
| Numbers on the pages | 584 rows of the Skills page and 115 template costs |
| [Earlier character path](arrival_compare.json) | 2 games, 4 restarts and 16 saved snapshots |

The exact clauses cover the answer to every step request, what a form can claim, which action moves which step, the one special exploration with its price, refund and enemy, and the oldest revision that each step can have. Texts, pages, the browser's mark and the reading of a save are established by comparison and tests, not by proof.

All 20 deliberate faults in the new rules were refused, 18 of them with a printed counterexample. For the other two the checker names the broken rule. The achievement rules gained the goal for a finished guide, and their 20 faults were refused too. In both groups a rewrite with the same meaning passed.

## Played over HTTP

The [campaign](../../checks/tutorial_restart.py) goes through the whole guide with the forms a browser would send and restarts the game after every step. A twin that skipped the guide takes every later action at the same time. Afterwards both saves are equal except for the step, so the guide changes nothing but itself.

Site rooms count when they are fought automatically and when the player decides every round. While such a fight is open, the guide on the Location page leads back to it. A lost room, an abandoned site and a knockout leave the step as it is, and the page names a way on each time.

The campaign loses replies, sends forms twice and at the same time, and kills the process at ten different moments of the guided exploration. The file then holds the old or the new state, and the exploration happens once. Three members of one group stand at different steps and don't move each other. Older characters at each of the first six steps keep their bytes and explore as before.

Each explanation shows until the same browser has confirmed it, and no save changes. Opening a page never sets the mark.

## Surprises in the original, kept

- A lost guided exploration counts. So does a journey that ends with a knockout, because the player wakes in a town.
- Any recipe counts for both crafting steps. Two planks in a row finish them.
- The last step seems to have no skip, but a request for one is accepted.
- The bar of a skill shows its total experience as a share of the next threshold, so it doesn't start at zero after a new level.
- The preview of a combat template says rounds where it counts passes. The native page keeps the number and uses the right word.
- The Graduate pays nothing but its title.

## Different here, on purpose

- Someone who spends all attribute points before the guide asks for it can go on. The original waits for an event that can't happen again.
- The original's explanation of loot overflow is hidden by the same condition that would show it, so nobody ever sees it. Here it stands next to the waiting loot.
- The original lists the active world events next to the guided fight, which none of them changes. The native report names none.
- The original opens the page of a step by itself. The native guide links to it and marks its menu entry.

## Limits

The comparison supplies health, place, bank and the result of the fight. It doesn't run the original's database or web page. The explanations are adapted where a native page works differently. We checked those texts by reading. The mark of an explanation is a cookie, so a browser that deletes its cookies shows them again.

The tests load the manifest and the icons but don't install the game. The deliberate faults change one rule at a time.
