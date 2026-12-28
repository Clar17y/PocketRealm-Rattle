# Browser push

The public and private signing keys must be a matching P-256 pair in unpadded base64url.
The contact uses mailto or HTTPS. A token names the endpoint origin and expires in twelve hours.
Every device gets a new P-256 key share and salt. The sender derives the key and nonce with HKDF-SHA-256
and emits a single AES-128-GCM record with no padding. Invalid device keys prevent delivery.
Device keys may include padding. Fragments stay local and the audience keeps explicit ports.

The [pure rules](pure/CONTRACT.md) describe the proof boundary. Tests check the message of RFC 8291
with its RFC 8188 framing, the claims of RFC 8292, signature verification and invalid keys.
The cryptographic library, randomness and interoperability are outside the proof.

## Delivery

Without settings there is no sender. Status reports whether any subscription exists for this player
independently of delivery. Its `vapidPublicKey` field is null when disabled. Subscription writes still work.
A successful action registers work for the confirmed commit, including recovery by receipt.
Scheduled appearances and kills travel with committed announcements because an exploration or signup
can be refused after the boss change is saved. The app consumes those events before socket delivery.

Four workers share 4096 waiting places for audience lookups and device sends. A single query
on an independent connection reads preferences and subscriptions for a player, roster, guild or broadcast.
It closes before HTTPS. One exception concerns bots on a finished expedition. Their subscriptions
disappear with the bots at cleanup. The game saves their opted-in devices before deletion in a
savepoint and queues those devices only after confirmed commit. Delivery has ten seconds including lookup of the host. No retries or redirects.
Public address checks apply outside the comparison program. A full queue, failed read, crash or shutdown
can lose notifications. A 404 or 410 deletes by subscription ID, including any in-place refresh of that row.
At error level a failed lookup or send logs only kind and status. Zero includes a failed database read,
an invalid device key or no usable HTTPS answer. A successful removal is silent. If removal fails,
the log keeps the original HTTP status. Shutdown warns on a nonzero count of rejected or discarded jobs.

The database trial checks the settings, public address restriction, queue concurrency and deadline,
lost and refused commits, two scouts at once and response handling. Replay checks recipients, decrypted
messages and signatures. These and the scheduling and database rules are runtime checks.
