# The original's own tests, read against the server

The counts and verdicts describe the first version at `0372c6b1`. See [the repairs](#repaired-since-the-first-version) for what changed. Only [the last chapter](#payments-push-messages-discord-and-the-bot) is about a later version.

The backend of PocketRealm has 182 files with 2,656 unit tests. They call its TypeScript functions directly, often with a stand-in for the database, so they can't run against another server. The first comparison excluded 254 tests, including Discord, payments and push messages.

The [current server](../../realm/online/README.md#where-the-outside-services-live) includes those services.
Their recorded requests and replies are separate evidence. The historical totals below still exclude all 254 tests.

In December 2026 we asked for each of the other 2,402: would the Rattle server do what this test expects? 24 automated readers answered by reading both sources. **Nobody ran these tests against the Rattle server, and no person checked the answers.**

| Area | Tests | Same | Known difference | New difference | Doesn't apply |
| --- | ---: | ---: | ---: | ---: | ---: |
| Accounts | 60 | 49 | 7 | 3 | 1 |
| Administration | 130 | 90 | 19 | 7 | 14 |
| Friends and letters | 87 | 80 | 0 | 1 | 6 |
| Chat and live messages | 72 | 63 | 5 | 0 | 4 |
| Guilds | 236 | 219 | 9 | 4 | 4 |
| Guild expeditions | 92 | 81 | 7 | 2 | 2 |
| Bosses | 148 | 111 | 6 | 28 | 3 |
| World events | 99 | 86 | 11 | 1 | 1 |
| Travel | 58 | 49 | 2 | 1 | 6 |
| Rooms | 196 | 169 | 7 | 11 | 9 |
| Fights | 120 | 115 | 2 | 1 | 2 |
| Arena | 142 | 116 | 10 | 8 | 8 |
| Equipment and loot | 281 | 251 | 12 | 1 | 17 |
| Crafting | 27 | 27 | 0 | 0 | 0 |
| Quests | 93 | 79 | 10 | 1 | 3 |
| Skills, talents and achievements | 266 | 249 | 4 | 1 | 12 |
| Roulette and rankings | 172 | 124 | 23 | 8 | 17 |
| Seasons | 37 | 29 | 4 | 3 | 1 |
| Everything else | 86 | 37 | 16 | 8 | 25 |
| **Total** | **2,402** | **2,024** | **154** | **89** | **135** |

A known difference was already in one of the server's own [contracts](../../realm/online/README.md). The contracts of the rules that it shares with the local game don't count here. One of them does name the limit of 1,000 rounds below. The last column has tests of parts that this server doesn't need, for example of Redis. [`verdicts.jsonl`](verdicts.jsonl) has one line for each test, with a short note and the matching place in our source at [`0372c6b1`](https://github.com/Clar17y/PocketRealm-Rattle/tree/0372c6b12027bc7683b25459e71c117ca8395c8c).

## How far to trust these answers

Nine other automated readers checked all 89 tests with a new difference and 90 random tests with the answer "same", also by reading. Their answers stand under `second` in the list. All 89 differences are real.
Of the 90, 88 were right in full. The game does the same in the other two as well, but each test also looks at a detail that is different here:

- If two requests unlock an achievement at the same moment, the original can announce it twice, this server once ([achievementService:124](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/achievementService.test.ts#L124)).
- The original keeps its list of monsters in Redis for a day, and this server asks the database ([staticDataCacheService:136](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/__tests__/staticDataCacheService.test.ts#L136)).

Two of 90 would be about 45 of the 2,024 tests with the answer "same", but such a small sample can't rule out 150. The [recorded games](../server/REPORT.md#what-the-checks-establish) are stronger evidence, because there both servers really ran.

## The new differences

The 89 tests come down to 54 differences. Each entry gives our preference at the time, its number and the original tests.

### In normal play

- **Original.** 1. Without a weapon a hero hits with the best combat skill. The original counts the stamina and the damage of such a hit for this skill. Here the Arena's reply and the saved match count them for melee, also when the skill was ranged or magic.
  [pvpCombatantBuilder:579](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvpCombatantBuilder.test.ts#L579)
- **Original.** 2. If both sides still live after round 1,000 of a manual room fight, the original saves the fight and the player goes on. Here it ends as a defeat, although the hero still lives. If the player has the turns, they are charged, the enemies killed in this fight are back, and chance decides as after every defeat whether the hero escapes or is knocked out. That can cost gold and health and can send the hero home.
  [encounterSiteCombatService:1280](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatService.test.ts#L1280)
- **Original.** 3. Damage that lasts after a hit, for example from Flame Sword, names its skill in the original (`sourceScalingStat`). The log of a room fight here leaves the field out. The XP is the same.
  [encounterSiteCombatService:583](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatService.test.ts#L583), [encounterSiteCombatService:1392](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatService.test.ts#L1392)
- **Original.** 4. A lost zone fight with the enemy at full health deletes all saved wounds of this enemy in the original. Here it deletes one, so an older duplicate can count in the next fight.
  [persistedMobService:23](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/persistedMobService.test.ts#L23)
- **Original.** 5. When an earlier enemy has already knocked the hero out, the original still logs the magic attack or the Arcane Spike of a later one. Here the log says Attack or Execution Strike. Damage and rewards are the same.
  [encounterSiteMobRoleService:67](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteMobRoleService.test.ts#L67), [encounterSiteMobRoleService:117](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteMobRoleService.test.ts#L117)
- **Original.** 6. The minute between two practice fights starts after the fight in the original and before it here. After a slow fight the next one is possible a little earlier.
  [trainingService:206](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/trainingService.test.ts#L206)
- **Rattle.** 7. After an administrator has copied a season, the original can show a map without the new zones for up to 24 hours. Here the next request reads them.
  [staticDataCacheService:64](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/__tests__/staticDataCacheService.test.ts#L64), [staticDataCacheService:71](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/__tests__/staticDataCacheService.test.ts#L71)
- **Rattle.** 8. While Redis is empty, the public summary of the original lists nobody with crowns. Here the server reads them from the database.
  [publicLeaderboardSummaryService:126](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/publicLeaderboardSummaryService.test.ts#L126)
- **Rattle.** 9. When a late bet ends a round of roulette, the original can leave out the message that the next round takes bets. Here it always comes.
  [casinoService:282](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/casinoService.test.ts#L282)
- **Rattle.** 10. While a ranking is being renewed, the original can show a score beside the name Unknown and level 1. Here name and score are read together.
  [leaderboardService:371](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.test.ts#L371), [leaderboardService:456](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.test.ts#L456)
- **Rattle.** 11. While its cache of seasons is empty, the original refuses a seasonal bonus with 503. Here the server asks the database.
  [seasonGuard:23](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/seasonGuard.test.ts#L23)
- **Rattle.** 12. If an officer abandons an expedition while a room is being fought, the original can answer 409 and still count the kills for the bestiary. Here a refused request counts nothing.
  [expeditionService:1267](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionService.test.ts#L1267)
- **Rattle.** 13. If an administrator cancels a boss during a round, the original can save the changed health without the round. Here both are saved together or not at all.
  [bossEncounterService:476](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L476)
- **Rattle.** 14. If a season merge deletes a character while the original reads its health, the answer is 404. Here one read gets everything, so the answer is the health from before the merge.
  [hpService:182](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/hpService.test.ts#L182)
- **Rattle.** 15. If the lock of an account ends while the right password is being checked, the original still answers 423. Here the login succeeds.
  [lockoutService:52](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/lockoutService.test.ts#L52)

### Only with unusual rows in the database

No request writes such rows. They can come from an import or from a host's own SQL.

- **Original.** 16. A host can change the damage of a known enemy in `mob_templates`. In the original the change counts everywhere. Here it counts in zone fights and explorations, but in rooms only health and XP come from the table.
  [encounterSiteCombatCore:209](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatCore.test.ts#L209)
- **Original.** 17. If one saved reward of a boss is malformed, the original warns and shows nobody a reward. Here the player's own reward is returned unchecked, which can break its display.
  [bossJsonSchemas:139](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L139), [bossJsonSchemas:146](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L146), [bossJsonSchemas:153](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L153), [bossJsonSchemas:161](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L161), [bossJsonSchemas:252](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L252)
- **Original.** 18. The original shows no history if a saved round of a boss is malformed, and the next round starts a new one. Here the bad entries are returned and kept.
  [bossEncounterService:1822](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L1822), [bossJsonSchemas:95](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L95), [bossJsonSchemas:100](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L100), [bossJsonSchemas:220](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L220), [bossJsonSchemas:225](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L225)
- **Original.** 19. The original reads malformed effects of a boss as no effects. Here they are returned as they are, so the page can fail to draw them.
  [bossEncounterService:1793](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L1793), [bossJsonSchemas:50](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L50), [bossJsonSchemas:55](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L55), [bossJsonSchemas:60](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L60), [bossJsonSchemas:65](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L65), [bossJsonSchemas:175](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L175), [bossJsonSchemas:190](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L190), [bossJsonSchemas:194](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L194)
- **Original.** 20. The original carries valid effects of a boss into the next round. Here every round clears them. They don't change the damage on either server.
  [bossEncounterService:704](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L704), [bossEncounterService:635](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L635)
- **Original.** 21. An archive of a season with JSON `null` for its rewards becomes an object with one reward for each category in the original. Here it becomes a list that grows with each evaluation, so the page counts too many. Nobody gets an item twice.
  [seasonRewardService:27](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonRewardService.test.ts#L27), [seasonRewardService:114](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonRewardService.test.ts#L114)
- **Original.** 22. A saved skill for evasion counts for the stamina in the Arena of the original. Here the challenge answers 500. No character gets this skill in play, and `./online check` reports it.
  [pvpCombatantBuilder:338](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvpCombatantBuilder.test.ts#L338), [pvpCombatantBuilder:405](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvpCombatantBuilder.test.ts#L405), [pvpCombatantBuilder:615](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvpCombatantBuilder.test.ts#L615)
- **Original.** 23. If the bestiary has an unknown prefix such as Fierce, a practice fight of the original calls the enemy Goblin, and here it is Fierce Goblin. Both use the numbers of a Goblin.
  [trainingService:223](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/trainingService.test.ts#L223)
- **Original.** 24. An expedition ends when its party is wiped out for the third time. If a row already has three or more, the original ends the expedition with the next one. Here that round can't be saved, so the expedition stays open.
  [expeditionService:650](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionService.test.ts#L650)
- **Original.** 25. If points were spent on an unknown talent, the original counts them and answers 400 when the rest doesn't suffice. Here the answer is 500.
  [skillPointService:136](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/skillPointService.test.ts#L136)
- **Original.** 26. The original lets a hero fight an enemy with negative XP and gives none. Here the fight answers 500 and costs nothing.
  [combatOrchestrationService:687](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/combatOrchestrationService.test.ts#L687)
- **Neither.** 27. If only one of two living enemies in a room has a template, the original charges for both and counts two kills. Here only the enemy that was fought is charged and counted.
  [encounterSiteCombatService:700](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatService.test.ts#L700)
- **Neither.** 28. With a negative price for a recipe or a journey, the original asks for nothing. Here the request answers 500 and changes nothing.
  [guildTaxService:265](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildTaxService.test.ts#L265)
- **Neither.** 29. The original treats a saved bet of an unknown type as a bet on one number, which pays 36 times the stake. Here it pays nothing. An unknown status of an expedition is shown as failed there and unchanged here.
  [validateEnum:13](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/validateEnum.test.ts#L13), [validateEnum:17](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/validateEnum.test.ts#L17)
- **Rattle.** 30. If an item in a saved fight has an empty name, the original shows the empty name. Here the page shows the present name of the item.
  [lootService:744](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/lootService.test.ts#L744)

### Only when the database refuses a statement

- **Original.** 31. If the message about a defeated boss can't be saved, the original logs this and keeps the kill. Here the whole round is undone and tried again, so a fault of the chat can hold up a boss.
  [bossEncounterService:1206](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L1206)
- **Original.** 32. If the automatic signup of one player fails, the original goes on without this player. Here the round is undone for everybody and tried again.
  [bossEncounterService:879](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L879)
- **Original.** 33. If the token for the confirmation letter can't be saved, the original still opens the account. Here the registration answers 500 and saves nothing.
  [auth:201](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.test.ts#L201)
- **Original.** 34. If a ranking can't be read, the original can still answer with the scores that Redis has. Here the page answers 500 or 503 once the kept one is too old.
  [leaderboardService:1250](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.test.ts#L1250), [leaderboardService:1587](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.test.ts#L1587)
- **Rattle.** 35. If only the query for the Arena ranking fails, the original can show new levels with an old time. Here every page has its own time.
  [leaderboardService:574](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.test.ts#L574), [leaderboardService:1603](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.test.ts#L1603)
- **Rattle.** 36. If the first session of a new account can't be saved, both answer 500. The original keeps the account and refuses a second try with 409. Here nothing is saved and the second try can succeed.
  [auth:233](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.test.ts#L233)
- **Rattle.** 37. If the session of a login can't be saved, both answer 500. The original keeps what the login has changed so far, for example the cleared count of wrong passwords. Here all of it is undone.
  [auth:315](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/auth.test.ts#L315)
- **Rattle.** 38. If the XP of one fighter can't be saved, both stop paying. The original keeps the defeat and the rewards given so far. Here everything is undone and the round is tried again.
  [bossLootService:206](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossLootService.test.ts#L206)
- **Rattle.** 39. If the letter about a friendly fight can't be saved, the original keeps the 200 turns. Here the player gets them back with a 500. In that first version such a fight only started if the IDs of the players were also those of accounts. [Now all friends can spar](../../realm/online/REPAIRS.md#friends-can-spar).
  [sparService:137](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sparService.test.ts#L137), [sparService:148](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sparService.test.ts#L148), [friendMailService:417](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/friendMailService.test.ts#L417)

### Only in logs and statistics of the host

- **Original.** 40. The original records the time of every kind of request. Here the reads of one loot session and of one Arena match are missing.
  [apiLatencyMetricsService:106](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/apiLatencyMetricsService.test.ts#L106), [apiLatencyMetricsService:120](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/apiLatencyMetricsService.test.ts#L120)
- **Original.** 41. The original keeps fractions of a millisecond for the average and rounds for the histogram. Here they are cut off first, so 25.6 ms counts as at most 25 and not as at most 50.
  [apiLatencyMetricsService:137](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/apiLatencyMetricsService.test.ts#L137)
- **Original.** 42. The original logs that a visitor broke off a request. Here nothing is logged.
  [requestLogger:132](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/requestLogger.test.ts#L132)
- **Original.** 43. The original logs who disbanded which guild. Here the log has no such line.
  [guildMembershipService:811](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildMembershipService.test.ts#L811), [guildService:421](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildService.test.ts#L421)
- **Original.** 44. `LOG_LEVEL` can silence the original. Here it has no effect.
  [logger:33](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/logger.test.ts#L33)
- **Original.** 45. The original writes its version into the first line of the log. Here the version is missing.
  [version:28](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/version.test.ts#L28), [version:33](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/version.test.ts#L33)
- **Original.** 46. If the saved rewards of a boss are no object, both show none, but only the original warns.
  [bossEncounterService:1841](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L1841), [bossEncounterService:1850](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/bossEncounterService.test.ts#L1850), [bossJsonSchemas:259](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L259), [bossJsonSchemas:263](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/bossJsonSchemas.test.ts#L263)
- **Original.** 47. The original saves two ambushes of one journey with one statement. Here each has its own, and the database sends the whole fight back although nobody needs it.
  [zoneRoutesService.travelPerformance:229](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/zoneRoutesService.travelPerformance.test.ts#L229)
- **Rattle.** 48. If the name of the season isn't in the cache, a support ticket says Seasonal Realm in the original. Here the server looks up the name.
  [support:116](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/support.test.ts#L116)
- **Neither.** 49. Two actions with the same 95th percentile can stand in another order.
  [apiLatencyAdminService:22](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/admin/apiLatencyAdminService.test.ts#L22)
- **Neither.** 50. The original logs every new guild. Here only the guild's own log in the game has it.
  [guildService:61](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildService.test.ts#L61)
- **Neither.** 51. The original has a function that lists crowns by week. Nothing calls it, and it doesn't exist here.
  [crownService:197](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crownService.test.ts#L197)
- **Neither.** 52. The original has a function that deletes wounds after two hours. Nothing calls it, and it doesn't exist here.
  [persistedMobService:183](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/persistedMobService.test.ts#L183)

### Only with odd requests

- **Original.** 53. An empty `action` in a query for the times of requests means all actions in the original. Here it finds none.
  [apiLatencyAdminService:65](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/admin/apiLatencyAdminService.test.ts#L65)
- **Neither.** 54. A world event of 0.1000002 hours ends one millisecond later here.
  [worldEventService:188](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/worldEventService.test.ts#L188), [admin:189](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/admin.test.ts#L189)

## Repaired since the first version

The 33 repairs below cover 32 entries above. Entry 29 combines two separate decisions.
For entry 28 the repair is an earlier warning to the host. A negative price still gives a different reply.
The last column names the [trial](../../realm/online/trial) and the case that checks the new behaviour.

| Entry | Area and number | Change | Check |
| --- | --- | --- | --- |
| 1 | fights 1 | Unarmed Arena attacks credit damage and costs to the strongest skill while the style stays melee. | `people.py unarmed` |
| 2 | sites 4 | A manual room fight continues past round 1,000 if both sides live. | `battle.py routes long_room` |
| 3 | sites 5 | Each tick of damage in a room names its scaling skill. | `battle.py routes tick_sources` |
| 4 | sites 6 | A defeat against an unhurt enemy clears all matching wounds. | `battle.py routes duplicate_wounds` |
| 5 | sites 8 | A move without a target keeps the name for its damage type. | `battle.py routes empty_targets` |
| 6 | fights 4 | The minute between practice fights starts after the fight. | `battle.py routes slow_training` |
| 16 | sites 1 | Room fights keep the enemy statistics read from the table when play resumes. | `battle.py routes room_stats` |
| 17 | bosses 4 | One malformed reward hides the whole reward column. | `rounds.py boss_columns` |
| 18 | bosses 5 | Invalid boss summaries disappear and the next round starts a fresh list. | `rounds.py boss_columns, boss_carry` |
| 19 | bosses 6 | A malformed effect clears the whole list of boss effects. | `rounds.py boss_columns` |
| 20 | bosses 7 | Valid boss effects survive a round. | `rounds.py boss_carry` |
| 21 | casino 7 | A null season archive takes one reward per category even on repeat evaluation. | `office.py archive` |
| 23 | fights 5 | Practice names the creature with the prefix that supplied its statistics. | `battle.py routes training_prefix` |
| 24 | guilds 4 | A wipe ends the expedition even if the saved count already exceeds the limit. | `rounds.py excess_wipes` |
| 25 | progress 2 | Unknown purchases count against the saved balance before the whole list is checked. | `hero.py saved_balance` |
| 26 | sites 3 | Negative creature XP counts as zero before bonuses and the fight can finish. | `battle.py routes negative_xp, world.py negative_xp` |
| 28 | guilds 3 | The database check reports negative recipe and journey prices while the actions still refuse them. | `goods.py check_prices` |
| 29a | talk 3 | An unknown or blank bet type pays as a straight bet. | `office.py stored` |
| 29b | talk 3 | An unknown or blank expedition status appears as failed. | `rounds.py expedition_status` |
| 31 | bosses 1 | A refused announcement leaves the boss kill and its rewards intact. | `rounds.py refused_fall` |
| 32 | bosses 2 | A failed automatic signup undoes only its own debit and signup. | `rounds.py refused_renewal` |
| 33 | accounts 1 | A refused verification link leaves the new account, hero and session intact. | `entry.py registration` |
| 34 | casino 5 | A refused refresh can return the last public ranking with its original time. | `awards_kept.py fallback` |
| 40 | accounts 5 | Timing includes the loot session and Arena match detail routes. | `office.py boundaries` |
| 41 | accounts 6 | Averages keep fractional milliseconds and histograms use rounded samples. | `office.py boundaries` |
| 42 | progress 1 | A client leaving during a request produces one log line. | `check.py abandoned` |
| 43 | guilds 1 | A confirmed disband logs the guild and leader IDs once. | `check.py disband_log` |
| 44 | talk 4 | LOG_LEVEL filters messages and an unknown setting stops startup. | `hosted.py log_levels` |
| 45 | talk 5 | The first information line gives the release version. | `check.py release` |
| 46 | bosses 9 | A non-object reward column causes a warning without exposing its values. | `rounds.py boss_columns` |
| 47 | world 2 | Travel saves all ambushes in one statement without returning the rows. | `world.py laden` |
| 53 | accounts 8 | A blank action filter includes all actions. | `office.py boundaries` |
| 54 | world 1 | An event deadline drops fractions of a millisecond after adding its duration. | `rounds.py events` |

## Payments, push messages, Discord and the bot

The current server and the [Discord bot](../bot/README.md) cover the 254 tests that the first comparison left out, and the 321 tests of the original's bot. On 28 December 2026, 16 more automated readers asked the same question for these 575 tests. They read the sources at [`afe51ef3`](https://github.com/Clar17y/PocketRealm-Rattle/tree/afe51ef38727ce51bf9bad66328360d1fc6a2a40). Again nobody ran the tests against our programs, and no second reader checked the answers "same".

| Area | Tests | Same | Known difference | New difference | Inner detail |
| --- | ---: | ---: | ---: | ---: | ---: |
| Payments and push messages | 34 | 31 | 1 | 1 | 1 |
| Discord on the server | 220 | 211 | 6 | 1 | 2 |
| Discord bot | 321 | 291 | 1 | 8 | 21 |

An inner detail is, for example, which function a mock received or whether a source file imports Prisma. The command that sets up a Discord server came a day later, and its 13 tests were read again then. [`additions.jsonl`](additions.jsonl) has one line for each test. Where known, `shown_by` names the recording, trial or unit test that shows the behaviour. A recording holds what the original did. The trials and unit tests ran only our programs.

Eight of the ten new differences are repaired: the bot now logs what seven of these tests expect, and its requests without a body carry no `content-type`. The other two tests give an inner function a value that neither a request nor the database can give it.
