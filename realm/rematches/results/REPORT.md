# Training against the creatures of the bestiary

[Player guide](../README.md) · [Contract](../../siteplay/CONTRACT.md#training-against-known-creatures-added-25-december-2026) · [Rules](../../siteplay/src/lib.rt) · [Page and report](../../app/src/training_page.rt) · [Saved record](../../app/src/training.rt) · [What a fighter brings](../../app/src/fighter.rt)

Training uses the hunt rules. It costs no turns, gives no loot and leaves the character's health, stamina and mana unchanged. The save records the fighter, the opponent and the seed before the first draw. The game uses them to replay the fight each time the player opens the report. Even if the player sells the equipment, the report stays the same. Site rooms use the same format for the fighter.

## Comparison with the original

The [comparison](../../checks/training_replay.mjs) runs the pinned [route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/training.ts) and [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/trainingService.ts) with the same starting stats, plan and random words as the native probe. The service must write only the cooldown. Refused requests must use no draws and write nothing.

| Recorded check | Coverage |
|---|---|
| [Fights](training_replay.json) | 1,328 with 26,772 rounds, each with actions, damage, healing, effects, exact pools and draws |
| Opponents and actions | All 1,177 creature and variant pairs and all 50 actions |
| Admission and waiting | 39 cases of place, waiting time, bestiary and health, and 13 malformed requests that the rules refuse |
| Original activity locks | 32 site refusals and 16 expedition refusals |
| Altered copies | 38, all noticed by the comparison itself |
| [Solo over HTTP](training_restart.json) | 21 fights with 434 rounds against 8 creatures in 15 variants, interleaved with 29 real hunts |
| Interrupted saves | 24 stops during a solo write, with both the previous and new saves seen |
| Damaged saves | 252 cut or changed records refused, 12 accepted records, including the unchanged control and other possible fights |

The [formal clauses](../../siteplay/specs/Lib.antt) specify the order of the town, cooldown, creature, variant and health checks and the waiting time. The application checks the season, then the site and expedition locks. The comparison exercises both locks together in the original, where the site takes precedence. For each fight it checks the rounds of a [direct hunt](../../tactics/README.md) against the original engine. The opponent starts at full health and the player brings no potions.

## HTTP campaign

The [campaign](../../checks/training_restart.py) starts with a new character who hunts the creatures of Forest Edge in turn. After each knockout the player recovers and trains at low health. Back in town, the player trains against every opponent on the list, including each available variant.

For this character the campaign checks that only the report, revision and random stream change. The client drops every third answer and repeats each submitted form. A character saved by an older version opens unchanged and can train after returning to town. The first fight also adds a weapon skill record if the old save lacks one. For damaged saves the campaign checks the startup error, including the clock error for a fight dated in the future.

The campaign stops the process at different times during a request, including immediately before and after it replaces the save. It restarts the game in the folder as it was left. The previous save must allow the same form once. The completed save must reject it as stale. Both paths must leave exactly the same fight and cooldown.

In a group a permanent character and a seasonal character hunt and return to town. The game stops after the first character trains. On restart only that character has a new report and a cooldown. Both train at once when the minute ends. For a character with achievements enabled, the campaign also checks that the achievement record takes the time of the action while the counters stay unchanged. Repeating either form must fail. Once the season ends, its character can no longer train. A separate application test checks that the permanent character can train against creatures brought home from a season.

## Surprises in the original, kept

- The training service leaves guild bonuses out of the fight.
- Training brings no potions. A template step with a potion and another action plays that action, and a step with two potions wastes its round.
- The server also accepts a creature that was met and never beaten. Only the screen leaves it out.

## Different here, on purpose

- The original starts from the character's present health, stamina and mana. Its [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/TrainingGrounds.tsx) starts playback with all three full and counts log lines as rounds. The native report shows the actual starting values and round count.
- A character without any health can train there. Of 400 such fights, 312 ended in defeat, 69 in victory and 2 in a draw after one round. In the other 17, the character healed in the first round. The game here asks for a rest first.
- The fight uses up random words, so a hunt afterwards does not repeat its luck.
- A variant that won an ambush counts as seen locally. Training offers it once the character has beaten the species. The borrowed practice fighter shares the same cooldown.

## Measured cost

This area was released together with ten others. They share one program, one build and one full check. The [report on the seasons](../../seasons/results/REPORT.md#measured-cost) names them. All 5 new deliberate faults were refused, 2 of them with a printed counterexample. They are in the rules for training, which belong to the site rooms.

Building the [game](https://github.com/Clar17y/PocketRealm-Rattle/tree/2f9708266b5e7b236d260957f03269ed55730c9c) and its tests took 1,374.41 seconds with the existing compiler and cache and reached 27,985,560 KiB. That covers the game with the tests of the application and of the wiki, and 729 steps came from the cache. Other work may have shared the machine at that time. Building the [measured revision](https://github.com/Clar17y/PocketRealm-Rattle/tree/7cd8d2b5ba4aa90f2d8775b553954e4f18158d92) took 9.57 seconds, with every test program from the cache, and gave the same binary. Between the two, only documents, records and their tests and checks changed. All 1666 tests across 78 targets passed, including 848 application tests. The [build script](../../../scripts/build-realm.sh) confirmed that the 7,115,240-byte binary is the verified one and that the compiler listed no outstanding axioms. The [manifest](build.json) binds 1427 inputs and the two records above.

We split the commands of the [full verification script](../../../scripts/verify-realm.sh) into 67 parts and ran up to 4 at once. They finished in 9,145.29 seconds. Added together, the parts ran for 32,811.55 seconds. The largest process reached 2,557,732 KiB. Together they rejected all 1101 deliberate faults across the native game and repeated the checks of all earlier releases with the same executable. The part with everything except the deliberate faults stopped in its first run, because a request of one comparison got no answer within five seconds on the busy machine. It passed when we ran it again with the same executable. The times include both runs. The comparison of the binaries, the use of the cache, the limit of 4 and the cost of each part come from logs that we do not publish.

These figures leave out the time spent on investigation, test fixtures, review and repairs.

## Limits

The comparison calls the original service with stand-ins for the database, Redis, authentication, form validation, the season guard, the plan and the character's stats. It does not run the original web page. The native page groups choices by zone. A single request returns the result and a round history, so there is no timed playback to skip. The cooldown page links to the report and reloads when the wait ends. The local form uses numeric identifiers and a revision. A repeated fight during the cooldown returns HTTP 409 here and 429 in the original. We did not time these pages.
