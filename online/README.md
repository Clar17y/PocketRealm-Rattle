# Comparing online servers

The [online server report](server/REPORT.md) describes the replacement backend,
how to check it and where it differs. The local game runs independently.

| Part | What it does |
| --- | --- |
| [Server libraries](base/REPORT.md) | Read JSON, check requests and credentials, and handle live message formats. |
| [Reference](reference/README.md) | Records HTTP replies, live messages and row changes for 246 routes. Replays the requests against a test server and reports differences. |
| [Findings](reference/FINDINGS.md) | What the original really does where its code or its website suggest something else |
| [Speed](reference/measurements/README.md) | Compares both servers on the same machine: for how many people each stays quick, and how much work it gets done |
| [Schema](postgres/README.md) | Builds the 87 tables from the original's own 107 migrations |

The [route inventory](reference/recordings/routes.json) excludes 32 of the original's
278 routes: 30 for Discord, the callback of the payment service and an administrator's
list of purchases. The new server does not have them and answers 404.
The website itself asks for eight other addresses that belong to Discord, payments and push
messages. The lab has no keys for these services, so the recordings show what the
original answers without them. See the [observation limits](reference/README.md#observation-limits)
for what a match means. Use only disposable test data.
