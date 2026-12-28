# Discord requests

The application checks a bot key or a player session, then the route fields.
Only the three player routes receive claims. Without a bot key the status read still works.
Bot routes and unlink stay hidden. Without either secret a well-formed claim gets
400 DISCORD_LINK_CODE_INVALID. The original returns 500 in that case.

The links, reads, search and duels modules dispatch to the member package.
Its contract covers the writes, snapshot reads and the limits of replay.
