# Support triage

Call `created` after saving a support ticket and its history in the same transaction.
The server trims JavaScript whitespace around the webhook URL before checking it. An absent or blank
`DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL` skips delivery. The first confirmed creation initializes the optional queue.
If initialization fails, later cards also fail until restart. A bot key is independent of this setting.
The webhook shows the ticket's transaction time, which can fall on the day before commit and delivery.
HTTPS requires TLS 1.3. A TLS 1.2-only service gets no card and the sender warns.
One worker sends one POST per card with a five second deadline. It follows no redirects.
A full queue (256 waiting), a transport error or a non-success response logs a fixed warning.
Stopping the process can lose pending cards. Ticket status, the polling list and the creation reply never depend on delivery.

The [strict package](pure/CONTRACT.md) builds the card. A post never claims the ticket for the bot.
The local service trial checks the HTTP exchange and transaction boundary.
