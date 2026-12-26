# Refusal audit at 49b2bb4e

The [matrix](COVERAGE.md) is based on real requests. Every one of the 221 authenticated
route templates was exercised without a token and with an invalid token. The original
returned 401 on both paths. Every one of the 40 admin routes returned 403 for an
ordinary user. All 41 routes with the season guard returned both 403 for an ended
season and 503 for an unavailable one. The ten rate-limit windows include the last
allowed request and the first 429. Counts overlap. Run `python -m online.reference.report --check`
to verify route coverage and each guard against the recordings.

## Keeping the previous observations

All 1,806 distinct combinations of suite, route template, status and error code from
the previous 46 suites are still present. The comparison groups generated ticket
numbers under the same support route, just as it groups UUIDs. The extra four
successful exploration requests under bank contention add one combination.

| Recording | Attempts that missed a required refusal | Retained result |
| --- | --- | --- |
| `guild` | 1 of 2 runs. The first upgrade raced ahead of the admin grant and saw insufficient funds. | The second run reached `UPGRADE_ALREADY_ACTIVE`. |
| `recovery` | 1 of 2 runs. The first pair of room resolutions both succeeded. | One 200 and one 500 `INTERNAL_ERROR`. |
| `versions` | The first two runs missed 10 and 7 of the 26 conflicts. | With retries recorded, 25 operations hit the conflict immediately. Exploration succeeded four times before returning 409 `TURN_STATE_CHANGED`. |
| Other races, including `rooms`, `spar` and the missing-bank control | No missing refusals on the first run. | In `rooms` the missing site's 409 came on the second round instead of the first. |

These counts describe recording attempts. A replay can still complete an operation
that the recorded server refused. The comparator reports that difference together
with its effects on later steps.

## Source checklist

The [static scanner](refusals.cjs) supplies a separate [checklist](refusal-candidates.json). It follows TypeScript
calls from each route, including the two activity dispatcher branches. It found 736
distinct combinations of route, status and literal error code. 608 have a matching
observation. The remaining 128 candidates are grouped below. They are not necessarily
reachable at the HTTP boundary. Conversely, a matching code does not establish that
every source line with that code ran. The scanner omits generic middleware and
cannot resolve every dynamic call or computed error. For example, the real 503
`COMBAT_SESSION_UNAVAILABLE` is defined using constants.

| Source of candidate | Count | Assessment |
| --- | ---: | --- |
| Outer validation | 13 | The routes validate guild descriptions, tax, specialization, template slot counts, point allocations, days, positive amounts, tiers and a combat zone before entering the service. These inputs produce validation responses. The service also contains narrower, named errors. |
| Different branches of shared functions | 17 | `guildService.requireRole` tests the particular role required by its caller. The alternative threshold accounts for 13 candidates. Only **accept** checks membership and capacity in `guildMembershipService`. Inventory deletion passes only the unequipped check to `getOwnedItem`. |
| Turn and material helpers | 62 | The shared functions contain 31 potential `INVALID_TURNS`, 18 `INVALID_QUANTITY` and 13 `NOT_STACKABLE` matches. Many callers already validate the input, use fixed positive costs, or test stackability first. The unobserved combinations remain unproved. |
| Missing dependent rows | 19 | References from guild membership, quest state, bestiary, equipment and similar rows normally point to existing records. These checks also occur in nested calls. A missing record can fail earlier or produce a Prisma error. See `stale`, `versions-missing`, `unseeded` and `catalog` for actual missing-state results. |
| Background catch-up | 10 | Boss and world-event catch-up is reachable through boss reads, the event list, login and refresh. A turn conflict or insufficient balance deep in that path was not observed as a refusal of those five requests. Check the awaited, caught and fire-and-forget paths individually. |
| Static definitions, internal failures and payments | 7 | Two forge item checks depend on validated types and constrained rarities. The bonus roll checks an empty pool before rolling. A manual session serialization exception is distinct from Redis read failure on two routes. The allowed launch tiers have themes. The purchase-owner mismatch belongs to the excluded Stripe flow. |

For a route-by-route list, run the two commands below after building the reference image.
The JSON includes source files and line numbers. These checks are advisory. They do not create
synthetic HTTP responses or turn an unobserved branch into a passing test.

```sh
python -B -m online.reference.lab audit > refusal-candidates.json
python -B -m online.reference.report --gaps refusal-candidates.json
```

The two specialization routes that fail after committing are documented in [findings](FINDINGS.md).
Named routes here refer to mounted Express handlers. Implicit HEAD and CORS preflight handling
are outside the JSON route count. There are also explicit malformed JSON, size and origin probes.
An unknown origin gets 500 without CORS headers. The website's own origin is named in
`access-control-allow-origin`, with credentials allowed. The comparison stops at the
final suite check and skips Redis contents and key lifetimes.
