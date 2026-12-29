# HTTP and upgraded connections

One thread owns Door and calls look regularly. Other threads may answer through Bell.
A ticket identifies one request even when a slot is reused. At most one request per
connection belongs to the application. A reply can yield the next pipelined request.
Consume those as well as the requests returned by look. A stale answer is ignored.

HTTP polling replies, including preflight and application errors, carry `cache-control: no-store`.
Bare framing errors omit it.

## Ingress

The listener and all sockets are nonblocking. One epoll batch takes at most 256 events.
Accept at most 64 peers per listener event. On an `accept` error other than `Interrupted` or `WouldBlock`,
try to pause the listener until the next sweep. A read takes up to 16 KiB and a write up to 64 KiB. The defaults are
4,096 clients (`Limits::clients`, set by `CONNECTIONS`), 75 seconds of idle time, 10 seconds for a whole request and for each part
of an answer that the client takes, and two minutes for a whole answer.
A busy pipeline queues its fourth reply and yields to `epoll` before writing it. The combined length
of buffered responses, partial bodies and unfinished live messages (`Door::hold`) above each
connection's first 16 KiB is limited to 128 MiB. Beyond that the connection that holds most
is dropped, whoever came last. This excludes allocator overhead, read and
head buffers, dispatched work, events handed to the caller and the kernel's queues.
Fragmentation and the interim 100 response do not renew the request deadline.
Deadlines are checked every half second while look runs. The application owns the deadline
for a dispatched request, including a long poll. shut stops admission and marks replies final.

When full, `Door` evicts the connection whose idle period, unfinished request or drain began earliest.
Later request fragments do not reset that time. Streams and connections waiting for or sending a reply
keep their places. If none can leave, `Door` refuses the new peer.
The stream limit is seven eighths of the places, rounded up. The per-address limit counts streams too
(`Limits::address`, set by `PER_ADDRESS`, default 256). A connection has no address before its
first complete request head. It counts for the address that the request limits see in the latest
head. Only a connection joining an address needs a new place. If the address is full, that
connection gets 429 RATE_LIMITED and ends, holding no address place while it drains.
Door::shut closes the listener and every connection that has nothing to wait for. Streams stay until
close, so that the live part can say goodbye. Door::under_way tells whether a request is still coming in
or waits for its answer.
Door::on_leave reports a reset or end of input while a reply is due. It also fires for a
retired ticket or failed socket watch.
The first such event takes the callback. A reply or upgrade releases it. A half-closed peer can still receive its reply.
A ticket keeps the address of its request, so Door::limit counts also for somebody who has left.

See [onlinewords](../words/CONTRACT.md) for framing. A framing error gets a final HTTP
status with zero length. `Door` drains after framing errors and after early middleware replies to
requests with a positive body length, chunked encoding or an upgrade. A WebSocket offer that the application
refuses drains too. Write progress restarts the drain timer. A stall can cut the reply short. After the full
reply the door shuts down writes to avoid a TCP reset hiding it. The first sweep after a second of draining
closes the connection if the peer has not already closed it.
A well-framed JSON request over 102400 bytes gets the recorded 500. Polling has its own
1000000-byte limit and gets 413 above it. No body is reserved from an untrusted length.

## Middleware order

1. Read `CORS_ORIGINS`, falling back to `CORS_ORIGIN`. Hosted servers require a nonempty list.
   If neither is set, the lab allows HTTP on `localhost` and `127.0.0.1` at port 3002.
   Outside `NODE_ENV=production`, also accept HTTP and HTTPS browser origins on port 3002.
   The development rule accepts a host and port, not arbitrary URL syntax.
   `Door` rejects a denied origin before assigning a request ID or counting API requests.
   It sends `INTERNAL_ERROR`, or Engine.IO 400 with code 3 on `/socket.io/`, without CORS headers.
   If the connection needs a place at a full address, 429 replaces either error
   without reporting a 500. A 429 on OPTIONS includes the JSON error and its byte length.
   A successful OPTIONS ends with 204 and reflects the requested headers without max-age.
2. Accept only a UUID-shaped request ID, otherwise use system randomness. Preserve this ID
   in the answer and in errors generated here. An entropy failure stops admission.
3. Count /api/v1 and its children with the global policy except the original payment webhook
   and the trial-only `turns/spend` action. Hosts must set `TRUST_PROXY` to the number of **trusted proxies** (1 to 8).
   The lab defaults to one, as in the original. Each proxy appends its peer to `X-Forwarded-For`, on the same
   line or a new one. Take that many addresses from the right, or all if there are fewer, and use the leftmost.
   Fall back to the peer if it is not an address. Direct exposure of the server or of a later proxy and too high a
   number permit IP spoofing.
   Group IPv6 addresses by `/56`. Count each IPv4-mapped address (`::ffff:0:0/96`) as its IPv4 address
   regardless of spelling. The original uses the default key from `express-rate-limit`.
   Commit 36160c32 reports that the original counts a dotted tail such as `64:ff9b::10.9.8.7`
   as IPv4. Whether it groups a mapped address written in hex by `/56` is unverified. A proxy
   can send `::ffff:10.9.8.7`, which both rules as described count as IPv4.
   Door::set_clock sets the limiter clock in milliseconds for a deterministic replay.
4. When enabled, the Stripe POST has its own limit of 60 per minute and address before the body.
   For `application/json` the signature check uses the original bytes, including any byte
   order mark. Other media types supply no bytes. For other requests
   JSON must be an object or array when nonempty. Invalid input gives 500 INTERNAL_ERROR.
   Health reads skip JSON only for GET and HEAD on `/health`, `/health/live` and `/health/ready`
   without a trailing slash. For a missing or different media type the application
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
7. `Answer.headers` replaces matching headers regardless of case. With an explicit `Content-Type`,
   `Door` skips automatic `ETag` generation and conditional conversion to 304. NDJSON defaults to
   `Vary: Origin`. `Connection`, `Keep-Alive`, `Date`, `Content-Length`, `Transfer-Encoding` and the
   request ID stay with the door. A header with a broken name or value is left out.
8. `faults` holds up to 1,024 door failures between reads. Each gives the request ID if assigned
   and the cause of the 500 (origin, random, json, size or encoding). Read it after each look.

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
  responses. Keep `Vary` for the original compression middleware. Where `Door` parses JSON, it rejects
  compression and non-UTF-8 charsets. No cookies, payment processing, Redis or telemetry here.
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
  represents admission only. Build the application and door/probe:probe. In the closed box's
  run directory, put the probe at `./bin/door-probe` and run `python3 door.py ./online`.
