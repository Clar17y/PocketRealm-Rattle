# Run a season, weekly crowns and a hall of fame in a private group

Port the season life cycle ([lifecycle](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonLifecycleService.ts), [bootstrap](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonBootstrapService.ts), [rewards](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonRewardService.ts), [merge](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonMergeService.ts), [guard](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/seasonGuard.ts), [public routes](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/seasons.ts), [joining and switching](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/authRouteService.ts)), weekly crowns ([awards](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crownService.ts), [collectors](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crownLeaderboardService.ts), [constants](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/gameConstants.ts)) and the weekly job ([job](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/jobs/weeklyLeaderboardJob.ts), [schedule](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/jobs/weeklyLeaderboardSchedule.ts), [weekly deltas](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/leaderboardService.ts)) to the private local game. Members of one group of 2 to 64 can race fresh characters through a season, keep what the original keeps when it ends, and win crowns every week in both realms.

## What a season is here

A season is a second realm, as in the original. Every member keeps the permanent character. While a season is active a member may create one fresh seasonal character and switch between the two. The seasonal realm has the same roster and its own characters, rankings, mail, fights and other shared state. The built-in world stands in for the content the original clones per season.

The host runs the life cycle through local operator actions. The original leaves every step to an administrator and never acts on the stored start and end times. They are shown only. The operator screens belong to another area. Each step is one function of this area.

## Life cycle

States are upcoming, active, ended and archived. While paused, refuse end and merge with `GAME_PAUSED` before taking a final snapshot or returning a character. Otherwise check in the order given and refuse with the first code that applies. A refused step changes nothing. The command line answers `SEASON_ARCHIVED` to end, evaluate and merge of an archived season before it asks the host to confirm.

- **Create.** Name of 1 to 64 characters, not only spaces, plus start and end time. Existing saves with a name of only spaces still open. The new season is upcoming and not prepared. Several upcoming seasons may exist.
- **Prepare** (bootstrap). `SEASON_NOT_UPCOMING` unless upcoming, then `SEASON_ALREADY_BOOTSTRAPPED` if prepared. Creates the empty seasonal realm.
- **Activate.** `SEASON_NOT_UPCOMING`, then `SEASON_NOT_BOOTSTRAPPED`, then `ACTIVE_SEASON_EXISTS` if another season is active. An ended season that still waits for its merge does not block a new one.
- **End.** `SEASON_NOT_ACTIVE` unless active. Cancels active world events of the seasonal realm in the same step. The seasonal rankings of this moment are stored as the final ones, including each guild's name, tag, level, renown and member count in founding order. Seasons ended in an older file have no recorded guild rankings to display. A boss fight that has begun is still fought to its end and pays its rewards to the frozen characters, as in the original, but no longer counts for the rankings.
- **Evaluate rewards.** `SEASON_NOT_ENDED` unless ended. May be repeated.
- **Merge.** `SEASON_NOT_ENDED` unless ended. The original answers this one refusal with an error that has no code. Archives the season only when every seasonal character has been merged.

## Joining, switching and the freeze

Joining needs a name of 3 to 32 letters, digits or underscores. Refuse with `NO_ACTIVE_SEASON`, then `SEASON_CHARACTER_EXISTS`, then `USERNAME_TAKEN` when another character of that season has the name. A name used in the permanent realm is free in a season. The new character starts exactly as a new permanent one does and becomes the member's active character.

Switching to a seasonal character whose season is not active is refused with `SEASON_CHARACTER_UNPLAYABLE`. Switching to the permanent character is always allowed.

Every action of a seasonal character that the original guards is refused with `SEASON_ENDED` once the season has ended, and with `SEASON_STATE_UNAVAILABLE` when the season is neither active nor ended. Reading stays possible, including estimates. Both individual and bulk loot claims remain available. Buying a guild reroll is frozen like other purchases. The permanent character is never frozen. The original keeps season states in a cache for up to 60 seconds. Here the stored state decides at once.

## Weekly crowns

A week starts on Monday 00:00 UTC. The job for a week runs once. It first computes the weekly gains, awards crowns for them, then takes the new starting snapshot of every category in the permanent realm and in each active season.

- **Gain.** A member has a gain in a category only with a row on the current board and a value in the snapshot. Gain is current minus snapshot. Fourteen skill boards, Character Level and Total Skill Level compare experience. All other boards compare the board score. So Character Level and Total XP always crown the same members. Gains below 1 do not count.
- **Winners.** Order by gain, largest first. Equal gains share a place. The next different gain takes the place after all members before it. Stop at place 4 and stop after five crowns in one category, also in the middle of a tie. Among equal gains the larger member key comes first, as on the boards. Places are gold, silver and bronze.
- **Categories.** The 25 crown categories and 7 groups of the original, in its order. A category whose area is not in the game yet has no rows and awards nothing.
- **Record.** A crown names member, category, realm, place and the Monday of the week before the run. A second crown for the same member, category, week and realm is never stored and never counted. No snapshot means no crowns. A snapshot older than 14 days is ignored.
- **Announcement.** When at least one crown was stored: "Weekly crowns awarded! N crowns earned this week."
- **Achievements.** Crowns count per group towards the 21 crown achievements of the original at 1, 3 and 10 crowns.

The original runs the job only between 00:00 and 00:02 UTC on a Monday and loses the week when the server is off. A local game is usually off then. Here the job runs at the first moment the game is running in a week whose job has not run, at start or from the job hook. The week number, the crowns and the new snapshot are stored in one write, so a week is paid once however often the game restarts. Missed weeks are not paid one by one. The one late run pays the gains since the last snapshot and names the week before the run, as the original does after one missed week.

The weekly view of a board shows the gains since the snapshot. Changing period keeps the selected realm and compatible category and returns to the top. Crown counts appear beside names on crown boards. Crown Collectors ranks characters by crowns, then gold, silver and bronze counts, then name in the original's dictionary order. It shows the three strongest groups by count, then group name. The page holds 25 rows and centres on the viewer on request, twelve rows before when both ends allow.

## Rewards and hall of fame

A reward tier names a category, a first and a last place and what it gives: a title text, achievements, items. Evaluation walks the tiers by category, then first place. It takes the final seasonal board positions of the tier, without shared places. It writes one hall of fame row per season, category and place with the character name and score, replacing an older row. It gives each named achievement and item to the member's permanent character unless that character already has it. Items arrive soulbound in storage. A member without a permanent character still gets the row.

Tiers need 1 ≤ first ≤ last. The original has no screen or route that creates a tier. Here the host adds tiers to an upcoming season.

## Merge

Merge handles one seasonal character after another, in roster order. For each one it stores an archive and changes the permanent character:

- Gold is added. A sum above 2,147,483,647 does not fit the original's column and fails the merge of this member.
- Experience of each skill is added when above zero and the level follows from the new total.
- Character experience is added when above zero. The level follows from the new total. Each level gained gives one attribute point. A level never falls.
- No character of this game holds more than 1,000,000,000 experience in one skill or as a character. A larger sum fails the merge of this member. The original has no such bound. Play cannot come near it in either game.
- Achievements the permanent character lacks are added with their date and claim state. For one both have, an earlier seasonal date replaces the date, and only then a claimed seasonal reward also marks it claimed.
- Crowns move to the permanent character and keep the realm they were won in.
- Bestiary kills are added per enemy and prefix, up to the same column limit as gold. The original also keeps the earlier date of a first meeting. This game stores none.
- Recipes the permanent character lacks are added.
- The starter off-hand, if the seasonal character still has it, goes to storage. Everything else found or made in the season is removed. In the original the off-hand is the one item of the permanent realm that every seasonal character has.
- Discovered zones do not cross. The original has code for it that never applies, because a seasonal character only meets the season's copies of the zones.
- Nothing else crosses: quests, tokens, talents, attributes, active effects, fight templates, statistics and casino history end with the season.

The archive keeps name, level, experience, attributes, skills, six statistics, fight templates, final board positions and the merge log. The member's active character becomes the permanent one. The seasonal character is gone afterwards.

A member without a permanent character, whose sum exceeds a limit, or whose merged character would not fit its file, is reported as an error and keeps both characters unchanged. The others are still merged. The season stays ended until a later run merges everyone. Then seasonal guilds are removed and the season is archived.

## Interruptions

All season records live in one file of the group, `seasons.save`. Life cycle steps, weekly runs, evaluation of the hall of fame and the archive rows change only this file, each in one write.

Merging one member changes two files. First the season file stores one pending decision: the member, the time, the complete previous bytes of the permanent character and the complete bytes of the frozen seasonal character. The merged character is a pure function of this decision. After a stop the game finishes the decision before anything else: if the permanent file still equals the previous bytes it is replaced, if it equals the merged bytes it is left, anything else stops with `SAVE_CONFLICT`. Then the season file gets the archive row and loses the decision in one write. The seasonal file is never written. It is ignored once the archive row exists. So a stop after any file loses nothing and adds nothing twice. Giving a reward achievement or item to a permanent character uses the same decision with one file.

At most one decision is pending in the whole folder. The season file is at most 2 × 65,536 bytes of decision plus its records: at most 16 seasons that are not archived, 64 archive rows and 64 hall of fame rows per category for each of the last 8 seasons, 5 crowns per category, realm and week for the last 520 weeks, one snapshot per realm.

## Outside this contract

No dates that start or end a season by themselves, no constant overrides or feature lists per season (the original stores and never reads them), no bots, no public pages for visitors without a seat in the group, no Redis keys, locks or caches, no 500-row scan limit (a group has at most 64 rows).

## Findings about the original, kept unless stated

1. No route creates reward tiers. Adapted: the host adds them.
2. Evaluation records earned rewards in the archive row, which does not exist before the merge. After the merge the season is archived and evaluation is refused. So no archive ever lists rewards. Kept. The hall of fame shows them.
3. The weekly job is lost when the server is off during two minutes of the week. Adapted as described.
4. A late run labels its crowns with the week before the run, not the week of the snapshot. Kept.
5. A tie can be cut: six equal best gains give five gold crowns and the sixth member nothing. Kept.
6. Character Level and Total XP crown the same gains. Kept.
7. Seasonal boards are refreshed only while the season is active, so the original's final boards can be up to 15 minutes old. Adapted: final at the moment of ending.
8. The merge of a season that has not ended fails with an error without a code, so its route answers 500. Adapted: `SEASON_NOT_ENDED`, as for the evaluation.
9. Gold and kills are 32-bit columns, experience is not. The merge adds experience in binary64 numbers, which round above 2^53. Only the administrator route that grants experience without a maximum can reach such a number. Adapted: refused above 1,000,000,000.
10. A season copies every recipe and every enemy. Drops and scrolls choose from both copies of a recipe in either realm, but only the original copy crosses, so about half of the recipes learned in a season are lost by chance. An advanced item from a chest is chosen the same way, and one of the original copy goes to storage. This game has one copy of each: all recipes cross and no found item does.
11. For the same reason the original's bestiary shows a merged enemy twice, once per copy. Here the kills are one number.
12. Zone discoveries never cross, see above. Kept.
13. Friends, blocks and letters belong to the account in the original, not to a character.

## Evidence

Run the pinned TypeScript for crown winners, the week and window arithmetic, the schedule, collector order with names in dictionary order, page windows, tier positions and the merge sums, and compare normal, limit and refused cases with the kernel. Prove every rule above that is a decision or a formula. Change each important rule once and show that a named clause refuses it. In the game: a group plays through create, prepare, activate, join, play, end, evaluate and merge over HTTP, with a stop after each file of a merge and of a weekly run, a restart in a later week, a missed month, repeated evaluation, a member without a permanent character, a full file, damaged and oversized season files, stale forms and a frozen character.

## Changes of 25 December 2026: the application part

The text above was agreed before the rules were connected to the game. It stays as it was. Where this section says something else, this section applies.

**Where a season lives.** The seasonal realm has a private folder of its own inside the folder of the group, with its own characters, fights, casino table and world events. A group can hold 64 seasons over its life. The original has no such bound.

**Friends and letters.** The seasonal realm has no mail of its own. Friends, blocks and letters belong to the member and not to a character, as in finding 13. Both characters see the same ones, and everyone appears with the character that is active now. In the original the active character pays the postage. Here a letter is one decision over files of the permanent realm, so the permanent character pays, and the page says so.

**Signing in.** A member always signs in with the name of the permanent character. Joining and switching end every session of the member and open a new one in the browser that asked, as in the original.

**The new character.** A seasonal character records achievements from its first moment. A permanent character that does not record them yet starts to when a season brings the first one. In the original every character always records them.

**Host steps.** Every step of the life cycle is one public function. Until the operator screens exist, the program also runs one step from the command line while the game is not running. Activate, end, evaluate and merge require confirmation with the number and name displayed, including the permanent destination for merge. Declining or closing input starts no operation.

**Reward tiers.** The host adds up to 50 tiers to an upcoming season, each with a title text of up to 64 characters and up to 8 achievements. Items are left out, because no list of reward items exists and nothing in the game could name one. The reward of an achievement that a tier gives still has to be claimed.

**The off-hand.** It goes to storage with its condition and its Forge upgrades. What Vex did to it stays behind.

**The archive.** The most recent merge comes first. It shows name, level, experience and final board positions. The folder of the season stays as it was at the merge and holds everything else: attributes, skills, statistics, fight templates. Whatever old fights of the seasonal character still pay after its merge does not cross.

**Interruptions.** This replaces the section of that name. There is no pending decision and no copy of a character in the season file. All season records live in `seasons.save`. A life cycle step, a weekly run and an evaluation each replace it once. Four steps also change other files. Each is a row of single-file writes in a fixed order, and what a write adds is recorded in the same file as the addition. So every step can be repeated from what the files say, and a repeated step adds nothing twice.

- *Prepare.* Create the folder and the birth file of every seat, then store that the season is prepared. A stop before the last write leaves the season not prepared. The next attempt continues with the folder that is there.
- *Join.* Store name, time and the active character, then replace the birth file of this seat by the new character. After a stop the game finishes the second write before anything else.
- *Crowns and rewards.* Store the crowns or the evaluation, then give each character its counts and achievements. A character that has them already is left alone. A character whose file is full or whose clock lies ahead gets them at a later attempt.
- *Merge.* For each member replace the permanent character by the merged one, which also records the number of the season. Then store the archive row, move the crowns and make the permanent character active, in one write. After a stop the game finds the number of the season in the permanent character and writes the row that is missing. The seasonal file is never written by a merge. An unsettled bet holds only that member out of the merge (`PAYMENT_WAITING`). A direct encounter counts for the kills board even at zero. Bit zero in the returned sighting mask marks a confirmed plain encounter and grants no variant access.

Every write compares the file with the bytes the game last saw. If anything else changed a file, the game stops with `SAVE_CONFLICT` and reads everything again at the next start.

The season file holds at most 64 seasons. Each has at most 64 seats, final scores and archive rows, 50 tiers and, until it is archived, one snapshot and the crown counts of every member. Crowns are counts per member, category and place, not one row per week.

**More findings about the original.**

14. A search for a player also finds characters that are not active, and a request to one of them reaches the account. Kept: the search looks at every name of a member and shows the active one.
15. An account may still have an unmerged character of an ended season and join the next one. Kept.

## Second change of 25 December 2026: visitors

The text above stays as it was. Where this section says something else, this section applies.

**Front page.** A browser without a session sees the front page of the original at the address of the group: the title with its picture, the sign-in form, the rankings of the group, the four features, five places, six creatures, what Champion time does and a last way in. `/rankings` shows the rankings alone, and below that address lie every board of the permanent realm and of the running season, the weekly gains, the Crown Collectors and the hall of fame. Total XP of the permanent realm comes first, as in the original. The direct public Weekly view also starts on Total XP. This replaces "no public pages for visitors without a seat in the group" above. It also completes the sentence of the [accounts contract](../accounts/CONTRACT.md) that says what works without a session. A solo game still starts at once and has no front page. The link to the wiki comes with the wiki.

**What visitors see.** Names, levels, titles, scores, weekly gains, crowns and past winners. They see no gold, items, letters, friends, blocks or who is online, and they have no friends filter, no place of their own and no window around it. Every other address answers as before. These pages only read the state of the game and write no file.

**What this gives away.** The name of a permanent character is also the sign-in name. In the original the public name is not enough to sign in, which takes the email address. Here a visitor reads what a guesser needs and can keep a member from signing in for a while, as the accounts contract describes. Open sessions and the codes from the host keep working. This matters once a group can be reached from outside this computer.

**Champion.** The original sells 30 days of Champion on this page. Nothing is for sale here. Champion time is a gift from the host, and the area with the host desk adds the way to give it. The page lists what Champion time does in this game. The original also promises a badge on the leaderboards, which its web pages never show, and more loot from chests, which its code gives for hidden caches only. Both are left out.

**Corrections.**

- Finding 14: the search shows the character whose name was found, with its own name and level, as the original does. It does not show the active one.
- End of a season: a boss fight that has begun goes on only until the first seasonal character of that season is merged. From then on nothing happens in that realm any more. In the original the merge deletes the character, so a later reward has nobody to go to.
- Crowns after a merge: the original stores the realm of each crown, but no page and no route reads it. A board counts all crowns of a character in its category. So merged crowns count for the permanent character there, and here the counts hold no realm.
- Weekly crowns: a group that has no season file yet takes its first weekly values after the game has run for five minutes. A short look into an older campaign leaves its folder as it was.

## Change of 26 December 2026: the Arena

The text above stays as it was. This section adds what the [Arena](../pvp/CONTRACT.md) means for a season. Rooms of sites belong to one character and need nothing here.

**An Arena of its own.** The seasonal realm has its own ratings, fights, scouting reports and alerts. They end with the season. The four Arena boards rank its characters and count for weekly crowns and for reward tiers, as in the original. A member without a character in this realm, or whose character has been merged, is no opponent and stands on no board. A challenge or a scouting of such a member is refused with `NOT_FOUND`.

**After the end.** Challenge and scouting are refused with `SEASON_ENDED`. Reading fights and alerts stays possible.

**Friendly fights** stay with the permanent characters, also when the friend plays a season at that moment. A seasonal character sees no link to them, and the address answers `NOT_FOUND`.

**Profile of a friend.** It shows the character that the friend plays now, as in the original.

16. *Finding.* The route for a friendly fight looks for a friendship with the number of the character. Friendships hold numbers of accounts, and a seasonal character never has the number of its account. So the original answers every such request with `NOT_FOUND` and still shows the button. Kept without the button.

## Change of 27 December 2026: rewards before the merge

The text above stays as it was.

A season that has been archived can give no more rewards. So if a season has reward tiers, `end` tells the host to run `evaluate` before `merge`. As long as nobody has evaluated them, the question before `merge` says that the rewards will be lost for good. The host can still merge. No step, file or order changes.
