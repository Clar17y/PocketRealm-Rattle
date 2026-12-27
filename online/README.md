# Comparing online servers

The [online server report](server/REPORT.md) describes the replacement backend,
how to check it and where it differs. The local game runs independently.

| Part | What it does |
| --- | --- |
| [Reference](reference/README.md) | Records HTTP replies, live messages and row changes for recorded routes. Replays the requests against a test server and reports differences. |
| [Findings](reference/FINDINGS.md) | What the original really does where its code or its website suggest something else |
| [Speed](reference/measurements/README.md) | One play sequence of 12 requests across 10 routes with 1, 10, 100 and 1,000 players |
| [Schema](postgres/README.md) | Builds the 87 tables from the original's own 107 migrations |

The [route inventory](reference/recordings/routes.json) lists the routes in the recordings. See the [observation limits](reference/README.md#observation-limits)
for what a match means. Use only disposable test data.
