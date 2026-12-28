# Support triage

Call `created` after saving a support ticket and its history in the same transaction. An absent or blank
DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL skips delivery. Only a confirmed commit starts the optional queue.
One worker sends one POST per card with a five second deadline. It follows no redirects.
A full queue (256 waiting), a transport error or a non-success response logs a fixed warning.
Stopping the process can lose pending cards. Ticket status, the polling list and the creation reply never depend on delivery.

The strict package builds the card. The local service trial checks the HTTP exchange and transaction boundary.
