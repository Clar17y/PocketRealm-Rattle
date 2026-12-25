# Talk to the other players of a private game

Port chat from the [history route](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/chat.ts), the [chat service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/chatService.ts), the [socket handlers](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/socket/chatHandlers.ts), the [activity service](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/chatActivityService.ts), the [system messages](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/systemMessageService.ts) and the [chat panel](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/ChatPanel.tsx) with its [state](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/hooks/useChat.ts) to the [private local game](../friends/CONTRACT.md). A signed-in member of a group of 2 to 64 can read and write in the channels open to them, see what others achieved, see how many are present and how much is unread. A game for one player has no chat. Nothing leaves the computer. Message texts are private: they never appear in logs, error replies or recorded evidence.

## Channels and who may use them

There are four kinds of channel, as in the original.

| Kind | Channel | May read and write |
|---|---|---|
| World | one | every member |
| Zone | one for each of the eleven zones | a member whose character is in that zone now |
| Guild | one for each guild | a member of that guild now |
| Casino | one | every member |

The check uses the character's zone and guild at the moment of the request, never what a form or address says. After travel the old zone's channel is closed to the traveller and the new one is open. After leaving a guild its channel is closed at once. Reading a closed channel is refused with `FORBIDDEN`, writing with `NOT_IN_CHANNEL`. A block between two friends hides nothing in chat, as in the original. The guild channel needs the guild area, the casino channel the casino area. Until they are part of the game only World and Zone are offered.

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

The original never deletes a message, although no request can reach one again once enough newer ones exist. The local file keeps exactly what some filter can still return now or later: for each channel the newest 50 players' messages, the newest 50 system messages and the newest 50 activity messages that are not expired. Everything else is dropped at the next change. So are the messages of a guild that no longer exists. This bounds the file by 77 channels (World, Casino, 11 zones, at most 64 guilds) of 150 messages of at most 600 bytes of text.

The sender's name is the member's name. An equipped title is shown as it is at reading time, which is the original's rule for history. The original's tags for administrators and moderators exist only on a live message and vanish on reload. They are not shown.

## Activity and notices

The game itself writes two kinds of message with the sender "System".

**Activity** tells what a player achieved. The sentence is the original's [format](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/shared/src/constants/chatActivity.ts), cut to 200 code units.

| Event | Where | Condition | Sentence |
|---|---|---|---|
| Rare loot | actor's zone | a won fight or ambush drops a named item of at least Rare. The first item of the highest rarity is named | "*Actor* found a/an *Rarity* *item*." |
| Fine craft | actor's zone | a crafted item of at least Rare | "*Actor* crafted a/an *Rarity* *item*." |
| Zone discovery | actor's zone | a new zone becomes known | "*Actor* discovered a passage to the *zone*." |
| Achievement | actor's zone | an achievement is unlocked | "*Actor* earned the achievement *title*." |
| Boss defeat | World, and the boss's zone | a world boss falls | "*Boss* in *zone* has been defeated. *Killer* dealt the final blow." In the zone without "in *zone*" |

The article is "an" before a, e, i, o, u in either case. For one actor and one kind of event at most one activity is written every 60,000 ms, with the same boundary as the send limit. Further ones in that time are dropped silently, so of several achievements unlocked together only the first is told. A boss defeat has no such wait. An activity is written after the action that caused it is durable, at most once. A stop between the two loses it, as the original's unawaited call can.

In World the activity is not part of the stream. The newest three that are not expired stand in a shelf below it and never count as unread. In a zone activity stands in the stream.

**Notices** are system messages of other parts of the game. The world bosses write the original's sentences when a boss appears, when a round ends, when a raid is wiped. Other areas pass a channel and a finished sentence. A notice is cut to 200 code units. A cut inside a surrogate pair leaves U+FFFD, which is what the original's database returns.

## Presence and unread marks

World shows how many members are signed in, a zone how many of them are in that zone, as "World (3)". Zero is not shown. The original counts sockets, so two browser tabs count twice. Here a member counts once.

Unread marks are, as in the original, not saved. A member's mark for a kind of channel is the newest message when they last looked at that kind, and at sign-in the newest message of all. Unread are the messages of the channel open to the member that arrived later, without activity in World. Travel sets the zone mark to the newest message. The original keeps the old zone's number after travel. The sum of all kinds stands beside the Chat link on every page, as "99+" above 99.

## Seeing new messages without a socket

The original pushes each message over a web socket. The local pages are made on the server and work without JavaScript, and their content policy allows no frames. So there are two views of a channel. The **watch** view has no text box and reloads itself every 5 seconds, so it cannot lose typed text. The **write** view shows the same messages and the text box and never reloads itself. Its button "Check for new messages" sends the draft along and gets it back unchanged with the newest messages. Five seconds is longer than both send limits and costs at most 13 small requests a second with 64 watchers. The newest message stands on top, because a reloaded page starts at its top.

## Storage

Chat is one file `chat.save` in the group's folder, replaced as a whole by compare and swap. It holds the roster it belongs to, the retained messages, and for each member the count of sent messages, the time of the last accepted message of each kind and the time of the last activity of each event. So send limits and activity waits survive a restart. A group that never chatted has no file and needs no migration. A chat message changes no character file, so it needs no pending decision. The reader checks every range and relation: roster, order of numbers and times, channels that exist, kinds, senders, clean texts of legal length, the retention rule, counts and times not ahead of the record. Anything else is refused with `INVALID_SAVE`. Character saves get the prefix PR37 only if a later version stores something per character. This version stores nothing there.

## What stays out

- Pinned messages. Only an administrator may pin, and the local game has no administrator. The original keeps pins in memory, loses them at restart, and neither cleans nor limits their text.
- The reactions of townspeople to recent activity. The local game has no dialogues with townspeople. The activity they would read is kept for 48 hours as in the original.
- The dealer's lines in the casino channel, which the original's client invents and never stores.
- Sockets, the Redis adapter, access tokens of sockets and forced disconnects. A session ends as the local game ends sessions.
- The sentences of world events and weekly crowns. Their areas write them through the notice interface.

## Evidence

Prove the [formal rules](specs/Lib.antt) for every decision: access, the order of refusals, both waits at their boundaries, the repeated form, expiry, each filter, retention and unread counts. Test limits, ties, the largest numbers and combinations. Run the pinned TypeScript for cleaning and length, send limits, storing, every history filter with expiry, access to history, loot choice, each activity sentence with both articles, the activity wait and the boss defeat, with a stub for the database, Redis and the clock, and compare each answer with the local rules. Say which answers rest on the Redis assumption. Change each rule on purpose and show that the named clause refuses the change. In the running game let a private group talk over HTTP: both views, a draft kept through a check and through each refusal, a form sent twice, a stop before and after the write, limits across a restart, travel, a full channel, a damaged file, and texts that try to break the page. No evidence file holds a message text that a player wrote.
