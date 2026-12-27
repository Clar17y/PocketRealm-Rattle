# Checking a request

The source is the API and shared constants at 49b2bb4e. [ROUTES.md](ROUTES.md) lists the 238 operations.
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

## Evidence

Run api_test and the probe comparison against online/reference/recordings. The comparison checks the route and guard
inventory, exact error status and serialized JSON, and whether every other parsed request continues to the rules.
It does not exercise the HTTP reader, stateful guards, transactions, or live messages.

The proof build passed for the library, test and probe. Matching, guard checks, field parsing and refusal
construction cannot panic under the language's resource assumptions. The refinement predicate also has a
proof that a broken type suppresses a failed refinement. The proof does not establish that every route accepts
exactly the requests accepted by the original.

The recording comparison covered all 238 routes and 2,661 requests. All 966 early refusals matched exactly.
Another 1,598 passed the continuation or missing-route check. The comparison skipped 92 cases requiring
state and five handled before field validation. There were zero differences among the checked cases.

Registration, password changes and resets check length before looking up the lowercase value in the
[generated list](src/common.rt). Keep it in sync with the [accounts list](../accounts/src/common.rt).
The two files were byte-identical at verification. A test checks that accounts rejects all 838 entries as common.
