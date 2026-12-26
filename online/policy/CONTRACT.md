# Online dependency decisions

Call `check` with the route and draining flag before any dependency I/O.
Pass the same inputs to `health` with PostgreSQL and Redis availability.
Skipped checks ignore both results. The response is (HTTP status, body code).

| Route | Draining | Check both | Both up | Either down |
|---|---|---|---|---|
| live (0) | either | no | 200 ok | 200 ok |
| ready (1) | yes | no | 503 shutting_down | 503 shutting_down |
| ready (1) | no | yes | 200 ok | 503 error |
| snapshot (2) | either | yes | 200 ok | 200 degraded |

Body codes are ok (0), shutting_down (1), error (2) and degraded (3).

Call `write_action` with the one-based attempt and the observed write outcome.

| Outcome | Attempts 1 and 2 | Attempt 3 |
|---|---|---|
| committed (0) | saved (0) | saved (0) |
| conflict (1) | retry (1) | exhausted (2) |
| unknown (2) | reconcile (3) | reconcile (3) |
| failed (3) | failed (4) | failed (4) |

Only a definitive conflict permits another attempt. An unknown result needs
reconciliation even on the last attempt. The caller owns I/O, classification,
attempt counting and reconciliation. A projected bank receipt is prospective.
These decisions cannot establish availability, expiry or durable commit.
