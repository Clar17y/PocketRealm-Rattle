# Training against the creatures of the bestiary

Draft. Release build times, peak memory, total tests and fault counts remain open.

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

## Limits

The comparison calls the original service with stand-ins for the database, Redis, authentication, form validation, the season guard, the plan and the character's stats. It does not run the original web page. The native page groups choices by zone. A single request returns the result and a round history, so there is no timed playback to skip. The cooldown page links to the report and reloads when the wait ends. The local form uses numeric identifiers and a revision. A repeated fight during the cooldown returns HTTP 409 here and 429 in the original. Page timings remain open.
