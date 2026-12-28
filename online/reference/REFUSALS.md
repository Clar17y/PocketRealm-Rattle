# Refusal audit at 49b2bb4e

The [matrix](COVERAGE.md) is based on real requests. Every one of the 229 authenticated
route templates was exercised without a token and with an invalid token. The original
returned 401 on both paths. Every one of the 40 admin routes returned 403 for an
ordinary user. All 41 routes with the season guard returned both 403 for an ended
season and 503 for an unavailable one. The ten rate-limit windows include the last
allowed request and the first 429. Counts overlap. Run `python -m online.reference.report --check`
to verify the matrix and the recorded status and error codes for each route's authentication, admin
and season guards. It skips actor identities and rate-limit boundaries.

## Competing writes

The [simultaneous requests](COVERAGE.md#simultaneous-requests) include two
successful guild upgrades against the same treasury. In a new guild, the
admin grant and Crafting Fortune upgrade both succeeded with a 250 ms delay
before the upgrade. After the reset, the undelayed upgrade returned
`INSUFFICIENT_TREASURY` and the admin grant succeeded.
The duplicate activation in `membership` returned `UPGRADE_ALREADY_ACTIVE`.
See [concurrency findings](FINDINGS.md#concurrency)
for the resulting balances and the cost of resolving a room twice.

The [turn-bank probes](README.md#concurrent-state-changes) reached 409
`TURN_STATE_CHANGED` for all 26 operations in `versions`. Eleven operations also
succeeded before the conflict, with 15 successful attempts in total. The recorder
kept every one of those replies and its writes. The same 26 operations
returned 404 `NOT_FOUND` in `versions-missing`. The conflict also appears in
`spar/contended-spar` and `rooms/concurrent-round-3`. Check the
[full replay](verification/README.md) for other outcomes.

## Source checklist

The [static scanner](refusals.cjs) supplies a separate [checklist](refusal-candidates.json). It follows TypeScript
calls from each route, including the two activity dispatcher branches. It found 750
distinct combinations of route, status and literal error code. 612 have a matching
observation. The remaining 138 candidates are grouped below. They are not necessarily
reachable at the HTTP boundary. Conversely, a matching code does not establish that
every source line with that code ran. The scanner omits generic middleware and
cannot resolve every dynamic call or computed error. For example, the real 503
`COMBAT_SESSION_UNAVAILABLE` is defined using constants.

| Source of candidate | Count | Assessment |
| --- | ---: | --- |
| Outer validation | 13 | Input validation precedes the specific service checks. |
| Different branches of shared functions | 17 | 13 come from a branch of `requireRole` that the route never selects. |
| Turn and material helpers | 61 | The shared functions contain 30 potential `INVALID_TURNS`, 18 `INVALID_QUANTITY` and 13 `NOT_STACKABLE` matches. Many callers already validate the input, use fixed positive costs, or test stackability first. The unobserved combinations remain unproved. |
| Missing dependent rows | 20 | References from guild membership, quest state, bestiary, equipment and similar rows normally point to existing records. These checks also occur in nested calls. A missing record can fail earlier or produce a Prisma error. See `stale`, `versions-missing`, `unseeded` and `catalog` for actual missing-state results. A checkout for a deleted player is refused before the payment service is asked. |
| Background catch-up | 10 | Boss and world-event catch-up is reachable through boss reads, the event list, login and refresh. A turn conflict or insufficient balance deep in that path was not observed as a refusal of those five requests. Check the awaited, caught and fire-and-forget paths individually. |
| Services without keys | 10 | The lab has no Stripe or Discord secret. |
| Static definitions and internal failures | 7 | Only tier 1 has themes. Tiers 2 and 3 can return `500 NO_THEMES`. |

Routes validate guild descriptions, tax rates, specializations, template slot counts, attribute points,
premium days, positive turn amounts and expedition tiers. The service `startZoneCombat` checks activity locks
before validating `zoneId` as a UUID. This validation precedes the `INVALID_REQUEST` check.

When answering a join request, only `accept` rechecks the applicant's membership and guild capacity.
Inventory deletion passes only `requireNotEquipped` to `getOwnedItem`.

Checkout and confirmation stop at `503 STRIPE_NOT_CONFIGURED`. Discord linking stops at
`500 DISCORD_LINK_CODE_HMAC_NOT_CONFIGURED`. With secrets configured, confirmation can reject
an unpaid session. Discord linking can reject an unknown code.

Both forge routes require weapons or armor. The database limits rarities.
Upgrades check for an empty bonus pool before rolling.
Two manual combat routes distinguish session serialization errors from Redis read failures.
The recorded tier 2 and 3 launches stopped at `400 INSUFFICIENT_TREASURY` before theme selection.
Admin grants skip the Stripe purchase ownership check.

After building the reference image, run these commands from the repository root.
The first regenerates the checklist with source files and line numbers. The second
lists unobserved candidates by route.

```sh
python -B -m online.reference.lab audit > online/reference/refusal-candidates.json
python -B -m online.reference.report --gaps online/reference/refusal-candidates.json
```

## Route boundaries

The two specialization routes that fail after committing are documented in [findings](FINDINGS.md).
Named routes here refer to mounted Express handlers. Implicit HEAD and CORS preflight handling
are outside the JSON route count. There are also explicit malformed JSON, size and origin probes.
An unknown origin gets 500 without CORS headers. The website's own origin is named in
`access-control-allow-origin`, with credentials allowed. See the [observation limits](README.md#observation-limits).
