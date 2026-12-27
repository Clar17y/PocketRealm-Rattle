# Challenge another member of your private group in the Arena

A signed-in member sees their rating and possible opponents, scouts one, pays turns for a fight and reads the result. Both sides fight with their saved rotations. The other member can be offline and finds the result and the replay later. Follow the original [routes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/pvp.ts), [challenge](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/challenge.ts), [ladder](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/ratings.ts), [scouting](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/scouting.ts), [history](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/history.ts), [alerts](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/notifications.ts) and [screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/screens/ArenaScreen.tsx). Extend the [private local game](../friends/CONTRACT.md) with its roster, sessions and campaigns. Never add invented opponents, remote accounts or a public ladder. The [formal rules](specs/Lib.antt) state the decisions below.

## Ratings and opponents

A member starts with rating 1,000 and an empty record, and can fight and be fought from character level 10. The bracket reaches down to 75 percent of the own rating, rounded down, or 100 points below it, whichever is lower, and never under zero. It reaches up to 125 percent, rounded up, or 100 points above, whichever is higher. Both ends belong to it.

List the other members from level 10 inside the bracket, highest rating first, without those the viewer attacked in the last six hours. While fewer than ten remain, widen both ends by 50 points, at most ten times. The ladder can therefore show an opponent whom a challenge then refuses. Keep this. Show rating, wins, losses, draws, win streak and best rating.

## Scouting

Scouting costs 100 turns. Check the active encounter site, the active expedition, recovery, the town, the target and the turns, in this order. The service checks no level, bracket, cooldown or own name. The screen offers scouting only for listed opponents and from level 10. Report the target's level, main-hand style, chest armour class, both power ratings, the number of rotation slots and how many normal actions attack, defend and support, and the target's largest stamina and mana. Count the default Light Attack as one offensive slot, including on old reports of an empty rotation. The target gets an unread notice and nothing else.

## Challenging

Refuse in this order and change nothing: active encounter site, active expedition, own name, recovering, no HP, outside a town, below level 10, six-hour cooldown, unknown target, target below level 10, target outside the bracket, too few turns.

A challenge costs 500 turns, or 250 as revenge. Revenge is open when the target attacked the challenger in the last seven days, whatever the result of that fight. The cooldown runs from one attacker to one defender and ends exactly six hours after the attack. Revenge does not lift it. The defender can strike back at once.

The attacker fights with current HP, stamina and mana. **The defender is a ghost.** It has full HP, stamina and mana and uses the active rotation, worn equipment, attributes, levels and unlocked actions saved at that moment. Nothing checks what the defender is doing. A member who is offline, recovering, without HP or busy elsewhere can be attacked and still fights at full strength. The stored HP, stamina, mana, turns, place and recovery of the defender never change.

## The fight

Use the [template engine](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/combat/templateCombatEngine.ts) with the [fighters](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvpCombatantBuilder.ts) of the original service, no potions and no guild bonus. One initiative roll for each side fixes the order for the whole fight, and the attacker wins ties. Resources recover from the second round. Both sides choose from the same state before either acts. A side pays immediately before its own action, and the second side pays even when the first has already won. A pinned side defends. An unknown, locked or unaffordable action becomes Defend. A potion never works. Its slot uses the other branch if that is affordable, and Defend otherwise. If the other branch is a potion too, the side pays for it and nothing happens.

Counter avoids every attack that does not declare magic damage. Ward avoids declared magic. A weapon attack with a magic weapon declares nothing, so Counter stops it although magic defence reduces it. Attacks on a channeling side deal half as much again, and Defend removes 35 percent after armour, never below one. Use the PvP hit curve, from 10 to 95 percent, with a natural one that misses and a natural twenty that hits. Keep the original order of draws, rounding, critical hits, life leech, refreshed effects, the limit of three buffs and the immunity after a pin.

A side that an attack brings to zero HP loses at once, before any effect ticks. Otherwise all effects tick in their stored order, and healing over time can bring a side back above zero within that order. Two sides at zero draw. So do two that stand after 100 rounds.

## Settling a challenge

Change both ratings by the [original formula](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/eloService.ts) with factor 32, in binary64, rounding halves up. Score a win 1, a draw one half and a loss 0. No rating falls below zero. The attacker's history shows the full loss even when the rating stopped at zero. A win lengthens the streak, a loss ends it and a draw keeps it. Record the best streak and best rating.

An attacker who ends without HP always escapes, also after a draw in which both fell. One draw decides between a clean escape with 15 percent of maximum HP, at least one, and a wounded escape with one HP. The Evasion attribute against the defender's level sets the chance. Otherwise keep the HP left by the fight. Keep the stamina and mana left, rounded down. No fight in the Arena knocks anyone out or gives or takes gold, experience or items.

Wear both sides' equipment by 0.03 for each damage entry, weapons for own damage and armour for the opponent's. Damage over time counts. Turns spent here do not count toward turn achievements.

Arena quests count wins and damage dealt, and the achievements count wins and the best streak. One original defect decides when. After an attacker's win against another player the [challenge service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/pvp/challenge.ts#L257-L261) increments a statistic that the [schema](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/database/prisma/schema.prisma) does not contain. The fight is already saved when that request fails, and the winner's achievement check and all quest progress of both sides are skipped. Keep that outcome. A draw or a successful defence gives quest progress, and a successful defence also checks the defender's achievements with all earlier wins. Show the result instead of the original error. Keep the choice in one rule, so that a later decision can change it in one place.

## History and alerts

Both sides see the fight in their history, newest first, ten on a page, with result, opponent, revenge mark, both styles, date and own change, and can open the replay. Nobody else can. The defender also gets an unread alert, at most the newest 50 on the page. Use the original words and states of the screen.

## Friendly spars

An accepted friend can be fought for 200 turns from the friends list, as in the [original service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/sparService.ts). Check the friendship, recovery, whether the friend has blocked the attacker, and the turns, in this order. Check the accepted request named on the form before reading the friend’s campaign. A replacement friendship needs a fresh form. There is no check of town, level, HP, bracket, site or expedition. The fight uses the attacker's current HP, stamina and mana and the friend's ghost. It changes nothing except the turns: no HP, stamina, mana, wear, rating, history, cooldown, quest or achievement. The friend receives the original system letter. After a draw it still says that the attacker lost. Keep this.

## Native adaptations

- Every member from level 10 is listed with the starting rating. The original creates a rating when a player first opens the Arena. Here reading a page writes nothing.
- Equal ratings follow the tie order of [Rankings](../standings/CONTRACT.md). The original leaves their order open. The Arena ignores blocks, as the original does.
- One time and one stream of random words serve a whole decision, in the original order of draws. The original reads its clock several times. Refuse a clock before the last change of the shared record, at the start with `INVALID_SAVE` and later with `CLOCK_RANGE`.
- Keep each member's newest 100 fights and 50 scouting notices. A fight remains while either side keeps it. All kept fights together may take 8,000,000 bytes, which only very long rotations can reach. Then forget the group's oldest fights first instead of refusing the next one. Cooldown and revenge use a separate table of last attacks and do not depend on these limits.
- Store the inputs of a fight instead of its log, and compute the replay again. Refuse a record whose replay does not give the stored result. These are the inputs: for each side the six attributes, the levels of the three weapon skills, the worn pieces that still work, a broken main hand, the talents and the steps of the active template. For the attacker also health, stamina and mana. For the fight its random word, both ratings, the revenge mark and the defender's level. Everything else comes from the rules of the game, so a later version must not change how a kept fight ends. A new effect on fights, such as a guild bonus or something from the token shop, needs an input of its own in a new version of the record. Older fights then count as having none.
- Marking alerts as read is a form and covers the fights that its page listed. The original marks everything when the tab opens. Scouting notices appear beside the alerts, because the original only sends them to push devices and has no page for them.
- Arena quests can join a character's quest board after the first Arena action or defence. The original offers them from level 10. An attack first deals the defender's board of the day, as an own action does, and its progress counts there. The original deals the board of a day when its owner opens the page. Until then progress goes to the board before it, which then expires. Here reading a page writes nothing, so the game cannot know whether the defender has seen the new board.
- An attack changes the defender's campaign. A form that the defender opened before it is refused as stale and changes nothing. If the defender's campaign would still exceed its limit after giving up its empty sites, refuse the attack with `TARGET_SAVE_FULL` and charge nothing. Keeping space free for this is left to a later version.
- The letter after a spar obeys the limit of 100 received letters at once. The last spar replay stays until it is dismissed or replaced. The Arena remembers the last system letter number even after dismissal. An older Arena with a spar requires at least the mailbox’s system marker. A pending spar accepts the mailbox immediately before or after delivery.

## Shared decision and recovery

A challenge changes the shared Arena record and two campaigns, one of them offline. Validate every new file and limit first. Then store one decision with the new record and the exact previous bytes of both campaigns, replace the attacker's campaign, then the defender's, then clear the decision. Do not report a result before that. After an interruption at any point, finish the same decision before any other action, with the same fight and without charging, wearing or counting twice. If a campaign holds neither its previous nor its new bytes, stop and overwrite nothing. A scouting changes one campaign and a spar one campaign and the shared mail in the same way.

Campaigns of members who never took part keep their old bytes. Keep each campaign at or below 65,536 bytes. Refuse damaged, incomplete, foreign or contradictory records before use. Do not expose the opponent's inventory, balances, saved rotation or the seed beyond what a scouting report or a replay shows.

## Additions of 25 December 2026

An audit of the original screens found four small gaps beside the Arena. They belong to this feature.

- **Titles.** The [ladder](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/app/game/screens/ArenaScreen.tsx#L403-L412) and the Arena's rankings show the active title of each member, as [Rankings](../standings/CONTRACT.md) already does. Whoever has none shows none. The original colours a title by its tier. Here it is plain text, as in Rankings.
- **Administrator mark.** The original puts a shield beside an opponent who is an administrator. Leave it out. The [host](../accounts/CONTRACT.md#roles) has no character, and the game must never derive the host from a member, so no opponent can carry the mark.
- **Picture.** The Arena begins with the picture that the original shows behind this screen. The page of a friendly spar is reached from the friends list and has none.
- **Profile of a friend.** The friends list opens the [profile](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/friends/FriendProfileModal.tsx) of an accepted friend with the name, whether the friend is online, the level, and what is worn. List head, neck, chest, gloves, belt, legs, boots, main hand, off hand, ring and charm, in this order, each with rarity and name or as empty. A broken piece still counts as worn. The [service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/friendService.ts#L299-L355) leaves out the backpack, so leave it out here. Offer a spar, a letter, removal and a block, with the same questions as in the list.
- **Age of a request.** Incoming and outgoing requests show when they were sent, in the [original words](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/format.ts#L56-L76): just now, then minutes, hours, days and, from the seventh day, weeks. Letters and sessions use the same words.

Only an accepted friend can open a profile. A member who does not exist, is no friend, has only asked, was only asked or is blocked gives the same refusal. Show nothing else about the friend: no condition, bonuses, stones, belongings, balances, place or number of a piece. Opening a profile changes no file.

## Additions with the rooms of encounter sites

The Arena is released together with the [rooms of encounter sites](../siteplay/CONTRACT.md).

- **Locks.** A member in the middle of a room can neither challenge nor scout, and hears that before any other reason. The lock of a guild's expedition comes second. A friendly fight asks for neither. The Arena is open only in towns and sites lie outside them, so today the first lock decides which reason is shown and not whether the challenge is refused.
- **An attack during a room.** Nothing protects a member in the middle of a room. The attack counts and wears equipment as always, and leaves the room with its rounds and potions as it was. A form for the next round that was opened before the attack is out of date. A campaign that needs space for the Arena may give up empty sites, but never the site of a room in progress.
- **Rankings.** The four boards of the [original](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.ts) join [Rankings](../standings/CONTRACT.md): PvP Rating, PvP Wins, Best Rating and Win Streak, which is the current streak. They come from the shared Arena record and list every member from level 10, as the ladder does. Order, visibility and windows are those of the other boards.
- **Shared files.** Every write of a file that the group shares names all other shared files, and is refused when one of them is no longer the file that this process read. A start counts the unfinished decisions of all of them and refuses more than one.

## Outside this increment

Administrator accounts, computer opponents, push messages, request limits and guild bonuses stay out. The contracts of the [guilds](../guilds/CONTRACT.md) and the [seasons](../seasons/CONTRACT.md) say what an Arena fight means for guild contracts, weekly crowns and seasons. Discord duels are not part of the game. They use the same fighters and engine with two ghosts and change no rating. A solo game has no Arena.

## Evidence

Run the original services and engine in isolation with the same players and draws. Compare bracket and ladder at rating zero, around 100-point and 25-percent limits and at each widening step, every reachable rating difference with all three results, all refusals alone and in combination, both ends of cooldown and revenge, escape on both sides of its limit, and complete fights with every action, condition, style, pin, buff limit, resource shortage, potion slot, double knockout and round limit. Reproduce the failing statistic with the original code and the original schema. Do not take an expected value from the native program.

Check the proofs, faults that each named rule must refuse and one preserving edit. Play challenge, revenge, defeat, defence, scouting and spar in a real private group over HTTP, with an offline defender, stale and repeated forms, a lost reply, an interruption at every file, damaged files and a restart. Show that a spar and a refused action leave all other files unchanged. Open a profile as a friend, after wearing something else, and as everybody who may not. Check narrow screens. State what is proved, what is only compared, and what was not tested.

## Titles, 27 December 2026

The text above stays as it was agreed. Only the part about colour under "Titles" no longer applies. [Rankings](../standings/CONTRACT.md) now show each title in the colour of its tier, as the original does, and so does the Arena.
