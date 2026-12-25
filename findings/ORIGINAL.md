# Appendix B: what was found in the original game

Back to the [overall report](README.md).

Each row is a behaviour of the pinned original that the authors of a report called a bug or a surprise. The source column links the pinned code. Where a report links only a file, or describes the behaviour without a link, this page does the same and does not guess a line. All were seen by reading the code or by running it with synthetic data. None was confirmed on the live game, and some may be intended.

## Found while porting the playable game

| # | Behaviour of the original | Source | What the port does | Evidence |
|---:|---|---|---|---|
| 1 | A new free account is written with 86,400 turns. The first read shows the cap of 64,800. | [`gameConstants.ts L22`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L22) | Keeps | [report](../realm/arrival/results/REPORT.md) |
| 2 | The starting shield raises maximum health to 104 but not current health, so a new character reads 100 of 104 and heals without fighting. | see report | Keeps | [report](../realm/arrival/results/REPORT.md) |
| 3 | Spending a point on Vitality changes the rate applied to all time since the last health update. Health can jump at once. | see report | Keeps | [report](../realm/attributes/results/REPORT.md) |
| 4 | Monster abilities are chosen by words in the name. An elite rat with the prefix Venomous fights with spider abilities. | [`encounterSiteMobRoleService.ts L119, L129`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteMobRoleService.ts#L119) | Keeps | [report](../realm/rooms/results/REPORT.md) |
| 5 | Enemies in a room fight in an order sorted by role, not the order in which they are stored. | see report | Keeps | [report](../realm/rooms/results/REPORT.md) |
| 6 | The player and the last enemy can both reach zero health in one round. The original grants the win and the chest and does not start recovery. | see report | Keeps. The first native version refused this win | [report](../realm/vault/results/REPORT.md) |
| 7 | With a full backpack, a chest summary lists gear that went to pending loot and is not owned. | [`dropRollingService.ts L125–L136`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/dropRollingService.ts#L125-L136) | Keeps | [report](../realm/pack/results/REPORT.md) |
| 8 | A hidden cache that would be empty draws a fallback item, which also moves the random sequence for later actions. | [`cacheLootService.ts L244–L255`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/cacheLootService.ts#L244-L255) | Keeps | [report](../realm/pack/results/REPORT.md) |
| 9 | Equipping and drinking look an item up by its number without excluding the stash, so a stashed item can be worn. | [`equipmentService.ts`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/equipmentService.ts), [`consumableService.ts`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/consumableService.ts) | Keeps | [report](../realm/pack/results/REPORT.md) |
| 10 | A full backpack allows mining into a carried stack above the limit but refuses a craft that would free a slot. | see report | Keeps | [report](../realm/pack/results/REPORT.md) |
| 11 | Repairing an undamaged item succeeds and changes nothing. The turns owed after a knockout are fixed even if the gear that raised health then breaks. | see report | Keeps | [report](../realm/kit/results/REPORT.md) |
| 12 | Gear wears 1.5 times faster in an elite ambush, also without a prefix. Site rooms use 1. | [`durabilityService.ts`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/durabilityService.ts) | Keeps | [report](../realm/kit/results/REPORT.md) |
| 13 | With empty hands, a site room credits Melee experience and a direct hunt credits the highest attack skill. | [`damageCalculator.ts L175–L222`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/damageCalculator.ts#L175-L222) | Keeps | [report](../realm/styles/results/REPORT.md) |
| 14 | Thirty talents describe passive bonuses. A search of the pinned server and engine found no calculation that uses them. | [`TalentTree.tsx L315–L319`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/TalentTree.tsx#L315-L319), [`talentTreeDefinitions.ts L37`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/talentTreeDefinitions.ts#L37) | Keeps costs and links, labels the effects as previews | [report](../realm/talents/results/REPORT.md) |
| 15 | Talent points come from one balance over all skills, so a mining level can pay for a combat talent. | see report | Keeps | [report](../realm/talents/results/REPORT.md) |
| 16 | Character experience is 30% of each single award, rounded down. Four small awards can give zero where one sum would give two. | [`xpService.ts L114`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/xpService.ts#L114) | Keeps | [report](../realm/ambushes/results/REPORT.md) |
| 17 | A critical craft rolls a first bonus, discards it and rolls again. The discarded draws still change the next item. | see report | Keeps | [report](../realm/smith/results/REPORT.md) |
| 18 | A combat step can choose a stamina potion twice when none is left. It charges five stamina and nothing is drunk. | see report | Keeps, as far as the comparison in the report shows | [report](../realm/ambushes/results/REPORT.md) |
| 19 | An upgrade that costs zero turns at a high enough level still destroys the sacrificed item. | see report | Keeps | [report](../realm/forge/results/REPORT.md) |
| 20 | A successful forge upgrade names Protection as the buff used. Only a failure spends it. | [`forge.ts L156–L172`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/crafting/forge.ts#L156-L172) | Keeps the spending rule | [report](../realm/tokens/results/REPORT.md) |
| 21 | A completed quest is paid after its deadline when the claim arrives before the daily reset has run. The claim does not check the expiry. | [`questService.ts L337–L353`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questService.ts#L337-L353) | **Changes.** Checks expiry before paying | [report](../realm/quests/results/REPORT.md) |
| 22 | Achievement tiers sort by tier number, or by threshold when there is none. The ten-gather goal has none and lands after the thousand-gather goal. | [`achievementChains.ts L29`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/utils/achievementChains.ts#L29) | Keeps | [report](../realm/badges/results/REPORT.md) |
| 23 | A legendary family reward can be claimed into a full backpack, which then shows 25 of 24. | see report | Keeps | [report](../realm/gifts/results/REPORT.md) |
| 24 | The server tells the sender's browser whether a letter was read. The list of sent mail does not show it. | [`friendMailService.ts L50`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/friendMailService.ts#L50), [`MailScreen.tsx L391`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/MailScreen.tsx#L391) | **Changes.** The sender's pages and forms never carry it | [report](../realm/mail/results/REPORT.md) |
| 25 | A player below the listed top 25 still gets a rank. A player with no bestiary entry is unranked on kills, one with an entry and zero kills is ranked. | see report | Keeps | [report](../realm/standings/results/REPORT.md) |
| 26 | Several calculations reject intervals longer than one year. An unused skill would in time block every action. | see report | **Adapts.** Older intervals are translated into the accepted range | [report](../realm/field/results/REPORT.md) |
| 27 | A refused gather on a decayed deposit can still delete its database row. | see report | **Changes.** A refused action changes nothing | [report](../realm/field/results/REPORT.md) |
| 28 | The schema allows several injury rows for one player, zone and species. | [`schema.prisma`](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma) | **Adapts.** One injury per species | [report](../realm/wilds/results/REPORT.md) |

## Found in the earlier engine studies

These rules belong to areas that the playable game does not include yet, or to service code it replaced. The studies kept the observed behaviour in their checked rules.

| # | Behaviour of the original | Evidence |
|---:|---|---|
| 29 | A read one millisecond in the future can yield −2 turns for a paying account. | [report](../accrual/results/REPORT.md) |
| 30 | A change of account tier can make a refund reduce the stored turns. | [report](../bank/results/REPORT.md) |
| 31 | Rounding can charge 16 turns for a 15-turn rest. | [report](../resources/results/REPORT.md) |
| 32 | The wheel stores a bet of 12.9 and reads it as 12. A refused bet can settle the previous round. | [report](../roulette/results/REPORT.md) |
| 33 | After an unavailable potion, Heal Ally can heal its own caster and apply the resource change twice. | [report](../support/results/REPORT.md) |
| 34 | A fighter can pay for an action that never executes. | [report](../duel/results/REPORT.md) |

The [root index](../README.md) lists one such observation for every engine study.
