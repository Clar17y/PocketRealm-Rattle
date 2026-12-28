# Request limits

Use one Counters per process. Supply nondecreasing milliseconds, the canonical IP and the fixed
name, maximum and duration in seconds from api::routes. Count ALL before JSON and a route limit
only when its guard is reached. The route result replaces the ALL result in response headers.
The live bridge counts validated new polling and WebSocket sessions under live-open with
a separate one-second window and the same address grouping.

Each IP in a group has a separate accounts::admit window starting with its first request.
Refusals count without extending it. Remaining saturates at zero and reset rounds up.
The first request exactly at expiry opens a new window. There is no external store.

The caller chooses the address capacity per group. At most 16 groups are stored (including the independent live-open group).
At capacity a new address takes the place of the one whose window began first, which then begins
again. So many addresses at once shut nobody out. No address strings or per-request history are kept.
