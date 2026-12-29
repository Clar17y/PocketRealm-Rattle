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
- Each authenticated socket belongs to its account, player and chat:world.
  Lookup asks the application for current zone and guild by player. Send back
  Membership with the exact socket and serial, or None on failure. At most
  one lookup runs per socket. Replies for stale serials and gone sockets are ignored.
  A switch changes only the zone, confirmed by that lookup. Refresh and send
  reconcile both. Casino membership requires an explicit join.
- Chat asks the application to rate check and save a validated message, or to
  confirm admin status and handle a pin command. The application supplies all
  IDs and persisted values. Return Direct errors or Publish after commit.
  For a zone or guild, check membership for each player ID from `Hub::players`.
  Each answer covers the player's sockets in the room at delivery, even new ones.
  `true` delivers the message. `false` removes those sockets. Unlisted players stay but get nothing.
  Boss announcements use chat. Expedition events go to the guild log.
  Publish `chat:pinned` with a null `id` to clear a pin.
- A successful refresh, confirmed zone switch or detach of a signed-in socket starts a one-second timer
  if none is running.
  When it expires, `chat:presence` reports world and zone socket counts.
  `take_online` returns the signed-in socket count and distinct players on its first call and after sign-in or detach.
  It includes a player until the last device leaves, even before a zone lookup succeeds.
  `Revoke` targets an account or player. It queues `session:revoked` then `41` and detaches in the same step.
  WebSockets close with code `1000`. The original calls `disconnectSockets(true)` without a code.
  Polling adds `1` before detach. Overflow discards the queue.
  Final polling data expires after 20 seconds.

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
supplied at the boundary. The separate bridge crate handles the door. No
database, origin checks, socket scheduling or persistence are proved here.
