# HTTP and upgraded connections

One thread owns Door and calls look regularly. Other threads may answer through Bell.
A ticket identifies one request even when a slot is reused. At most one request per
connection belongs to the application. A reply can yield the next pipelined request.
Consume those as well as the requests returned by look. A stale answer is ignored.

All HTTP polling replies, including errors and preflight, carry `cache-control: no-store`.

## Ingress

The listener and all sockets are nonblocking. One epoll batch takes at most 256 events.
Accept at most 64 peers per listener event. On resource failure pause the listener until
the next sweep. A read takes up to 16 KiB and a write up to 64 KiB. The defaults are
4,096 clients (`Limits::clients`, set by `CONNECTIONS`), 75 seconds of idle time, 10 seconds for a whole request and for each part
of an answer that the client takes, and two minutes for a whole answer.
After four immediate replies a busy pipeline yields to epoll. The combined length
of buffered responses, partial bodies and unfinished live messages (Door::hold) above each
connection's first 16 KiB is limited to 128 MiB. Beyond that the connection that holds most
is dropped, whoever came last. This excludes allocator overhead, read and
head buffers, dispatched work, events handed to the caller and the kernel's queues.
Fragmentation and the interim 100 response do not renew the request deadline.
Deadlines are checked every half second while look runs. The application owns the deadline
for a dispatched request, including a long poll. shut stops admission and marks replies final.

When all places are taken, a new peer gets that of the connection which has been quiet
longest, also in the middle of a head or a body. A connection that waits for an answer, still
reads one or is a stream keeps its place. If all are like that, the new peer is refused.
At most seven eighths of the places become streams. The per-address limit counts streams too
(`Limits::address`, set by `PER_ADDRESS`, default 256). A connection has no address before its
first complete request head. It counts for the address that the request limits see in the latest
head. Only a connection joining an address needs a new place. If the address is full, that
connection gets 429 RATE_LIMITED and ends, holding no address place while it drains.
Door::shut closes the listener and every connection that has nothing to wait for. Streams stay until
close, so that the live part can say goodbye. Door::under_way tells whether a request is still coming in
or waits for its answer.
A ticket keeps the address of its request, so Door::limit counts also for somebody who has left.

See [onlinewords](../words/CONTRACT.md) for framing. A framing error gets a final HTTP
status with zero length. After an early refusal, half-close the writer and drain unread
input for at most a second to avoid a TCP reset hiding the response. No resynchronization.
A well-framed JSON request over 102400 bytes gets the recorded 500. Polling has its own
1000000-byte limit and gets 413 above it. No body is reserved from an untrusted length.

## Middleware order

1. Read CORS_ORIGINS, then CORS_ORIGIN, then the localhost and 127.0.0.1 HTTP origins on
   port 3002. Without NODE_ENV=production also accept HTTP and HTTPS browser origins on
   port 3002. The development rule accepts a host and port, not arbitrary URL syntax.
   A denied origin gets INTERNAL_ERROR before credentials, request ID or counters.
   On /socket.io/ it gets the Engine.IO 400 with code 3, without CORS headers.
   OPTIONS ends with 204 and reflects the requested headers without max-age.
2. Accept only a UUID-shaped request ID, otherwise use system randomness. Preserve this ID
   in the answer and in errors generated here. An entropy failure stops admission.
3. Count /api/v1 and its children with the global policy except the original payment webhook
   and the trial-only turns/spend action. TRUST_PROXY says how many **trusted proxies** there are in a row,
   by default one as in the original. Each appends its real peer to X-Forwarded-For, in the same line or in a
   new one. Take that many addresses from the right, or all if there are fewer, and use the leftmost of them.
   Fall back to the peer if it is not an address. Direct exposure of the server or of a later proxy and too high a
   number permit IP spoofing.
   Group IPv6 at /56, and count a mapped address (::ffff:0:0/96) as its IPv4 address in every way of writing. The original
   decides by the text. There each IPv6 address with an IPv4 address at its end counts as that one, such as 64:ff9b::10.9.8.7,
   and a mapped address in digits alone belongs to its /56. Proxies write ::ffff:10.9.8.7, which counts the same on both.
   Door::set_clock sets the limiter clock in milliseconds for a deterministic replay.
4. JSON must be an object or array when nonempty. Invalid input gives 500 INTERNAL_ERROR.
   The health reads precede JSON. For a missing or different media type the application
   must use an empty object, even though the raw bytes are available. Empty JSON bodies
   likewise mean an empty object. The syntax pass avoids building a second value tree.
5. Entry walks api::routes guards in order. At each Limit call
   door.limit(ticket, rule.name, rule.most, rule.seconds, rule.message) with the static
   route definition. Return any resulting Answer immediately via reply. A reached policy
   replaces the global headers even on a subsequent refusal. See [limits](../limits/CONTRACT.md).
6. Normal replies include Helmet headers, credentialed CORS, Vary, JSON UTF-8, the byte
   length and Express weak ETag. GET and HEAD compare If-None-Match unless no-cache.
   HEAD omits bytes. 304 omits bytes and entity type and length. The original success
   cache policies are applied to bestiary, zones, leaderboard and season reads.
   Answer.later adds Retry-After. A limiter refusal uses the flat RATE_LIMITED form.
   Successful support exports carry the NDJSON type, Vary Origin and no entity tag.
7. Answer.headers replace the door's headers of the same name, in any case of letters. An
   answer with its own content type has no entity tag and never becomes a 304. NDJSON gets
   Vary Origin only. Connection, Keep-Alive, Date, the length, Transfer-Encoding and the
   request ID stay with the door. A header with a broken name or value is left out.
8. faults gives the ID and the cause of each 500 that the door answers by itself: origin,
   random, json, size or encoding. Read it after each look.

## Live transport

Polling under /socket.io/ uses the raw body and Answer text. The application handles
the query, session and packets. A validated WebSocket offer sets Request.upgrade.
Refuse with reply or accept once with door.accept(ticket). The door writes the handshake.
Consume door.events() after each look and accept. Event::Bytes(ticket, bytes) can include
bytes received beside the HTTP head. Event::Closed(ticket) retires the stream.
Send framed bytes with door.send(ticket, bytes). It returns false for an obsolete ticket,
a closing stream or a failed send. Exceeding 256 KiB pending including the handshake
disconnects only this peer. door.close(ticket) drains queued bytes before disconnect.
No WebSocket frame decoding or heartbeat policy belongs here.

## Deliberate limits

- Plain HTTP behind a TLS proxy. No compression library is needed for the recorded identity
  responses. Keep Vary for the original compression middleware. Compressed JSON and non-UTF-8
  charsets are refused. No cookies, payment processing, Redis or telemetry here.
- Strict framing and finite timeouts take priority over accepting every input Node tolerates.
  Early refusals can end a connection. The application supplies complete bodies. A support
  export uses NDJSON and a length, without streaming.
- The bridge calls Door::opening after handshake validation, before inserting a new session.
  LIVE_OPENINGS sets the number per address per fixed one-second window (default 10, HTTP 429
  on excess). Time comes from the live monotonic clock, independently of the HTTP clock.
  Polls, posts and upgrades of an existing session spend nothing. The same proxy
  address and IPv6 grouping as HTTP limits apply (point 3 of the middleware order).
- WebSocket accept uses realm/sha::accept on the validated key. Express tags still use
  foreign SHA-1. That implementation and OS behaviour are outside the parser proofs.
  A JSON body with malformed UTF-8 fails in onlinewords and gets 500 here. The original
  middleware may instead substitute U+FFFD (package behaviour not verified). Socket scheduling, HTTP equivalence and headers are test claims.
- The trial compares headers in the limits and protocol suites and on cached reads and
  exports. It compares the full JSON error for middleware refusals. The probe uses the
  route table and assumes earlier guards passed for the limiters it exercises. Its 200
  represents admission only. Run trial/door.py after building the application and
  door/probe:probe in the closed box.
