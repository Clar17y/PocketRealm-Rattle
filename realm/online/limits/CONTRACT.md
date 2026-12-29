# Request limits

Use one `Counters` per process. Supply nondecreasing milliseconds, the canonical IP and the rule from `api::routes`.
Count `ALL` before JSON under `/api/v1`. Skip `OPTIONS`, `/api/v1/premium/webhook/stripe` and `/api/v1/turns/spend`.
Count a route limit at its guard. Its headers replace those of `ALL`.
The live bridge counts validated polling and WebSocket openings under `live-open` with a separate one-second
window and the same address grouping.

The first request opens a window per group and IPv4 address or IPv6 /56. Mapped IPv4 shares its IPv4 window.
Refusals count without extending it. Remaining saturates at zero and reset rounds up.
The first request exactly at expiry opens a new window. There is no external store.
What counts on every website of a shared world is in [waits](waits/CONTRACT.md).

The caller sets the address capacity per group. The limit of 16 groups includes `live-open`.
At capacity a new address takes the place of the one whose window began first, which then begins
again. So many addresses at once shut nobody out. No address strings or per-request history are kept.
