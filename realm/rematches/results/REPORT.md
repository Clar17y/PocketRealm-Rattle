# Training against the creatures of the bestiary

Draft. Release build times, peak memory, total tests and fault counts remain open.

[Player guide](../README.md) · [Contract](../../siteplay/CONTRACT.md#training-against-known-creatures-added-25-december-2026) · [Rules](../../siteplay/src/lib.rt) · [Page and report](../../app/src/training_page.rt) · [Saved record](../../app/src/training.rt) · [What a fighter brings](../../app/src/fighter.rt)

Training runs the hunt rules without awarding loot or changing the character's pools. The save holds what the character brought, the creature and the first random word, and the game plays the fight again for each look at the report. So a report cannot claim more than the fight gives, and selling the equipment later leaves it as it was. Site rooms save the character in the same words.

## Comparison with the original

The [comparison](../../checks/training_replay.mjs) runs the pinned [route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/training.ts) and [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/trainingService.ts) with the same starting stats, plan and random words as the native probe. The service must write only the cooldown. Refused requests must use no draws and write nothing.

The [existing record](training_replay.json) predates the joined build. It covers 1,177 creature and variant pairs, 1,328 fights, 26,772 rounds and 38 altered answers. The joined comparison, expedition checks and HTTP campaign results remain open.

The formal clauses specify the order of the town, cooldown, creature, variant and health checks and the waiting time. The season, site and expedition locks belong to the application. The fight is the [direct hunt](../../tactics/README.md) against a healthy creature with an empty bag. The comparison checks each round against the original engine.

## HTTP campaign

The [campaign](../../checks/training_restart.py) starts with a new character, who hunts the creatures of Forest Edge in turn until it has been knocked out and knows more than twelve opponents, each variant counted. After every knockout it also trains with the little health it has left. Then it trains against everything it knows.

For these solo characters the campaign checks that only the report, revision and next random word change. Every third answer is lost on the way, and each old form is sent a second time. A save from before this version opens unchanged and trains after its next walk to town. Stopping the process during the request must leave either the previous save or the completed one.

In a group a permanent character and a seasonal character hunt and return to town. The game stops after the first character trains. On restart only that character has a new report and a cooldown. Both train at once when the minute ends. Repeating either form must fail. Once the season ends, its character can no longer train. A separate application test checks that the permanent character can train against creatures brought home from a season.

## Surprises in the original, kept

- The training service leaves guild bonuses out of the fight.
- Training brings no potions. A template step with a potion and another action plays that action, and a step with two potions wastes its round.
- The server also accepts a creature that was met and never beaten. Only the screen leaves it out.

## Different here, on purpose

- The original starts from the character's present health, but its [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/TrainingGrounds.tsx) plays the fight back from full health and calls the number of log lines the number of rounds. The report here shows the health and the rounds of the fight.
- A character without any health can train there. Of 400 such fights its engine ended 312 in defeat, 69 in victory and 2 in a draw after one round. In the other 17 the first action healed. The game here asks for a rest first.
- The fight uses up random words, so a hunt afterwards does not repeat its luck.
- A variant that won an ambush counts as seen locally. Training offers it once the character has beaten the species. The borrowed practice fighter shares the same cooldown.

## Limits

The comparison calls the original service with stand-ins for the database, Redis, authentication, the season guard, the plan and the numbers of the character. It does not run the web page. The native page groups choices by zone and shows a round history in place of timed playback. The cooldown page links to the report and reloads when the wait ends. The local form uses numeric identifiers and a revision. The cooldown refusal uses the game's conflict response. Timings of the two pages have not been recorded. A report plays at most 100 rounds again, as the report of a hunt does.
