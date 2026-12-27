# Chat in a private game

[Player guide](../README.md) · [Contract and sources](../CONTRACT.md) · [Rules](../src/lib.rt) · [Saved file](../../app/src/chat_store.rt) · [Pages](../../app/src/chat_page.rt)

## Results

The chat rules, dialogue and local save tests passed with proofs. The [comparison](chat_replay.json) with the pinned game passed, including ordinary dialogue. The full check repeated the comparison and all played games below with the released, proved program. The [report on the seasons](../../seasons/results/REPORT.md#measured-cost) describes the build. We did not time these pages.

The [fault checks](../../checks/controls.py) accepted a rewrite with the same meaning and refused all 50 deliberate faults for the expected clauses. The checker printed counterexamples for 43 of them. These checks cover the rules for access, sending, history, activity and dialogue. The file format and the pages have separate tests.

| Recorded check | Coverage |
|---|---|
| [Comparison](chat_replay.json) | 8,498 rows, 17 altered answers detected |
| Channels | 100 access checks, 811 sends, 777 history requests |
| Activity | 763 events, 582 requests for a reaction |
| Dialogue | 175 lists, 2,337 visits and reloads, 378 answers |
| [HTTP](chat_restart.json) | 3 channels outside a guild and 2 members who left a guild |
| Townspeople | 32 page visits alone and 32 in a group |
| Recovery | 2 interrupted sends, 1 interrupted disband, 5 damaged files refused |

## Findings in the original

The service cleans controls after trimming. A space exposed by cleaning remains. The server silently ignores an empty or overlong message. A block between friends does not filter chat. The exact expiry boundary relies on the Redis assumption in the contract.

The captain can mention a boss defeat twice because the activity has a World copy and a zone copy. The pinned creatures only drop common items, so the rare loot sentence has no source. The original looks for a zone name in a numeric identifier when choosing special greetings, which leaves those greetings unreachable.

The [weekly crown service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/crownService.ts#L149) checks for new achievements. Those checks can send a zone message alongside the World notice. [Season rewards](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonRewardService.ts#L76-L98) and [transfers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/seasonMergeService.ts#L206-L242) write achievements directly. Neither announces them. A delayed reward follows the same rule after a restart.

The [reaction hook](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/hooks/useNpcActivityReaction.ts) remembers even an empty response for ten seconds. A quick return can therefore repeat a remark or delay a new one. The [dialogue timers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/hooks/useNpcDialogue.ts) can also coincide. When an answer ends exactly one minute into a visit, the banner picks a farewell and immediately covers it with idle talk. The farewell still counts toward the rotation.

## Local differences

The write view keeps a draft through a refusal. The watch view reloads and shows the newest message first. A member counts once even with several open tabs. Pin state and the memory of a conversation end with the process. The dealer's invented chat lines stay out. These choices and the exact retention rules are in the contract.

A send replaces the chat file after checking the member and the other files of the group. The game announces a deed only after committing it. A stop between writes can lose an announcement. It cannot undo the deed. A disbanded guild loses access immediately and the next start finishes interrupted cleanup.

## How the campaigns check the files

The [chat campaign](../../checks/chat_restart.py) cuts off a send on either side of the file replacement. It retries the same revision after signing in again. It also interrupts disbanding between the guild decision and removal of the channel. At the exact World wait boundary, startup also spawns a boss. The campaign checks both notices before checking that the refused send leaves the files untouched. These tests simulate process failure. They do not cover power loss.

The [boss](../../checks/boss_restart.py), [event](../../checks/event_restart.py) and [season](../../checks/season_restart.py) campaigns include announcements in their expected directories. They [encode the expected chat file](../../checks/chat_records.py) from the forecast, including the order of simultaneous messages and the clocks for achievement remarks. A restart only announces work still left to do.

## Changes to earlier campaigns

The older records stay in their own areas. The [record checks](test_check.py) compare every field of the following records with those earlier versions.

- [World bosses](boss_restart.json) counts the changes that a member makes to a sign-up by hand and keeps the order of equal helpers after old entries are dropped. Only the digest of the saved files changes.
- [Arena](pvp_restart.json) refuses one more damaged save, a mailbox that is missing after a spar. The digest changes because the Arena record now holds the number of the letter that a spar sent.
- [Rankings](rank_restart.json) forecasts 30 more pages. They show the PvP Rating board, with which the rankings open, also for a member whom the leader has blocked. It detects two more altered pages, one with a title in the style of another tier and one with the name of another board. The saved files stay the same.
- [Zone events](event_restart.json) has one more interruption, after the notice of a discovered event.
- [Trophy exchange](vex_restart.json) includes the announcements from both boss fights and the two fight histories in the saved files. Only the digest of those files changes.

Three areas are measured again with this release and keep the same records as chat.

- [Settings](account_restart.json) also refuses a value of two for each new switch, so it has ten more replies than at its first release. The number of saves is the same.
- [Seasons](season_restart.json) also stops at the file replacements for weekly news. The digest includes the chat files in the permanent and seasonal folders.
- [Arrival](arrival_compare.json) covers the townspeople's remarks and the joined game's navigation, gathering and equipment pages in the digest of HTTP replies. The starting save and the original game's answers are those of the earlier releases.
