# Take a guild through a dungeon together

Port the original guild expeditions to the private local game. An officer spends guild treasury on an expedition. Members sign up with their own characters, fight timed rounds with their own combat templates through five to eight generated rooms, and win, wipe or are called back. Everyone who took part receives the same expedition tokens once, waits for the same lockout, and can spend tokens in the expedition shop. The clock moves the expedition on when nobody is online. A stopped server continues with the step that was due.

The rules come from the [expedition service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionService.ts), its [rounds](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionRoundService.ts), [transitions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionTransitionService.ts), [lockouts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionLockoutService.ts), [loot](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionLootService.ts) and [shop](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/expeditionShopService.ts), the [round resolver](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidRoundResolver.ts) with its [player](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidPlayerPhase.ts) and [enemy](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/raidMobPhase.ts) phases, the [room generator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/expedition/roomGenerator.ts) and the [themes and shop items](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/expeditionDefinitions.ts).

## What the proved kernels already cover

| Original function | Existing kernel | Covered for | Missing here |
| --- | --- | --- | --- |
| `generateExpeditionRooms` | `rooms::generate` | every tier, order of rooms and members, all draws | choice of theme, enemy data, the draws from one seed |
| `checkPhaseTransition` | `expedition::phase` | health up to 1,000,000, timed and instant rooms | nothing |
| `resolveAction`, `evaluateCondition` | `actions::{condition,choose}` | whole pools | pools with fractions, named effects |
| `resolveInteraction` | `actions::interact` | one attacker and one defender | nothing |
| `rollDamage`, `applyDefenceReduction`, critical hits | `damage::{mitigate_scaled,mitigate_scaled_with_bonuses}` | all character values | power as a decimal, effects on the attack |
| hit chance | `curves::chance` mode 2 | all scores | nothing |
| `resolvePlayerHeals`, lowest ally | `support::{lowest,heal}`, `healing::party` | threat that is not negative | healing that lowers health and threat |
| `applyDamageThreat`, `applyHealThreat`, `getTarget` | `threat::priority` | threat of zero or more | threat below zero, the stored taunt |
| party members and pools | `participants::party` | 32 members, whole pools | 64 members, fractions |
| `resolveRaidRound` | `raidround::round`, `raid` | 8 a side, health up to 1,000, single physical attacks | everything a real character brings |
| exploration roles and rewards | `roles`, `assignment` | sites only, another feature | not used |
| launch, sign-up, clocks, lockouts, attempts, tokens, shop | none | | all of it |

A kernel is reused where its limits admit real characters. Otherwise this area composes the smaller kernels and proves the rest itself. No existing kernel changes. Decisions, rooms, transitions and the shop are the crate `raids`. One combat round is the crate `raidfight`. This contract governs both.

## Launch, sign-up and lockouts

A launch is refused in this order: unknown tier, not in a guild, neither officer nor leader, an expedition of the guild already recruiting or running, the launcher's own weekly lockout for the tier, the guild's last expedition ended less than 18 hours ago, too little treasury, no theme for the tier. It then takes 50,000, 125,000 or 250,000 turns from the treasury, draws the theme, draws the rooms and recruits for ten minutes. The launcher is not signed up. The launcher's level is not checked by the server. All four themes belong to tier 1, so tiers 2 and 3 are always refused at the last step, after every other check. The kernel still generates and fights all three tiers.

Only the launcher's lockout matters for a launch. A member with a lockout may sign up, as in the original.

Sign-up is refused in this order: unknown expedition, not recruiting, another guild's, level below 10, 16 or 23, already signed up, recovering from a knockout, fewer than 300 turns. It costs 300 turns, which are never refunded. The member joins with full health, stamina and mana. There is no upper limit on the party and nobody can withdraw.

At the deadline an expedition with at least five members starts. With fewer it fails, gives no lockout, returns nothing and still begins the 18 hour pause. An officer may start early with one member or more. The first round follows after the interval of the first room.

A weekly lockout lasts seven days from the end of the expedition for its tier. It falls on everyone signed up when the expedition is completed, fails by its third wipe or is abandoned, even while recruiting. It has passed when the clock reaches it. The pause of 18 hours counts from every end, whatever the reason. Each officer sees the weekly wait or, once that expires, the guild pause, even for unavailable tiers.

A member of a running expedition cannot start a fight, exploration, gathering, crafting, forging, salvage, training, travel, a duel or a quest shop purchase. Recruiting does not lock. Equipment, templates, talents and potions may change at any time. Leaving the guild does not leave the expedition. Explain the lock in terms of the player's participation until the expedition ends.

## Rooms

Tier 1 has three trash rooms, one elite room and the final boss. Tier 2 adds a mini boss, tier 3 adds a second elite room, a mini boss and an event. The final boss always comes last. All other rooms are shuffled as in the original, and then every enemy is drawn room by room. Trash rooms hold 4 enemies in tier 1 and 5 above, elites and events 3 and 4, mini boss rooms the boss with 2 or 3 adds. A wipe generates new rooms of the same theme.

## One round

Rounds follow every 120 seconds, or 180 seconds against a mini boss or final boss. An officer may resolve the next round now. A party of up to 64 is resolved in sign-up order against up to 5 enemies and 8 summoned ones.

Everyone standing chooses an action from the active template, with the pools carried from the last round compared with the maxima taken at the start of the room. Equipment, attributes and guild bonuses are read once per room. Template, actions and potions are read every round. The maximum of stamina at sign-up counts the Evasion attribute. In the rooms it counts Evasion as one, because the original looks for a skill of that name there and finds none. An unaffordable action becomes Defend. A frightened or rooted member defends. Every action named in the template counts as unlocked, as in the original.

The order inside a round is fixed: taunts, stances, attacks member by member, the phase of the boss, heals, buffs, potions, actions that replace a refused potion, enemy actions in order, summoned enemies, the hazard of an event room, the cost of every action with regeneration, damage over time on enemies, damage over time on members, the end of taunts. Draws are taken in that order and only where the original takes them: hit, damage and critical for each enemy attacked, hit and damage for each member attacked, where most special attacks skip the hit, and for a summon one draw without effect and one for each enemy called.

- An attack hits its chosen enemy while that enemy stands, otherwise the enemy with the least health, the first of equals. Area attacks hit every living enemy.
- A hit needs a draw below the expedition curve, between one in five and nineteen in twenty. Critical hits start at one in twenty for half as much again.
- An enemy attacks a living member who taunts before all others, then the one with the most threat, the first of equals. A hit gives one threat per damage and a heal a half per health restored. A potion gives none, and neither does the damage of wounds. A taunt adds 500.
- Counter avoids physical attacks, Ward magical ones, Defend takes away 35 percent, and a channelled action takes half as much again.
- A heal without a living chosen ally goes to the one with the least health. Health above the snapshot's maximum falls to it, and the threat falls with it.
- One potion per member at most, then three rounds without another. A refused potion uses the other action of its condition if there is one, pays its cost and regenerates twice.
- Effects do not replace each other. Each copy counts and ends for itself. A wound hurts after the actions of the round, at least one point after armour.
- Execution Strike on a member marked for death and magic on a cursed one count three times, before armour.
- A summon calls one enemy of each of the theme's two kinds, while fewer than eight summoned ones are there. They act from the next round on.
- The boss turns to its second pattern at half its health and to its third at a quarter. In an instant room the original changes between the two every round below a quarter.

A round ends the room when no enemy stands, even if no member stands either. Otherwise it is a wipe when no member stands.

An instant room resolves up to 100 rounds at once before its first round. A later attempt explains why the option is gone for this room. Templates and potions are locked at the start. Taunts and fractions of stamina and mana carry between these rounds, while a timed round stores whole numbers and forgets the taunt. A room that is not cleared after 100 rounds counts as a wipe. The log of the attempt keeps only the rounds of its latest instant room and what follows, because the original replaces the earlier ones.

## Between rooms, wipes and the end

A cleared room pays every member the tokens of its kind, standing or not, and gives the guild 25 experience. The party then rests for five minutes: every member stands, regains a fifth of maximum health and three tenths of stamina and mana up to the maxima of the sign-up, and loses threat, the chosen enemy and effects. The chosen ally for healing stays.

A wipe ends the attempt. After the first and second the expedition recruits again for ten minutes with new rooms, and everybody must sign up and pay again. The third wipe ends it with lockouts. An officer may abandon at any time.

The last room completes the expedition. Every member receives once more the sum of the tokens of all rooms, the guild another 100 experience, and lockouts begin. A room resolved instantly adds a quarter of its tokens, rounded down.

The guild history keeps launches, starts, wipes and ends with the words of the original. Each attempt keeps the room it reached, its rounds and what every member contributed. Across attempts retain the latest 10,000 rounds by resolution time. Keep full logs for the newest rounds within 98,304 lines and always retain their outcomes. Label the count as rounds retained and show gaps even on the first page.

## Tokens and the shop

Trash rooms pay 5 tokens, elites and events 8, mini bosses 12 and the final boss 20, times 1, 2 or 4 for the tier. Tokens belong to the character and survive the guild.

The shop sells three sets of five epic soulbound pieces for 60 to 120 tokens. A purchase is refused in this order: unknown item, too few tokens, not in a town, no free inventory slot, no template for the item. It takes the tokens and gives one item with twice the durability of its template and the bonuses of the shop entry. For an unknown entry direct the buyer back to the expedition shop.

## Local adaptations

- The guild, its members, roles, treasury, experience, history and combat bonuses belong to the guild area. This area asks whether a member may start an expedition and reads the bonuses at the start of a room.
- One saved step contains a round and everything that follows from it. In the original a crash between the two leaves an expedition without a next step.
- Members fight in sign-up order. The original leaves the order to the database.
- The snapshot of a room lasts as long as the room. The original loses it after two hours.
- The original stores stamina and mana after a timed round in whole-number columns. The port drops the fraction there.
- Long effects from stacked poisons and old rounds are kept in a bounded form. The totals stay exact.
- No theme exists for tiers 2 and 3. The page says so before the launch, as the original's does.

## Findings that stay as they are

No enemy of an expedition has a drop table, so rooms give no items. No item template carries the name of a shop entry, so every purchase in the original ends at its last check. Recovery of a knocked out member is never possible, because rooms and wipes both end the knockout first. It is left out. The bestiary of expeditions counts under one name and reads under another. Set bonuses exist only as text. Several effects change nothing in a raid: attack buffs, weakening, reduced evasion, life leech, execution and armour piercing. Regeneration costs its mana and the action of the round and heals nobody, because a round of an expedition never carries out healing over time. The draw for a third summoned enemy never matters, because each kind comes once. A summoned enemy that still stands counts as killed in the summary of a round.

## Left out

Invitations by link, bots and administrator commands. The [notices](../operations/CONTRACT.md) of a launch and of the end belong to the host desk, and the [wiki](../wiki/CONTRACT.md) has a page about expeditions. Expeditions change no character experience, achievement or quest, in the original and here.

## Evidence

Run the original services with their database, clock and draws replaced, and compare every decision, refusal and transition, including equal clocks, one unit on either side of each limit, one to 64 members, all kinds of rooms and three wipes. Compare every generated layout for the same draws. Compare whole rounds of the original resolver with real equipment, attributes, talents, all 50 actions, all potions, all enemy patterns, all phases, summons, area attacks, stacked effects, falling health, event rooms and instant rooms, in state, contribution, potion use and the order of what happened. Expected values come only from the original.

Prove the decisions outside combat, the amounts of damage, healing, pools and bonuses, and the score of one possible target of an enemy against their rules. Prove that the first highest score in a list wins. Compare the order of the scores and the member who receives the attack with the original. Prove that a stopped clock pays nothing twice: the step after a start, a cleared room or a wipe is not due at the same moment, and the time to the next round is never zero. The other choices inside a round are compared only: conditions, whom a member hits, how threat grows, the end of a taunt, the strongest potion, cures and the order of it all. Change important rules on purpose and show that the named clause refuses each change. Keep what is proved, what was compared and what is assumed apart. The database's handling of fractions is an assumption until it is observed.

## Additions

**25 December 2026**

The guilds of the [guild contract](../guilds/CONTRACT.md) are part of the game now. These rules join the two areas:

- An expedition belongs to the guild that its launcher leads or serves as an officer at that moment. The treasury pays, and the guild's history shows launches, starts, wipes and ends.
- What a step gives to or takes from the guild is saved in the campaign of one member. This is the launcher, or later the first of the party who is still in the guild, or else the first member of the guild. If that save has no room for another entry, the guild's own file is written first, which changes nothing anybody sees.
- The bonus of a member at the start of a room is that of the guild this member is in at that moment. It is nothing for somebody without a guild.
- The 300 turns of a sign-up pay no guild tax, as in the original. An expedition makes nobody active for the 48 hours that a guild bonus asks for.
- Whoever left the guild fights on and is paid, but can no longer see the expedition. A standing participant can still choose an enemy or an ally to heal from a page kept open. These two orders check participation alone. A disbanded guild takes its expeditions with it, without tokens or lockouts.
- Both areas share their refusals. A launch without a guild is refused with status 400 as in the original, and an officer’s order from outside the expedition’s guild with 403. A sign-up for another guild’s expedition returns 403 here and 400 in the original.

Two gaps in the pages are closed:

- The page of the current expedition loads itself again while a next step has a set time: 30 seconds later as in the original, or one second after that step if this comes first. The page of a world boss does the same after 60 seconds, while somebody is signed up for the next round. Neither reloads for a member who can still sign up, because that would interrupt the choice. Ended fights, older rounds, histories and the shop stand still. The page needs no script and starts nothing by itself. An officer still presses for each fast round, because the original's switch for a round every ten seconds works only in a page that runs a script. An open page counts as a visit.
- A running expedition shows the original's picture of its theme, and another one in the room of the final boss. Every enemy shows its picture. The original has none for Spiderling, Frenzied Wolf, Bandit Grunt and Thorn Vine, so these four have only a name.

Check both page rules one unit on either side of each limit, for members who can sign up, have signed up and cannot, after a form, for ended fights and for older pages. Compare the names of the pictures with the original's own function for all 32 enemies and the eight places, and serve each of them.

**25 December 2026, with the Arena and site fights**

The [Arena](../pvp/CONTRACT.md) and the [fights in sites](../siteplay/CONTRACT.md) are part of the game now. This corrects what a running expedition refuses:

- Somebody with an open fight in a site of the same zone meets the lock of that fight first, as in the original. The rooms of that site stay open, also during an expedition.
- Without such a fight, a running expedition refuses every room of a site, at once and by hand. The original's server does not ask. Its page does, and for the whole guild as soon as an expedition recruits. Here the game refuses rooms to those who are on the running expedition and to nobody else.
- A challenge or a scouting is refused before any other reason except the site fight. A friendly spar is not refused.
- Of the token shop, only the Teleport Scroll and the Hearthstone are refused, as in the original. This replaces "a quest shop purchase" above.

**26 December 2026, full saves and orders that come late**

- An action that needs more than 64 KiB for a save is refused, also a launch and a sign-up. The file of a member of a party has room for two KiB more, which no action can use. They are for the steps of an expedition and for the world boss in the next point. All that these can add to a save together is less, so a full save stops neither a step nor the end, and an officer can always abandon. Compute the longest possible addition from the fields themselves and check it against the two KiB. Whoever comes back with a longer save can make it shorter step by step.
- The rounds at a world boss follow the same rule, because a member of a running expedition can fight there too. A defeat and a victory may use the two KiB, so a full save never stops the other fighters. Until now such a round waited for room. Every sign-up needs its 64 KiB again. If an automatic one doesn't fit, that member is left out of the next round. At most one defeat and one victory can follow a sign-up before the next one.
- What the guild gains from a step never uses the two KiB. It goes into the first save of the party, or else of the guild, that can be read at that moment and has a KiB free below the 64. If there is none, the step goes on, the guild gets nothing and the terminal says so.
- A step that cannot be saved is tried again a minute later. If the reason is a save of the party that cannot be read at that moment, the page names its owner and the terminal gives the reason. A clock that was set back is no cause any more, because a running game [keeps its latest time](../operations/CONTRACT.md).
- An officer’s order for an expedition must match its status, attempt, room and round. Forms to choose an enemy or an ally stay valid across rounds of the same room and attempt. To abandon a sign-up does not abandon the expedition that has started since.
- A member of a running expedition can sign up for a world boss and fight there. The original doesn't refuse it either.
- A new step of a combat template takes the name of an effect up to 64 bytes. The original takes any length, and then a few forms fill a whole save. Older saves keep their templates.

**26 December 2026, confirmations and recovery**

- A launch confirmation names the guild and its latest expedition. Changing guilds invalidates the confirmation even if neither guild has ever launched. A member of another guild gets `STALE_FORM` before any rule of the launch is asked, also for an unknown tier.
- The party keeps the 200 most recent finishes in launch order. When the history fills, the earliest finish goes first. A late recall still starts the full 18 hour pause.
- An interrupted launch or sign-up names the guild. On restart the game checks the original member, guild and eligibility at the time of the decision before writing any file. A conflict stops the start. Every current place requires a paid sign-up, and a stored theme must belong to its tier.
- An expedition purchase outside town returns 400 when the member has enough tokens.
- Each guild in a world boss round earns ten experience once. In sign-up order, the first fighter of that guild whose save can hold the entry carries it. The game uses the files from before the round even after a stop. If none can carry it, the round continues and the terminal reports the loss. A change to automatic sign-up is refused if its contract entry cannot be saved.
