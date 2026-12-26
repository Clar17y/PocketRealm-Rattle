# The original's API as a yardstick

The goal of the online work is a Rattle server that can take the place of PocketRealm's
backend: the same 87 PostgreSQL tables, the same routes and the same live messages.
This folder holds what such a server is measured against. It contains no game rules and
nothing that the playable game uses.

| Part | What it does |
| --- | --- |
| [Reference](reference/README.md) | Runs the original API in containers without a network. Records answers, live messages and changed rows of 238 routes, replays them against any server and lists every difference. |
| [Findings](reference/FINDINGS.md) | What the original really does where its code or its website suggest something else |
| [Speed](reference/measurements/README.md) | One play sequence of 12 requests across 10 routes with 1, 10, 100 and 1,000 players |
| [Schema](postgres/README.md) | Builds the 87 tables from the original's own 107 migrations |

The comparison skips Redis contents and key lifetimes. It covers changes through the final suite check.
Discord, payments and push messages account for the 40 excluded routes.
Nothing here is deployed, and no part of it reads a real account or database.
