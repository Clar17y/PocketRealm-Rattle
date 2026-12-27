# Talk to the other players of a private game

Port chat from the [history route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/chat.ts), the [chat service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/chatService.ts), the [socket handlers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/chatHandlers.ts), the [activity service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/chatActivityService.ts), the [system messages](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/systemMessageService.ts) and the [chat panel](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/ChatPanel.tsx) with its [state](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/hooks/useChat.ts) to the [private local game](../friends/CONTRACT.md). A signed-in member of a group of 2 to 64 can read and write in the channels open to them, see what others achieved, see how many are present and how much is unread. The townspeople talk about recent achievements too, also to a player without company. Nothing leaves the computer. Message texts are private: they never appear in logs, error replies or recorded evidence.

## Channels and who may use them

There are four kinds of channel, as in the original.

| Kind | Channel | May read and write |
|---|---|---|
| World | one | every member |
| Zone | one for each of the eleven zones | a member whose character is in that zone now |
| Guild | one for each guild | a member of that guild now |
| Casino | one | every member |

The check uses the character's zone and guild at the moment of the request, never what a form or address says. After travel the old zone's channel is closed to the traveller and the new one is open. After leaving a guild its channel is closed at once. Reading a closed channel is refused with `FORBIDDEN`, writing with `NOT_IN_CHANNEL`. A block between two friends hides nothing in chat, as in the original. Nobody has a guild until the guild area is part of the game, so until then every guild channel is closed. In the original one enters the casino channel by opening the casino page. Reading its history needs no visit there, and here writing needs none either.

## Sending

A message is checked in this order, and the first failing check decides:

1. The form must be the member's newest (see "Once only"). Otherwise `STALE_FORM`.
2. The channel must be open to the member. Otherwise `NOT_IN_CHANNEL`.
3. The text is trimmed like the web client and server do (ECMAScript white space at both ends). Then the control characters U+0000 to U+0008, U+000B, U+000C, U+000E to U+001F and U+007F to U+009F are removed. Tab, line feed and carriage return inside the text stay. Nothing else is trimmed again.
4. An empty result is refused with `EMPTY_MESSAGE`, more than 200 UTF-16 code units with `MESSAGE_TOO_LONG`. The original ignores both without any answer.
5. At most one message every 2,000 ms in World and every 1,000 ms in each other kind, counted per member and kind, not per zone or guild. Otherwise `RATE_LIMITED`, "Sending too fast, slow down." Only an accepted message starts a new wait.
6. The message is stored with the sender, the time and the cleaned text.

The original keeps the wait as a Redis key with an expiry. Redis drops a key only when its clock is past the expiry, so a message exactly 2,000 ms after the last one is still refused and one millisecond later is accepted. The pinned source does not state this boundary. It is recorded here as an assumption about Redis.

A refused message changes nothing, and the page shows the text again as typed. Every text is escaped on output.

## Once only

Each member has a count of accepted messages. Every send form carries it as its first hidden field `rev`. A form with the current count is new. A form with the count before, whose channel and text equal the member's last stored message, is the same form sent twice: it is answered as sent and stores nothing, changes no wait. Every other form is stale. The original has no such rule, because a socket event is not a form. A message is durable before the page says so. A stop before that leaves the file as it was.

## History

A channel shows its newest 50 messages, oldest first in the original. An activity message is shown for 48 hours (172,800,000 ms) and counts among the 50 only while shown. The five filters of the route are kept: all, players' messages, system messages, activity, and everything but activity. Messages have an order of arrival. The original orders by time alone and leaves equal times open.

The original never deletes a message, although no request can reach one again once enough newer ones exist. The local file keeps exactly what somebody can still see now or later: for each channel the newest 50 players' messages, the newest 50 system messages and the newest 50 activity messages that are not expired, and of all channels together the newest 200 activity messages that are not expired, because the townspeople look through that many. Everything else is dropped at the next change. So are the messages of a guild that no longer exists. This bounds the file by 77 channels (World, Casino, 11 zones, at most 64 guilds) of 150 messages and 200 more activities, that is 11,750 messages of at most 600 bytes of text.

The sender's name is the member's name. An equipped title is shown with its current tier or rainbow style at reading time, which is the original's rule for history. The original's tags for administrators and moderators exist only on a live message and vanish on reload. They are not shown.

## Activity and notices

The game itself writes two kinds of message with the sender "System".

**Activity** tells what a player achieved. The file holds the facts: the event, who, what by its number in the game's own lists, how rare, which craft, and the zone that the sentence names. The sentence is made when somebody reads it, in the original's [format](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/chatActivity.ts), cut to 200 code units. The original stores both.

| Event | Where | Condition | Sentence |
|---|---|---|---|
| Rare loot | actor's zone | a won fight or ambush drops a named item of at least Rare. The first item of the highest rarity is named | "*Actor* found a/an *Rarity* *item*." |
| Fine craft | actor's zone | a craft makes an item of at least Rare. The highest rarity of the batch is named | "*Actor* crafted a/an *Rarity* *item*." |
| Zone discovery | actor's zone | a new zone becomes known | "*Actor* discovered a passage to the *zone*." |
| Achievement | actor's zone | an achievement is unlocked | "*Actor* earned the achievement *title*." |
| Boss defeat | World, and the boss's zone | a world boss falls | "*Boss* in *zone* has been defeated. *Killer* dealt the final blow." In the zone without "in *zone*" |

The article is "an" before a, e, i, o, u in either case. For one actor and one kind of event at most one activity is written every 60,000 ms, with the same boundary as the send limit. Further ones in that time are dropped silently, so of several achievements unlocked together only the first is told. A boss defeat has no such wait. An activity is written after the action that caused it is durable, at most once. A stop between the two loses it, as the original's unawaited call can. The clock, the end of the message numbers or a wait can keep an activity out of the chat, but never undo the action.

In the pinned game data monsters drop only resources and consumables, which are always Common, so the first sentence never appears. Only the five crafts that make equipment roll a rarity, so refining, alchemy, tanning and weaving never cause the second. Level-ups are not announced anywhere in the original. Its type for server milestones is never written.

In World the activity is not part of the stream. The newest three that are not expired stand in a shelf below it and never count as unread. In a zone activity stands in the stream.

**Notices** are system messages of other parts of the game. A notice is cut to 200 code units. A cut inside a surrogate pair leaves U+FFFD, which is what the original's database returns. These are all that the original writes.

| Occasion | World | The zone |
|---|---|---|
| A boss appears by itself | "A boss has appeared in *zone*: *boss*!" | "A boss has appeared: *boss*! Sign up for the raid!" |
| A traveller finds a boss | "A boss has appeared in *zone*: *boss* Awakens!" | "*Boss* has awakened! Rally adventurers to defeat it." |
| A raid is wiped | "The raid against *boss* in *zone* has been wiped!" | "The raid against *boss* has been wiped! The boss is weakened..." |
| Any other round ends without a victory | | "Boss round *n*: *damage* damage dealt to *boss* (*percent*% HP remaining)" |
| A zone event starts by itself | "New event in *zone*: *title* — *description*" | "New event: *title* — *description*" |
| A traveller finds a zone event | "New event in *zone*: *title* — *description*" | |
| An event for the whole world starts | "World event: *title* — *description*" | |
| An event ends | "Event ended: *title* in *zone*", or "in the world" | "Event ended: *title*" |
| The weekly rankings close with at least one crown | "Weekly crowns awarded! *n* crowns earned this week." | |

This version writes all of them but the last. The area of the seasons writes that one through the same call, and its sentence is ready.

The zone events of a group come and go [by the clock](../worldevents/CONTRACT.md), and the game says so when its own clock notices. After a pause it says once what is different in the land: which events have ended and which new ones last. An event that came and went while the game was closed is not mentioned. An end is told only if it is later than the last change of the chat, so a restart does not repeat it. All notices of one moment are one change, in the original's order: ended events, boss rounds, a new boss, a new event. The events of a game for one player are told to nobody.

## The townspeople

The original's townspeople [react](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/chatActivity.ts) to recent activity when a player opens the page where they stand. The remark takes the place of their ordinary line for ten seconds. Each of these people remarks on the newest activity that concerns them and that they have not mentioned to this player before.

| Who | Where they stand | What concerns them |
|---|---|---|
| Kessa Ironweld (Millbrook), Dorren Ashforge (Thornwall) | the pages of refining, weaponsmithing and armorsmithing, and the forge | the player's own fine crafts of these three skills |
| Nella Sable, Sera Voss | leatherworking, tailoring, weaving, tanning | the player's own fine crafts of these four |
| Orin Facet, Maren Glint | jewelcrafting | the player's own fine jewelry |
| Vesper Tain, Callum Dross | alchemy | the player's own fine potions, which do not exist |
| Bram Holloway | the pack, in either town | the player's own rare loot, which does not exist |
| Captain Fen Darrow | the map, in Millbrook | every boss defeat and every discovery |
| Aldric Voss | the quest page, everywhere | every achievement |

Outside Thornwall the craft pages and the forge show Millbrook's people, also in the wilds. A person who stands on several pages remembers for each page apart. Sergeant Hale of Thornwall and everybody else never react. A boss defeat is two activities, so the captain mentions it twice.

They look at activity of the last 48 hours, newest first, and give up after 200, counting those already mentioned. A remark is used up when the page is opened, although the original keeps the speech bubble closed until a click. Here it stands open, and only while there is one, because the ordinary lines of the townspeople are not part of this version. The original stores what was mentioned in its database, in a request that only reads. Here a page read never writes, so the memory ends with the program. After a restart a remark of the last 48 hours can come once more.

The setting "NPC Dialogue" of the original turns the remarks off. It gets its control on the [settings page](../accounts/CONTRACT.md), which had left it out because it had no effect.

A game for one player has nobody to talk to, so it has no chat page and stores no chat. Its townspeople react to that character's own achievements since the program started. The original would remember them for 48 hours. Storing them would change every save with an achievement in it, for a remark that is lost otherwise.

## Pinned messages

One message can be pinned to the top of each channel. It shows its text and who pinned it, and everybody in the channel can fold it away. A new pin takes the place of the old one. Only an administrator may pin and unpin, and the original has the socket messages for it but no button on any page. A restart forgets all pins. The [host](../friends/CONTRACT.md) of a private game is its administrator, and the host's page belongs to the operations area. Chat offers it two calls, to pin and to unpin, and shows what is pinned. The host's page has no form for them yet, so nobody can pin a message. The original neither cleans nor limits the text of a pin and accepts any channel name. Here a pin follows the rules of a message and needs a channel that exists, and it is not shown in a closed channel.

Nobody in the original can mute or ban somebody in chat, delete a message or report one, not even an administrator. So nobody can here, and pins are all that the operations area gets from chat.

## Presence and unread marks

World shows how many members are signed in, a zone how many of them are in that zone, as "World (3)". Zero is not shown. The original counts sockets, so two browser tabs count twice. Here a member counts once.

Unread marks are, as in the original, not saved. A member's mark for a kind of channel is the newest message when they last looked at that kind, and at sign-in the newest message of all. Unread are the messages of the channel open to the member that arrived later, without activity in World. Travel sets the zone mark to the newest message. The original keeps the old zone's number after travel. The sum of all kinds stands beside the Chat link on every page, as "99+" above 99.

## Seeing new messages without a socket

The original pushes each message over a web socket. The local pages are made on the server and work without JavaScript, and their content policy allows no frames. So there are two views of a channel. The **watch** view has no text box and reloads itself every 5 seconds, so it cannot lose typed text. While it is open its member counts as present and stays signed in up to the 30 days that a session can last, as with an open tab in the original. The **write** view shows the same messages and the text box and never reloads itself. Its button "Check for new messages" sends the draft along and gets it back unchanged with the newest messages. Five seconds is longer than both send limits and costs at most 13 small requests a second with 64 watchers. The newest message stands on top, because a reloaded page starts at its top.

## Storage

Chat is one file `chat.save` in the group's folder, replaced as a whole by compare and swap. It holds the roster it belongs to, the retained messages, and for each member the count of sent messages, the time of the last accepted message of each kind and the time of the last activity of each event. So send limits and activity waits survive a restart. A group in which nobody and nothing has written yet has no file and needs no migration. A chat message changes no character file, so it needs no pending decision. The reader checks every range and relation: roster, order of numbers and times, channels that exist, kinds, senders, clean texts of legal length, facts that fit their event and name something that exists, the retention rule, counts and times not ahead of the record. Anything else is refused with `INVALID_SAVE`. Pins, unread marks and what the townspeople have mentioned are not in the file. Character saves have the reserved prefix PR37 for chat. This version stores nothing there.

## What stays out

- The ordinary lines of the townspeople: greetings, idle talk, remarks about buying and selling. No page of this edition has them.
- The dealer's lines in the casino channel, which the original's client invents and never stores.
- Sockets, the Redis adapter, access tokens of sockets and forced disconnects. A session ends as the local game ends sessions.

## Evidence

Prove the [formal rules](specs/Lib.antt) for every decision: access, the order of refusals, both waits at their boundaries, the repeated form, expiry, each filter, retention, unread counts and whom an activity concerns. Test limits, ties, the largest numbers and combinations. Run the pinned TypeScript for cleaning and length, send limits, storing, every history filter with expiry, access to history, loot choice, each activity sentence with both articles, the activity wait, the boss defeat, the reaction of each townsperson with its line, its memory and its limit of 200, pins and unpins, and every notice, with a stub for the database, Redis and the clock, and compare each answer with the local rules. Say which answers rest on the Redis assumption. Change each rule on purpose and show that the named clause refuses the change. In the running game let a private group talk over HTTP: both views, a draft kept through a check and through each refusal, a form sent twice, a stop before and after the write, limits across a restart, travel, a full channel, a damaged file, privacy between the channels, remarks of the townspeople in a group and in a game for one player, and texts that try to break the page. No evidence file holds a message text that a player wrote.

## Additions of 25 December 2026

**A clock that was set back.** Nothing said what happens when the newest change of the chat is later than the computer's clock. The chat must not keep a game from starting. So it opens, everybody can read it, and nothing in it expires in the meantime. It takes nothing new until the clock has caught up. A message is refused with `CLOCK_RANGE`, and the page gives its text back. What the game would tell in that time is left out.

**A closed channel has its own code.** The text above refuses to show a closed channel with `FORBIDDEN`. The arena uses this code for something else, and each code has one sentence. So chat answers `CHANNEL_CLOSED`. Nothing else changes.

**Two realms.** A season is a second realm with zones and guilds of its own. In the original World and Casino belong to both realms, each zone and each guild to one. The file has no mark for the realm. Each realm keeps a `chat.save` in its own folder, so the folder says whose zone or guild is meant. World and Casino are only in the file of the permanent realm, and a seasonal character reads and writes them there. A member with two characters appears as the one that is active now, as on the pages for friends and mail. The original stores the name with each message. The area of the seasons connects the two files. Until then there is one realm and one file.

## The ordinary lines of the townspeople, added on 25 December 2026

The text above leaves out what the townspeople say without a special reason. This section adds it. It replaces the first point under "What stays out" and the half sentence in "The townspeople" that says the same. Everything else above stays as it is.

Port the [lines](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/npcDialogue.ts), their [occasions](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/hooks/useNpcDialogue.ts), the [choice of the next line](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/npcLineRotation.ts), the [banner](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/common/NpcDialogueBanner.tsx) and the stranger after a [journey](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/Exploration.tsx).

### Who speaks where

| Who | Page | Answers when the player |
|---|---|---|
| the people of the nine crafts | the page of their craft | has made something |
| Kessa Ironweld, in Thornwall Dorren Ashforge | the forge | has tried an upgrade or a new roll |
| Bram Holloway | the pack, in a town | has sold something |
| Aldric Voss | the quest page | has exchanged a quest, or has taken a reward |
| Silas Vane | the casino, in a town | has won or lost |
| Vex | the trophy exchange | has traded |
| Captain Fen Darrow, in Thornwall Sergeant Hale | the map, in a town | |
| Rowan Delk | every wild place, where the gathering spots are listed | |
| Gavrik Stoneshoulder | the guild pages, once they exist | |
| a stranger | the report of a new journey, one time in twenty | |

As for the remarks above, Millbrook's people also stand on the craft pages and at the forge while the player is in the wilds. Each person has lines of their own for each page. Rowan has three sets, because the original has a page for each kind of gathering. Here one page lists all spots of a place. He talks about what was gathered last, and before that about the first resource of the place.

The original's dealer answers each time the wheel stops. He is pleased with a win. Otherwise he consoles whoever has lost any bet since opening the game, even after a round without them. Here he does so while a lost bet is among the player's last 50.

### What they say and when

There are five occasions: greeting, idle talk, two kinds of answer and farewell. The original changes the line with timers in the browser. A page without scripts shows the line that would stand there at the moment it is made.

A visit starts when a player opens a page where somebody stands. It ends when they open another page of the game, meet somebody else on the same page, or have not looked for two minutes. The first ten seconds belong to the greeting. Then comes idle talk with another line every 20 seconds, and one minute after the start the farewell. An answer is heard for ten seconds after the deed, then idle talk again. The latest of these moments decides. So an answer after the farewell leads back to idle talk, and a farewell can interrupt an answer. Within one moment the same line stands on the page however often it is loaded.

A new line is one of this person's lines for this occasion that the player has not heard yet, each with the same chance. Once all were heard, all can come again. The original draws with `Math.random`. Here the millisecond of the look decides, so a test with a fixed clock sees the same page twice. What a player has heard is forgotten when the program ends. In the original it is forgotten with the browser tab.

A remark about an achievement goes first, for ten seconds. It is only looked for when a visit starts, as in the original.

The original's speech bubble is closed until a click and then stays open for the tab. Here it stands open. The setting "NPC Dialogue" silences everybody but the stranger, because the original's stranger does not look at it. A game for one player has the same people.

### What nobody can hear in the original

The original has 35 sets with 1,228 lines. No page uses four of the sets: Maren Ashwick of the tavern, Lira Caravel, Rowan as a general guide and Vex as a travelling merchant. Other lines are for an occasion that never comes up on that person's page. Together these are 236 lines. 32 more are greetings that depend on the place where the player spent most turns. The original looks for words such as "deep-forest" in the number of that place. The number is random, so no word is ever found. All these lines stay out. The 992 lines of 31 sets and 17 people that a player can hear are complete and unchanged.

### Evidence for this section

Compare every line and every name with the pinned game. Run its hook with a small stand-in for React and a clock of its own, and compare the occasion at each moment, also around every limit and with several answers. Run its choice of lines with fixed numbers instead of `Math.random`. Prove the rules for the end of a visit, the occasion and the choice, change each on purpose and show which clause refuses it. In the running game visit each person alone and in a group, wait through a visit, trade with somebody who answers, travel, turn the setting off and restart.

## Returning to a conversation and coincident timers, 26 December 2026

The original's [reaction hook](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/hooks/useNpcActivityReaction.ts) remembers its last answer for each person and page, even when there was no remark. A return less than ten seconds after that request uses the same answer without asking again. A remark then shows for ten seconds from the return. At exactly ten seconds after the request the next visit asks again. Here the memory belongs to the player in that realm and ends with the program. A clock set back before the request clears its effect.

If a player acts exactly fifty seconds into a visit, the farewell and the return to idle talk fall at the same instant. The original sets the farewell timer first. Its banner picks a farewell before idle talk replaces it, so the next visit can no longer pick that farewell until the others have come up. On the first look across this boundary both choices use the draw of that look. Reloading does not repeat either choice.

## Guilds, seasons and weekly crowns, 27 December 2026

The text above was written before these areas were part of the game. It stays as it was agreed. Where a point here differs, it replaces that text.

- **Guilds.** The guild channel is open to the members of the guild, as the table at the top says. When a guild is disbanded, its messages and its pin go with it.
- **Weekly crowns.** The game writes the last notice of the table too. When a week brings at least one crown, World gets one notice with the number of crowns in both realms together. The crowns are saved first. If the game stops before the notice is saved, the notice is lost, as an activity can be, and no crown is.
- **Two files.** Each season keeps Zone and Guild in the `chat.save` of its own folder. World and Casino are in the file of the permanent realm for both realms, and so is what a season announces in World.
- **Gavrik Stoneshoulder** stands on every guild page.
