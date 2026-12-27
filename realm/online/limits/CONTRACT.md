# Request limits

Use one Counters per process. Supply nondecreasing milliseconds, the canonical IP and the fixed
name, maximum and duration in seconds from api::routes. Count ALL before JSON and a route limit
only when its guard is reached. The latter result replaces the former in response headers.

Each IP in a group has a separate accounts::admit window starting with its first request.
Refusals count without extending it. Remaining saturates at zero and reset rounds up.
The first request exactly at expiry opens a new window. There is no external store.

The caller chooses the address capacity per group. At most 16 groups are stored (11 today).
At capacity a new address takes the place of the one whose window began first, which then begins
again. So many addresses at once shut nobody out. No address strings or per-request history are kept.
