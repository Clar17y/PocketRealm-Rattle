# Socket.IO 4 for the website and the replay client

One Hub per process, one owner. Supply unique request tickets and independent,
unpredictable, never reused Engine.IO session and Socket.IO socket identifiers.
Pass elapsed and Unix milliseconds on every step. Elapsed time must advance
even in a replay with frozen game time. Call Tick while quiet. Consume effects
in order before the next input. Report lost streams and requests with Gone.

- `Stop` ends all sessions and prevents new ones. The website allows ten automatic retries.
  Replay disables them.
- handshake expects the raw query after the question mark. The HTTP layer
  owns origin policy, preflight, upgrade validation, content types and framing.
  It must wait long enough for a heartbeat on a held GET. Begin can reserve a
  split POST. The hub parses the whole batch first and handles it in one step.
  A later protocol error leaves issued effects intact.
- A direct WebSocket opens with no upgrades. A polling session allows one
  candidate for ten seconds. Only 2probe then 5 transfers the queue. Failure
  of a candidate leaves polling alive. No duplicate GET or POST reservation.
- 25 s to a ping, 20 s for its pong, 45 s for initial authentication.
  The JWT key and time are supplied by the application. The same HS256 token
  shapes as realm/jwt are accepted, including a refresh token. A refused
  connection has no rooms. After three authentication refusals on one session, even
  across an upgrade or in one batch, send the final refusal and close. A polling client
  has up to 20 seconds to collect the terminal packets and cannot send another CONNECT. The expiry delay is capped at 2147483647 ms.
- Each authenticated socket belongs to itself, its account, player and chat:world.
  Lookup asks the application for current zone and guild by player. Send back
  Membership with the exact socket and serial, or None on failure. At most
  one lookup runs per socket. Replies for stale serials and gone sockets are ignored.
  A switch changes only the zone, confirmed by that lookup. Refresh and send
  reconcile both. Casino membership requires an explicit join.
- Chat asks the application to rate check and save a validated message, or to
  confirm admin status and handle a pin command. The application supplies all
  IDs and persisted values. Return Direct errors or Publish after commit.
  `To` names the signed-in sockets in its rooms, or all of them without a room, but nobody in the rooms of `except`.
  Each socket gets an event once, however many of its rooms are named.
  For a zone or guild, check membership for each player ID from `Hub::players`. `Others` does that.
  Each answer covers the player's sockets in the room at delivery, even new ones.
  `true` delivers the message. `false` removes those sockets. Unlisted players stay but get nothing.
  Boss announcements use chat. Expedition events go to the guild log.
  Publish `chat:pinned` with a null `id` to clear a pin. The pin belongs to the `channelId` in its body.
- A successful refresh, confirmed zone switch or detach of a signed-in socket starts a one-second timer
  if none is running.
  When it expires, `chat:presence` reports world and zone socket counts. After `share` the hub only says `Presence`,
  also when it stops, and the caller tells the numbers.
  `take_online` returns the signed-in socket count and distinct players on its first call and after sign-in or detach.
  It includes a player until the last device leaves, even before a zone lookup succeeds.
  `Revoke` targets an account or player. It queues `session:revoked` then `41` and detaches in the same step.
  WebSockets close with code `1000`. The original calls `disconnectSockets(true)` without a code.
  Polling adds `1` before detach. Overflow discards the queue.
  Final polling data expires after 20 seconds.

- `Join`, `Leave` and `End` are orders of another server. They reach the casino, zones and guilds. Nobody leaves his own
  rooms or chat:world, and a socket is in one zone and one guild at most.
- `people`, `rooms`, `players` and `numbers` tell who is there now.

## Messages that wait, and other servers

`Others` holds every message for a zone or a guild until somebody has said who belongs there. The caller brings what was
saved (`own`), what Redis says (`heard`), and answers. It does the work that `step` returns, in the same order.
A server without a name is alone. Then `step` never asks for anything but the database, and nothing here is new.
After a step, `pending` says whether any locally submitted room message still needs the board kept open at shutdown.
With a name it follows [SHARED.md](../SHARED.md):

| Rule | How |
| --- | --- |
| Everybody hears a message once | What this server said itself comes back from Redis and is dropped. A foreign message is never passed on |
| The same order everywhere | A message goes to Redis in the same step in which the own people get it |
| Zone or guild, from here | One question number 5 to all servers, then one read for the people of all websites. Who has left is taken out of the room everywhere (number 3). Then the message names the sockets that may hear it. One question serves all that waited when it began |
| Nobody answers | 800 ms after the question the message goes to those who are known. The caller comes back every 200 ms, so it is a second at most. Without Redis there is no wait |
| Zone or guild, from an original | The own people are checked here again, because the original doesn't check anybody before messages of the system |
| Logout or a new password | `revocation` gives `session:revoked` to the room, then number 4 for the same room. If a worker sent the pair already, give the local `Revoke` directly to the hub |
| Pins | A pin where nobody is on other websites goes to the room `CHANNEL` without `chat:`. No socket is in it, so only servers that keep pins notice it. A pin, removal or post naming sockets waits behind earlier messages of the same channel, even if only the cache needs it |
| Online numbers | The own part and the parts of all others. After an original has told only its own part, everybody gets the sum. A changed part from another Rattle server also gets a correction if its sum disagrees. Repeating a part never triggers another correction. The own people get the sum without the extra fields |

An empty list of rooms means everybody. Whatever comes to one here is not sent at all.

Which servers are there: every server listens on a channel of its own for answers, and Redis lists them. `Others` reads this list after
each new connection, and every 30 seconds while somebody is online anywhere. Every server reports its own numbers when somebody comes,
goes or travels. So `Others` asks everybody for their people (number 5 for `chat:world`) and counts them again only

- after a new connection. Then it also reports its own numbers once more, because the last report may be lost.
- if the list is not the one of the last complete count. Every process has a new random name, so a restart changes the list too.
- if that count left a doubt: a server on the list has not answered, another one has, or two answers have no name.
- if numbers came from a server that was not asked in it. It can be gone before the next look.
- at the first look that is five minutes after the last complete count.

A server that is alone and has no other counts left asks nobody. Reports leave through other connections than the one
that listens, so a report can get lost while that one holds. Then a number can be wrong for five and a half minutes, and longer if an
answer is missing at the next count. The same can happen after two changes of a room that are no report:
a server takes somebody out of a room before a message, or a player with two windows travels in one and writes in the other, which moves
the second window to the new zone. The original reports neither.
An unchanged total needs no new broadcast. A server that has just started knows the people of an original
that is quiet, and one that was killed is forgotten. If an answer is missing or Redis is too slow, the old numbers stay and the
next look asks again. Without old numbers the answers that came count until then. If an answer is missing in three counts in a row, those
that came have to be enough, because somebody may listen and never answer. Then the next count comes only after five minutes, until one
is complete again. A count in which this server did not hear itself, or Redis named no listeners, says nothing and is not one of the three.
Our answers say whose they are (`uid`). An original's don't, and neither do those of our servers before this rule.
A single answer without a name belongs to the server that is left, and takes its name with its next report. Of two, as during
a deploy of the original, nobody knows which is which. So every look counts again until one is gone. Meanwhile a known server
that was asked and said nothing during the count keeps its name on an answer with the same world and zone counts. The report of
any other one that was asked replaces the nearest part without a name, which can be the wrong one until the next look. Whoever was
not asked gets a new part. The first count of a new server can be partial. Then a server whose answer was missing can take the
place of another one until the next count that is complete, usually 30 seconds later. The same can happen after three
incomplete counts. Then it lasts until the other one tells its numbers again or the next count is complete, five minutes later at the earliest.
An answer that is too long for the link ends the connection that listens. So if this connection breaks while a count is under way,
the next one waits until five minutes after it. A dead connection shows only after up to 35 seconds of silence. If a count begins in that time,
a report that got lost in it can leave a number wrong for about six and a half minutes. After a complete count a new connection counts again as soon as 30 seconds
have passed since then. If Redis gives no list after reconnection, we ask for the list again in two seconds.

Limits: 256 messages in one room, for 30 seconds while the database gives no answer. After a failure 250 ms until the next try.
64 other servers, 1,000 zones and a million people in the shared numbers of one server. A solo server counts every occupied zone.
One answer of ours names 10,000 connections and has
7 MiB at most, because a server like this one reads no more than 10,000 and 8 MiB. Whoever is missing in it misses the messages of
that place or guild from other websites, and is missing in a new count. The log gets one line when answers begin to be cut.
The caller keeps 16 MiB of what others have said, and takes 256 messages of it before it looks at its own people again.

Resource limits beyond the original are explicit. The caller bounds sessions.
At most 256 sessions can be without a player. One that was refused three times belongs to them until its last
poll. Only a closing polling session that had a player keeps its place in the hub outside this pool until the
last poll or its timeout. At admission, if this pool or the entire hub is full, end the oldest session without a
player among the addresses tied for the largest number of them. Use the address at opening through all polls and
upgrades. A fully signed-in hub cannot be displaced. The door limits new sessions per address separately. A player
has at most 8 sessions. The ninth disconnects the oldest with `41`. Focus or input can reconnect the website.
The limit including final polls is 16 per player. Among sessions awaiting a final poll,
the server drops the earliest opened.
Each player's sessions share 20 events of any kind per ten-second window.
The first event at least ten seconds after the window starts resets all counts.
The hub rejects excess events with `chat:error` (`RATE_LIMITED`) before dispatch.
Before sign-in the limit is 20 KiB per message or polling batch. After sign-in it is 1,000,000 bytes.
`Held` counts unfinished WebSocket bytes on the wire, including headers and masks.
A polling batch allows 128 packets. A WebSocket read allows 128 complete messages including control frames.
Each socket allows 16 membership checks including the active one. Tokens are limited to 16 KiB.
The 256-byte limit applies to `channelId` in `chat:send` and `zoneId` in `chat:switch-zone`.
The cache holds up to 256 pins, each at most 16 KiB as JSON.
An overflowing polling queue closes just its owner.
A full lookup queue drops new lookup requests. WebSocket output is handed off
immediately and the door bounds outstanding writes.

On the active transport, an unsolicited Engine.IO pong (`3`) or a numeric event name ends the session.
WebSocket control pongs are ignored. A missing WebSocket upgrade gives code `3` before the
`sid` check. An empty `sid` gives code `1`. Replay does not cover these cases.

The pure crate requires panic freedom on every production function. Only
heartbeat intervals and the polling byte admission predicate have functional
proof clauses. A successful proved build is needed to establish these claims.
Tests and recording comparisons check transitions with application answers
supplied at the boundary. `src/tests/together.rt` lets several hubs talk through a small Redis and a small database. The separate bridge crate handles the door. No
database, origin checks, socket scheduling or persistence are proved here.
