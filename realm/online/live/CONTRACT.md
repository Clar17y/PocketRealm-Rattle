# Socket.IO 4 for the website and the replay client

One Hub per process, one owner. Supply unique request tickets and independent,
unpredictable, never reused Engine.IO session and Socket.IO socket identifiers.
Pass elapsed and Unix milliseconds on every step. Elapsed time must advance
even in a replay with frozen game time. Call Tick while quiet. Consume effects
in order before the next input. Report lost streams and requests with Gone.

- Stop ends all sessions and opens no other one. The clients come back by themselves.
- handshake expects the raw query after the question mark. The HTTP layer
  owns origin policy, preflight, upgrade validation, content types and framing.
  It must wait long enough for a heartbeat on a held GET. Begin can reserve a
  split POST. With complete requests each POST is processed atomically.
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
  The room of a zone or a guild needs members: ask Hub::players who listens there,
  look up only them, and say for each whether he still belongs to it. Whoever does not
  leaves the room. Somebody who came after the question gets nothing and stays. Without
  members nobody receives it. Boss and expedition events
  use chat. Publish chat:pinned with null id to clear a pin.
- Presence counts sockets and coalesces changes for one second. Separately, take_online
  returns the signed-in session count and distinct authenticated players on its first call and after a sign-in or detach.
  It includes a player until the last device leaves, even before a zone lookup succeeds.
  Revoke addresses
  an account or player. It detaches immediately, emits session:revoked before
  41, then closes. The WebSocket close after revocation carries code 1000. The original sends no code. Pending terminal polling data expires after 20 seconds.

Resource limits beyond the original are explicit. The caller bounds sessions.
At most 256 sessions can be without a player. One that was refused three times belongs to them until its last
poll. Only a closing polling session that had a player keeps its place in the hub outside this pool until the
last poll or its timeout. At admission, if this pool or the entire hub is full, end the oldest session without a
player among the addresses tied for the largest number of them. Use the address at opening through all polls and
upgrades. A fully signed-in hub cannot be displaced. The door limits new sessions per address separately. A player
has at most 8 sessions. The ninth ends the oldest with 41, after which the original's client does not come back
by itself. Together with those that wait for their last poll he has at most 16 places, and the oldest of the
waiting ones goes first. All sessions of a player together send at most 20 events within ten
seconds, whatever they are. The next ones get chat:error RATE_LIMITED here and the
application never sees them. The counts of all players begin again at the same time.
A message or batch before the sign-in has at most 20 KiB. Held tells the caller how
many bytes of an unfinished WebSocket message are kept here.
The limit is 1,000,000 bytes per message or polling batch, 128 packets per
polling batch or completed messages per WebSocket read, 16 waiting membership
checks per socket, 16 KiB tokens, 256-byte channel and zone IDs and 256 cached
pins of at most 16 KiB each. An overflowing polling queue closes just its owner.
A full lookup queue drops new lookup requests. WebSocket output is handed off
immediately and the door bounds outstanding writes.

Outside the website protocol, an unsolicited pong or numeric event name closes the session.
Empty sid gives code 1. A missing WebSocket upgrade gives code 3 before looking up the sid.
The original libraries may ignore the former packets, treat empty sid as absent and
check an unknown sid first (code 1). These package behaviours have not been measured here.

The pure crate requires panic freedom on every production function. Only
heartbeat intervals and the polling byte admission predicate have functional
proof clauses. A successful proved build is needed to establish these claims.
Tests and recording comparisons check transitions with application answers
supplied at the boundary. The separate bridge crate handles the door. No
database, origin checks, socket scheduling or persistence are proved here.
