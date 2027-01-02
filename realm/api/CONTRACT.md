# Checking a request

The source is the API and shared constants at 49b2bb4e. [ROUTES.md](ROUTES.md) lists 291 operations, including the original 246.
Only later originals have two for scenes on the road, four for raids with companions and seven of the endless dungeon.
The caller supplies a matched route, its decoded address, the parsed query and the JSON body.
An absent or ignored body is an empty object. The HTTP reader handles malformed JSON, scalar bodies and byte limits.
For repeated query keys supply one list of strings. Headers, token verification, seasons and counters belong to the caller.
Sender::Admin stands for the role that the account has at the time of the request. For the administrator's routes the
original reads it from the database each time. A token keeps its old role until it expires, so its role alone is not enough.
Only the original's view of a boss fight trusts the role in the token. That route has no administrator guard in this table.

Call routes::check with the result of routes::find. The local guard checks run in table order.
On success retain the route and its owned [Input](src/input.rt) together. Several operations share a field set.
A failed field check ends the request, except on the nine routes with state_first in the table. There the original looks at
the state first. They get Input::Refused with the refusal, and their part gives it back unless the state refuses earlier.
Empty means no arguments. Id need not be a UUID unless the route checks it. Numeric values use binary64 as in the source.
Narrow them only after checking the range the rule can represent. For a nullable optional field, None means omitted,
Some(None) means explicitly cleared and Some(Some(value)) means present. No raw request needs to be parsed again.
Never log a checked request. It can contain credentials.

## Errors

Each parse collects issues in schema order. A wrong type or invalid enum stops the current field and suppresses
object refinements. A failed limit still allows the remaining limits and refinements. Nested objects track this separately.
Complete one parse before starting the next. For example an invalid shop item ID takes precedence over all body errors.
The support and Discord schemas reject unknown fields. Other schemas ignore them.
Refusal::body writes message and code in that order and adds the request ID for middleware errors.
Attributes that the original does not have pass both checks, and the part refuses them while the shared numbers don't offer them.
Chat and an out-of-range admin event template answer directly. Boss sign-up maps schema errors to its own 500.
Logout ignores invalid bodies. A successful check says nothing about permissions that depend on rows or game state.

A Limiter names the count, the time and the message. The original answers with status 429 and
`{"error": message, "code": "RATE_LIMITED"}`, which is not the form of Refusal::body. If its counters can't be reached, it
refuses registrations and lets the other limited requests of this table through. Both are up to the caller.

## Requests outside website conventions

Paths are case-sensitive. Query keys are literal after decoding, so page[] is distinct from
page and may be ignored or refused by a strict schema. Support URLs use a limited syntax check,
not the full WHATWG host and file URL parser. The original packages may accept mixed-case paths
and single-element array parameters or reject additional hosts. These are unmeasured differences.
The caller handles malformed UTF-8.

## Evidence

Run api_test and the probe comparison against online/reference/recordings. The comparison checks the route and guard
inventory, exact error status and serialized JSON, and the selected route and input variant on continuation.
It does not exercise the HTTP reader, stateful guards, transactions, or live messages.

The [route bindings](../checks/api_routes.txt) list the expected handler and input variant even for empty requests.
Each binding after the variant identifies an original schema by request location, source file and declaration name
(with Schema suffix implicit). No binding means no object schema. The [reader](../checks/api_schemas.mjs) reads
the TypeScript and shared constants directly with git show at the revision from inventory/pinned.mjs (49b2bb4e).
It handles the declaration forms at that pin without executing application code or importing Zod. Handler defaults,
refinements and catalog cases are explicit. A new pin requires checking those mappings again.

The [generated requests](../checks/api_boundaries.mjs) compare typed values after conversion and rejection
status and code. The 2,265 cases cover 278 routes, 383 field omissions, 30 field defaults, two object defaults
and 313 bounds, including repeated uses of shared schemas. Logout uses the refresh schema with
safeParse, so a missing or invalid token disappears from its typed arguments.
Probe the inclusive endpoint and the next disallowed value, using a
step for multiples and adjacent binary64 values for decimal limits. For a zero-length array minimum no shorter
array exists, so use a non-array. A passing schema can still give a distinct catalog refusal.

Matching, guard checks, field parsing and refusal
construction cannot panic under the language's resource assumptions. The refinement predicate also has a
proof that a broken type suppresses a failed refinement. The proof does not establish that every route accepts
exactly the requests accepted by the original.

See the [report](../../online/base/REPORT.md) for the recording counts and exclusions.

Registration, password changes and resets check length before looking up the lowercase value in the
[generated list](src/common.rt). Keep it in sync with the [accounts list](../accounts/src/common.rt).
The two files were byte-identical at verification. A test checks that accounts rejects all 838 entries as common.

The table also includes 32 additions for Discord and payments, two for the [scenes on the road](../online/ROADS.md) and four for the
[raids for one player](../online/COMPANIONS.md). The original got those six in January 2027.
They aren't at the pin, so the comparison leaves them out and api_test checks their fields. The 29 bot routes require Sender::Bot,
set only after checking the bot header. An administrator session alone fails that guard.
The probe models the fixture's current account role, including promotions and revocations.
It matches before decoding path parameters. Malformed parameters cannot hide an earlier guard failure.
It distinguishes deferred validation when player locks take precedence over an invalid Arena target.
The webhook body stays outside the field reader, even if the bytes are malformed JSON.
Signature verification belongs to the server.
Templates have two fields that only a later original has: their `reactions` and the `aim` of a step or a reaction. They belong to
the [announced attacks](../online/ANNOUNCED.md). The schemas at the pin ignore them, so no comparison sends them, and api_test checks them.
In a round of an encounter site the `action` can be any move of 1 to 64 characters, as in a later original. The schema at the
pin takes only `template`. On a database without the tables of the later original the game refuses all others with the message of
that schema.
Eight of the original routes belong to push messages, payments and Discord. The website
asks for them, so they are checked like the others. The schema comparison reads the
inline unsubscribe expression and the Discord service schema at the pin. Push keys are checked
after the endpoint, in p256dh then auth order, and passed as two separate strings. The strict
Discord schema trims and uppercases its code before checking ASCII letters and digits. The proved
length guard requires eight bytes for acceptance. URL checks use the same subset as attachments.
