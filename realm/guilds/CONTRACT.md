# Found a guild and build it up together

Port the original [guild screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/GuildScreen.tsx) and its [routes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/guild.ts) to the private group game. A signed-in member can found or join a guild, share its duties, fund it through ordinary play, spend its treasury and feel its bonuses. Use the enrolled roster and the existing campaigns. Never invent guilds, members or progress. A game for one person has no guild screen.

The rules come from seven services: [guilds and experience](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildService.ts), [membership](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildMembershipService.ts), [tax](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildTaxService.ts), [upgrades and bonuses](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildUpgradeService.ts), [contracts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildContractService.ts), [projects](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildProjectService.ts) and [specialization](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildSpecializationService.ts). All amounts are in the [shared constants](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1088-L1527). Keep their order of checks. The first failed check names the refusal, and a refused action changes nothing.

## 1. Founding

A character of level 20 who has no guild pays 50,000 turns, free of tax, and becomes the leader of a new guild. Trim the name, tag and description. The name has 3 to 32 UTF-16 units, the tag 2 to 4 both as submitted and after trimming and capitalizing and the optional description at most 200. Check them in that order, then the level, an existing membership, the name and tag, and last the turns. A name equal to another guild's name, or a tag equal to another tag, is taken regardless of case. A name may equal another guild's tag.

A guild starts at level 1 without experience, renown or treasury. It accepts requests, asks for no minimum level and takes 5% tax. It has room for ten members and one more for every two levels. Its treasury holds 200,000 turns and 15,000 more per level. Level L needs `floor(100 × L^1.8)` experience for the next level, repeated while enough is left, without an upper level in the original. Experience from a guild expedition is only added. It raises the level with the guild's next other award.

## 2. Membership and roles

Anyone without a guild can search all guilds by part of a name or tag, highest level first, fifty to a page. Three recruitment modes exist: open, by request and closed. Joining an open guild checks an existing membership, the guild, level 10, the mode, the guild's minimum level and room. A request checks an existing membership, level 10, the guild, the mode, room, the minimum level and a pending request. A rejected or former applicant can ask again and keeps the first request date. Officers see pending requests, oldest first.

An answer needs a leader or officer and a pending request to that guild. Acceptance checks room, then whether the applicant has joined any guild since. In that case it closes the request and reports the refusal, the only refusal with an effect. It does not repeat the level or mode check. Every new member brings 50 guild experience. Joining or leaving does not touch requests to other guilds.

| Action | Who | Refused, in this order |
| --- | --- | --- |
| Leave | officer, member | no guild, being the recorded leader |
| Remove | leader, officer | oneself, own role, not in this guild, a leader, an officer removing an officer |
| Promote to officer | leader | own role, not in this guild, not a plain member |
| Demote to member | leader | own role, not in this guild, not an officer |
| Hand over leadership | leader | own role, not in this guild |
| Change settings | leader, officer | own role, other guild, tax above 20%, description above 200 |
| Disband | leader | own role, other guild |

After a handover the former leader is an officer. Disbanding removes the guild, its members, requests, log, contracts, projects and upgrades at once. Settings are the recruitment mode, a minimum level from 0 to 100, a whole tax rate from 0 to 20% and the description. The member list shows leader, members, officers in this order, each by joining date. Show names, levels, turns given and who is active. Each event adds a line to the guild's log, newest first, fifty to a page, for members only.

## 3. Treasury and tax

Tax is taken from turns a member spends, not from turns gained. With rate r it is `floor(turns × (r / 100))` in binary64. The treasury receives at most the room it has left. The member pays the whole tax even when the treasury is full. What the treasury receives counts as given by that member and marks the member active at that moment.

| Action | Charge at rate r |
| --- | --- |
| Explore | the chosen turns. Turns less tax are explored. The tutorial's explore keeps its full length |
| Gather | `floor(turns × (1 − r / 100))` limits the actions, then their cost is raised as below and taxed |
| Craft, upgrade or reroll gear, salvage, travel | the fixed cost c raised to `ceil(c / (1 − r / 100))`, tax on the raised cost |
| Rest, recover stamina or mana | healing from `floor(turns × (1 − r / 100))`, then the used turns raised and taxed |

Crafting shows the base cost per item and the total for the prefilled quantity. Gathering distinguishes the price of one action from the cost of several. Raise the combined cost once for the whole batch. While a running expedition or a manual site fight blocks work, neither crafting nor gathering appears ready.

Keep the rounding of binary64 even where it differs from exact arithmetic. A full rest of 4,050 turns at 6% costs 4,051. A free action pays nothing. Founding, project contributions, direct fights, repairs and recovery pay no tax. There is no separate donation to the treasury and no payout. It otherwise grows only through contracts, which may exceed its limit. A turn refund after an interrupted exploration or journey does not return tax.

## 4. Upgrades and how bonuses apply

A leader or officer buys one of five upgrades for two hours from the treasury. Check the kind, tier, role, guild, guild level, treasury, then that no upgrade of the same kind is running. Tiers open at guild levels 1, 10 and 25.

| Upgrade | Bonus per tier | Cost per tier |
| --- | --- | --- |
| XP Boost, Iron Skin | 5, 10, 15% skill experience or defence | 5,000, 10,000, 20,000 |
| Gathering Yield | 10, 20, 30% yield | 5,000, 10,000, 20,000 |
| Crafting Fortune, Warrior's Might | 5, 10, 15% critical crafts or damage | 8,000, 15,000, 25,000 |

Only a member who joined or paid tax into the treasury within the last 48 hours receives any bonus, including those of projects and specialization. An upgrade counts with a tenth of its value per active member, at most in full. Add the running upgrade, the best completed project and the specialization for each effect, in that order and in binary64.

- [Skill experience](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/xpService.ts) from fights, gathering, crafting and sites becomes `floor(xp × (1 + b))`. Guild and scroll bonus together stop at 50%. The skill's daily window counts the amount before the bonus. The character's share is taken from the raised amount.
- Damage becomes `round(x × (1 + b))` for both ends of the weapon range. Armour and magic defence do the same. Both apply to direct fights, travel ambushes and site fights. Exploration ambushes get the damage bonus only. World bosses, the arena and training get neither.
- Gathering multiplies the yield by `1 + b` before any champion factor. Crafted equipment adds `floor(b / 0.002)` luck. In both, b is the sum of guild and scroll bonus.
- Travel costs `max(1, round(cost × (1 − b)))` before tax. A single repair does the same without tax. Repairing all equipment at once gets no reduction.

## 5. Contracts

A week starts on Monday at 00:00 UTC. The first member who opens the week's contracts draws three of [eight kinds](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1229-L1238) with the [original shuffle](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/utils/dateHelpers.ts), from at least two categories. The guild's level of that moment sets the targets for levels to 10, to 25 and above. Each contract draws 500 to 2,000 experience, 5,000 to 15,000 treasury turns and 50 to 200 renown. Progress before the draw is lost, as in the original.

Count one per victory for Mob Slayer and Family Hunter, crafted items, crafted rare, epic and legendary items, gathering actions, explored turns, boss rounds joined and arena wins. Changing the automatic sign-up at a boss counts as joining once more, as in the original. Reaching the target completes a contract once, pays its treasury turns, renown and experience, and keeps the surplus in the count. Victories in fights and ambushes also give one guild experience each, each crafted item two and each finished boss round ten for every guild that took part. Site kills advance contracts only. Completed contracts of all weeks count for achievements.

A leader or officer can spend the 20-token [reroll](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/questShopService.ts#L423-L505) on a contract that is still open. It picks a kind that no open contract has, draws experience and treasury again, starts at zero with the current target and pays no renown. Each member can do this once a week. As in the original, a contract of last week stays open for this until somebody draws the new ones. Such a reroll costs its tokens and is the one of the new week, although the old contracts no longer count anything.

## 6. Projects

A guild works on one of [ten projects](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts#L1295-L1441) at a time. A leader or officer starts it without a cost. Check the project, role, guild, a running project, an earlier completion and the required projects. The Apothecary needs any one project of the first level, others all that they name.

Members give turns without tax, at most 50,000 each per project. The War Room also accepts turns from the treasury, from any member and without counting for that member. The page limits personal gifts to the remaining allowance, outstanding need and, for materials, the selected stock. An oversized edit shows the reduced amount for confirmation. Check these limits again on submission. For the resulting order, clip an amount to what the project still needs. Then refuse it whole if it exceeds the member's limit. Members give materials of the listed categories, at most 200 each per category and project, with the same clipping. Contributions do not mark a member active. When turns and every material are complete, the project ends, gives its experience and its lasting bonus. Of several completed projects with the same effect only the largest counts. The page shows the own contribution, not those of others.

## 7. Specialization

From guild level 10 the leader chooses Warfare, Industry or Discovery for free. A change costs 500,000 treasury turns, which tax alone can first fill at guild level 20. Check the path, role, guild and level, then an earlier choice. For a change check an existing choice, a different path and the treasury. Only the bonuses of the highest tier reached count, at guild levels 10, 25 and 40.

| Path | Tier 1 | Tier 2 | Tier 3 |
| --- | --- | --- | --- |
| Warfare | 5% experience, 5% damage | 10%, 10% | 15%, 15%, 5% defence |
| Industry | 5% critical crafts, 10% yield | 10%, 20%, 10% cheaper repair | 15%, 30%, 20% |
| Discovery | 10% cheaper travel, 15% yield | 20%, 30% | 30%, 50% |

## One decision, one file

Each campaign keeps its own file. One more file holds all guilds of the group: seats, requests, treasuries, logs. A hunt changes both the hunter and the guild, yet an action of one member replaces exactly one file. No second write can be missing after an interruption, and nothing can be paid or charged twice.

- What spends only guild property replaces the guild file: join, request, answer, leave, remove, roles, settings, disband, upgrades, the weekly draw, starting a project, funding from the treasury and specialization.
- What spends or earns something of the character replaces only that campaign: founding, taxed actions, victories, crafts, gathering, contributions and the reroll. The same commit adds a short entry with what the guild receives, its time and the next serial number of the group.
- The present guild is the guild file plus all entries with a higher serial, applied in serial order by the same verified function. The game keeps it in memory and rebuilds it at start. Every page, check and bonus reads this present state.
- The next guild decision stores this state and the last serial it contains. A campaign drops stored entries with its next own commit. Only when a campaign holds 32 entries that are not stored yet, the guild file is written once before the action. This changes nothing visible.
- A world boss round changes several campaigns and the boss file in one recoverable decision of its own. Each guild that took part receives its entry in the campaign of one of its participants. The decision keeps the serial numbers, so that finishing it after an interruption adds every entry once. The guild file is not written then. Guild expeditions follow the same rule. One such decision may enter several acts of one campaign, all of them or none.

The guild file never waits for a second write. The whole group folder holds at most one unfinished decision, and a start that finds two refuses.

Bonuses use the guild before the action. Inside one action the tax comes first, then victories, crafts and gathering, then explored turns. The guild file remembers the last serial of each member, and each campaign remembers the newest guild file it saw. At start all serials above the stored one must be distinct and without a gap, each entry must apply, and no file may be older than another one knows. Otherwise the game refuses to start and changes nothing. An older file that no other file contradicts cannot be recognized.

## Deliberate differences

- Drawing the week's contracts is a button, because opening a page never writes.
- Bonuses always follow the present state. The original can keep an expired bonus for 90 seconds and a former membership for five minutes. It can also lose guild experience or contract progress when two members act in the same instant. Here actions run one after another.
- Names compare in lower case without wildcards. Control characters are removed. Open contracts come before completed ones. Each group follows the contract key, even on the first viewing. Equal levels list the older guild first. A sent request stays visible to the applicant.
- A guild achievement earned through another member's action, or through one's own decision about guild property such as joining, is recorded with one's own next action. Such a decision writes only the guild file.
- The log keeps 500 lines per guild. Each new contract replacement names the member and both contract keys. Older lines without a member remain anonymous. Levels stop at 1,000. Sums stop at their storage limit.
- One seed supplies all contract draws and replacements for the whole group.

Leave out guild expeditions and their shop, which a separate area ports, guild chat, administration, push messages, seasons and guild rankings. The original has no invitations and no direct donations, so none are added. A leader who names himself as successor through a hand-made request becomes an officer and leaves the guild without a leader. No page offers this. Keep the result and record it as a finding.

## Evidence

Prove every decision, limit, rounding and state step as pure functions. Compare each slice with the pinned services on the same inputs and draws: every refusal and its order, all level thresholds up to the bound, tax and raised costs for every rate, all upgrade tiers with zero to twelve active members, every draw of the weekly selection, all projects with their requirements and each specialization tier. Replay long random histories of a whole group through the original services and the native state and compare every guild, seat, request and log line after each step. Show that storing at any point leaves the same present state.

In the running game exercise a private group over HTTP: founding with 49,999 and 50,000 turns, both ways of joining, all roles and refusals, tax with a nearly full treasury, a bonus that starts and ends, a contract completed by a hunt, a project completed by the last material, a paid respecialization, stale and repeated submissions, forged guild numbers, an interrupted commit of each file, damaged, missing and older files and a restart after each. Include deliberate faults, narrow screens and repeated cost measurements. Keep verified decisions distinct from fixtures and observations.

## Additions of 25 December 2026

The text above leaves out guild rankings, because the rankings belonged to another area when it was written. They are now ported here, and so is the picture of the guild screen. Everything else in that list stays out. The weekly and seasonal lists of guilds belong to the seasons.

- The rankings of a group get the original's three [lists of guilds](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.ts#L177-L181), named Guild Level, Renown and Member Count. They stand between Combat and Casino, as in the original.
- Every guild has a row in each list with its tag, name, level and score. The highest score comes first. Of guilds with the same score, the one with the higher number comes first, which was founded later. The original also sorts them backwards by their identifiers, but those are random. A page shows the first 25 rows and tells how many guilds are ranked. If there is no guild, it says that there are no rankings yet.
- All guilds are public in their group. Friendships and blocks between members change nothing in these lists. As in the original, a player has no place of their own in them, because they rank guilds. These pages therefore offer neither "View my rank" nor the filter for friends.
- Nothing about a list is stored. A page ranks the present guilds, including what the saves of members hold and the guild file does not have yet. The original renews its lists once they are 15 minutes old.
- All pages of the guild show the original's [picture of the guild screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/assets.ts#L71-L73).

Compare all three lists with the pinned refresh and the pinned reading of a list along the random histories of whole groups, and for up to 64 guilds around the limit of 25 rows. In the running game, read the lists before and after guilds are founded, joined, raised and closed, and after a restart.

The Arena and the fights by hand or with a template in encounter sites came into the game after these rules were written. The guilds take part in them as in the original.

- Arena Champion counts a fight that the defender wins. An attacker's win does not count, because the original's [challenge service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/challenge.ts#L257-L261) then fails before its [route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts#L119) can report the win. The quests of the Arena have [the same gap](../pvp/CONTRACT.md). A draw counts for nobody, and neither do friendly fights and scouting. An Arena fight brings a guild no experience. As before, it takes no tax and uses no guild bonus.
- The win is entered in the winner's campaign as part of the fight. After an interruption the fight and the progress of the contract are both there or both missing.
- A fight in a room by hand or with a template keeps the damage, defence and experience bonuses that the player had [at its start](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/encounterSiteCombatCore.ts#L710). They stay when an upgrade ends or the player leaves the guild before the last round. Its victories advance the contracts for kills like those of the older site fights and bring the guild no experience.

Let guilds on both sides win, lose and draw in the Arena, once with a campaign that has no more room for an act, and stop after every file. Fight in rooms by hand and with a template, leave the guild in between, and compare the reward with that of the same character without a guild.

## Additions of 26 December 2026

Forms that spend personal turns, materials or tokens carry the version of that character's campaign. A contribution names both the guild and the project. A replacement names the guild, the week on the board, the position, kind, target and all three rewards. It also names the shared position in the random numbers. If any guild of the group has drawn or replaced a contract since the page was opened, the unchanged offer is refused as `STALE_FORM` before payment. Check tokens and the weekly allowance first, then the role, then the contract. Progress alone does not invalidate the offer. An unknown material returns 404 and an unsuitable one returns 400. Reading the log, upgrades, contracts, projects or specialization without a guild returns 403.

If the new board opens at exactly Monday 00:00:00.000 UTC, the old board ends here. The original [expires old rows](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/guildContractService.ts#L105-L115) only after that instant. Opening at that precise millisecond leaves the old open kinds excluded from replacements there. Opening one millisecond later gives the same choice in both games.

A project can finish no earlier than its start, even if the clock moves back. Replay checks each new guild's name and tag against every guild already present. A launch debit must match a launch price and precede its launch notice. The retained replacements must fit the character's weekly and lifetime counts. Older purchases may already have passed into the guild file. The game checks the guilds before paying an interrupted letter.
