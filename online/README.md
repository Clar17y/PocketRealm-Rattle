# Comparing online servers

The [online server report](server/REPORT.md) describes the replacement backend,
how to check it and where it differs. The local game runs independently.

| Part | What it does |
| --- | --- |
| [Server libraries](base/REPORT.md) | Read JSON, check requests and credentials, and handle live message formats. |
| [Reference](reference/README.md) | Records HTTP replies, live messages and row changes for 246 routes, and for 32 more with stand-ins for outside services. Replays the requests against a test server and reports differences. |
| [Later rules](reference/later/README.md) | Other prices, a raid with the bonuses of the raid sets and five raids for one player, recorded with later versions of the original, because the first one has none of this |
| [Bot lab](bot/README.md) | Records and compares the Discord bot, alone and together with a game server |
| [Two servers, one world](together/README.md) | Plays on two servers at once with one database and one Redis, for every pair of the original and the Rattle server |
| [Balanced version](balance/README.md) | Two files with fairer values for gear, monsters, loot and raids, measured with the original's own rules |
| [Findings](reference/FINDINGS.md) | What the original really does where its code or its website suggest something else |
| [Speed](speed/README.md) | Compares today's servers on the same machine: for how many people each stays quick, and how much work it gets done |
| [First speed tests](reference/measurements/README.md) | The same for the original and the first release of the Rattle server, and how we measure |
| [Schema](postgres/README.md) | Builds the 87 tables from the original's own 107 migrations |

The [route inventory](reference/recordings/routes.json) names 246 of the original's 278 routes under
`included` and 32 under `excluded`: 30 for Discord, the callback of the payment service and an administrator's
list of purchases. The first recordings ran without keys for these services and left the 32 out.
Another 72 suites record all of them, and the nine addresses that the website uses for Discord, payments and push
messages, with [local stand-ins](reference/README.md#payments-push-messages-and-discord) in place of the real services.
The 30 Discord routes return 404 without the [internal key](../realm/online/HOSTING.md#discord-interface).
Either [Stripe secret](../realm/online/HOSTING.md#payments) makes the other two routes visible.
Processing the callback needs both secrets.
See the [observation limits](reference/README.md#observation-limits)
for what a match means. Use only disposable test data.
