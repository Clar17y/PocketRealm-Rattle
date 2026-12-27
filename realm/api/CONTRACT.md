# Checking a request

The source is the API and shared constants at 49b2bb4e. [ROUTES.md](ROUTES.md) lists the 246 operations.
The caller supplies a matched route, its decoded address, the parsed query and the JSON body.
An absent or ignored body is an empty object. The HTTP reader handles malformed JSON, scalar bodies and byte limits.
For repeated query keys supply one list of strings. Headers, token verification, seasons and counters belong to the caller.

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
The support schemas are strict. Other schemas ignore unknown fields.
Refusal::body writes message and code in that order and adds the request ID for middleware errors.
Chat and an out-of-range admin event template answer directly. Boss sign-up maps schema errors to its own 500.
Logout ignores invalid bodies. A successful check says nothing about permissions that depend on rows or game state.

## Requests outside website conventions

Paths are case-sensitive. Query keys are literal after decoding, so page[] is distinct from
page and may be ignored or refused by a strict schema. Support URLs use a limited syntax check,
not the full WHATWG host and file URL parser. The original packages may accept mixed-case paths
and single-element array parameters or reject additional hosts. These are unmeasured differences.
The door contract covers malformed UTF-8.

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
status and code. The original 1,573 cases cover 238 routes, 287 field omissions, 29 field defaults, two object defaults
and 187 bounds, including repeated uses of shared schemas. Logout uses the refresh schema with
safeParse, so a missing or invalid token disappears from its typed arguments.
Probe the inclusive endpoint and the next disallowed value, using a
step for multiples and adjacent binary64 values for decimal limits. For a zero-length array minimum no shorter
array exists, so use a non-array. A passing schema can still give a distinct catalog refusal.

Seven deliberate changes in one temporary build produced eleven differences and a failing comparison.
Each was detected separately in the output. None is in the working implementation.

| Temporary change | Case that failed |
| --- | --- |
| Swap the live and ready health handlers | Both route bindings, even though both inputs are Empty |
| Raise the treasury maximum by one | Amount 10000001 |
| Remove the grant quantity default of one, falling back to zero | Omitted quantity |
| Reduce the new password minimum from ten to nine | Nine characters |
| Make roulette betValue optional | Omitted betValue |
| Reduce the craft quantity maximum from 99999 to 99998 | Quantity 99999 |
| Raise the attachment size maximum by one | Nested sizeBytes 10000001 |

The proof build passed for the library, test and probe. Matching, guard checks, field parsing and refusal
construction cannot panic under the language's resource assumptions. The refinement predicate also has a
proof that a broken type suppresses a failed refinement. The proof does not establish that every route accepts
exactly the requests accepted by the original.

The recording comparison covered all 238 routes and 2,665 requests. All 966 early refusals matched exactly.
Another 1,602 passed the continuation or missing-route check. The comparison skipped 92 cases requiring
state and five handled before field validation. There were zero differences among the checked cases.

Registration, password changes and resets check length before looking up the lowercase value in the
[generated list](src/common.rt). Keep it in sync with the [accounts list](../accounts/src/common.rt).
The two files were byte-identical at verification. A test checks that accounts rejects all 838 entries as common.

The website adds eight signed-in operations to the original 238. The schema comparison reads the
inline unsubscribe expression and the Discord service schema at the pin. Push keys are checked
after the endpoint, in p256dh then auth order, and passed as two separate strings. The strict
Discord schema trims and uppercases its code before checking ASCII letters and digits. The proved
length guard requires eight bytes for acceptance. URL checks use the same subset as attachments.
