# Discord requests

The application checks a bot key or a player session, then the route fields.
Only the three player routes receive claims. Without a bot key the status read still works.
A well-formed claim gets 400 DISCORD_LINK_CODE_INVALID. The original returns 500 when the
link secret is absent. Bot routes and unlink stay hidden until configured.
Other handlers await integration.
