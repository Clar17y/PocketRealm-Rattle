# Request limits

Use one Counters per process. Supply nondecreasing milliseconds, the canonical IP and the fixed
name, maximum and duration in seconds from api::routes. Count ALL before JSON and a route limit
only when its guard is reached. The latter result replaces the former in response headers.

Each IP in a group has a separate accounts::admit window starting with its first request.
Refusals count without extending it. Remaining saturates at zero and reset rounds up.
The first request exactly at expiry opens a new window. There is no external store.

The caller chooses the address capacity per group. At most 16 groups are stored (11 today).
At capacity a new address can replace an expired entry only. Otherwise it gets a refusal with
one second to retry. No address strings or per-request history are kept.
