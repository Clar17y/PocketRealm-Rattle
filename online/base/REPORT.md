# What a server can decide before it asks the game

A player sends a travel request with an empty JSON object (`{}`). The [original route][go] asks the player
to sign in first. For a signed-in player in an active season, it can report the missing destination.
The [request tests](../../realm/api/src/tests.rt) check both answers with the sender supplied.
The caller checks the season.

[go]: https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/zones.ts

These 8 libraries read requests, check credentials and write replies and live messages. The [online server](../server/REPORT.md) is built on them and has a report of its own. The proofs check the rules linked below under the language's resource assumptions. The [comparisons](../../realm/checks/) test whether those rules match examples from outside the libraries.

## What matched

| Library | Proved | Compared | Limits of the check |
| --- | --- | --- | --- |
| [JSON](../../realm/json/CONTRACT.md) | Reading, writing, termination and last matching name | 65,297 cases against Node and the stated input limits | The request code's ordering of numeric and repeated names is tested |
| [Requests](../../realm/api/CONTRACT.md) | No panics, refinement after type errors and a length condition for Discord codes | 278 routes, 7,191 recorded requests before exclusions and 2,265 generated cases | Routing, field checks, defaults and error order are tested |
| [Tokens](../../realm/jwt/CONTRACT.md) | Signed bytes, claims and expiry in both directions within the size limits | Node HMAC and JavaScript, 20,000 tokens issued, 140,006 checks and 20,000 UUIDs | UUID spelling is tested. Revocation belongs to the caller |
| [Passwords](../../realm/bcrypt/CONTRACT.md) | Hash and match against the specified algorithm | 1,506 cases for 303 passwords using system crypt | Embedded zeros use equivalent byte streams. The 1,042 starting words agree with an integer calculation whose real-number error bound is unproved |
| [Base64](../../realm/base64/CONTRACT.md) | Exact output and acceptance of canonical text for distinct alphabets | 1,026 encodings and round trips against Node with alphabet substitution | The comparison samples valid inputs |
| [Handshake](../../realm/sha/CONTRACT.md) | SHA-1 digest including padding | 1,286 digest and opening-key cases using Node crypto, a separate digest calculation and invalid keys | Key validation and the composed handshake reply are tested |
| [Frames](../../realm/frames/CONTRACT.md) | Masking a byte, length width and close codes | 1,732 cases against a separate reader that sees the whole buffer | Fragmentation, errors and wire bytes are tested |
| [Packets](../../realm/packets/CONTRACT.md) | Type marks, separator and appending a JSON body | 1,315 cases including 1,067 recorded deliveries | The recordings hold decoded events, so their text was rebuilt, read and written again. Event formatting, parsing and joining batches are tested. No session ran |

The [records](results/) show no differences among the cases checked. Of the recorded requests, 2,103
matched the exact refusal status and JSON. For 4,882 the check compared the route and input variant or
confirmed that no route matched. For 163 the answer depended on state. In 4 of these
the probe checked that a field error waited for the game to check the player's locks. Another 43
were handled before field checks. No later game answer was compared.

The [route table](../../realm/api/src/routes.rt) shares 134 field checks. The request library has
19 unit tests and 2 result clauses. One clause specifies when a type error suppresses a refinement.
The other requires eight bytes when the Discord code length check succeeds.
Node supplies the fixture's account role or bot identity. The probe matches the route before decoding
address fields and parses queries and ordinary JSON. The Stripe webhook bypasses JSON field parsing.
The [server](../../realm/online/app/src/entry.rt) checks credentials, raw signatures and timers separately.

The [schema reader](../../realm/checks/api_schemas.mjs) reads the pinned TypeScript as text.
The [generated cases](../../realm/checks/api_boundaries.mjs) check converted values, refusal status and code,
or the absence of a matching route. They cover 313 bounds, 383 field omissions,
30 field defaults and 2 object defaults.
The expected handlers and some rules are [listed by hand](../../realm/checks/api_routes.txt).

## Details that affect clients

The original [signs both kinds of token with the same key](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/auth.ts#L134-L149). Its [sign-in check](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/middleware/auth.ts#L81-L104) does not distinguish a refresh token from an access token. The [library test](../../realm/jwt/src/tests.rt) accepts both recorded kinds while valid. This says nothing about whether a session is still active.

The [original writes JSON through Express](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/app.ts). When equally short decimal spellings are equally near, Node chooses the one ending in an even digit. The [number writer](../../realm/json/src/lib.rt) makes that choice explicitly. The [JSON comparison](../../realm/checks/json_replay.mjs) covers 58,984 numbers, 1,182 texts, 5,003 reads and 128 object conversions. It rejects malformed UTF-8 and lone surrogate halves and applies the library's nesting limit.

## Where a client may see a difference

Paths are case-sensitive here. The request code treats `page[]` and `page` as different names. A support ticket's URL gets a simpler check than a browser gives it. The token reader requires the exact header and an expiry. JSON with more than 32 lists or objects inside of each other is refused, and so is half of a surrogate pair. Events require a text name. The original packages may accept mixed-case paths, single-item query lists, other signed headers, tokens without an expiry or numeric event names. They may replace malformed text or reject additional URL hosts.

We used the original's [recordings](../reference/README.md) and source files. We did not run `Zod`, `jsonwebtoken`,
`bcrypt` or `Socket.IO` from the original. HTTP error handling, unsolicited pongs, empty session IDs and transport
upgrades are outside these libraries. The packet comparison lists six event names it expects `socket.io-parser`
version `4.2.6` to refuse. Nothing here measures speed or proves constant time.

## Repeat the checks

Follow the [build instructions](../../README.md) on Linux with Python's `crypt` module and a system library that supports bcrypt. Run `bash scripts/verify-online.sh` at the repository root. It checks the pins, builds with proofs, runs tests and probes, compares the printed records byte for byte and tries [deliberate faults](controls.py) in temporary copies. API examples that pass the panic checks must fail the named unit tests.

The [record writer](record.py) turns plain success lines into JSON. Each token run draws fresh cases. A random edit can leave a token unchanged, so the record combines accepted and refused checks after the driver compares each answer. Run `python3 -B online/base/check.py` to check just the saved records and this report.
