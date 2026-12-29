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

Eight workers share 4,096 waiting places for lookups and sends. Sends for each player run one at a time
in queue order, even across services. At most 5 sends run at once for one service. The endpoint
authority identifies the service, including any explicit port. Letter case does not matter.
Most browsers of one kind share a service.
Other services can pass. Players with many services of their own can still slow down everyone else
until each device has been slow three times.

A send taking more than five seconds counts as slow, including a timeout or a successful reply.
A send that takes five seconds or less clears the count, whatever the status.
After three consecutive slow sends the device rests for an hour. The next send is a probe.
A slow probe starts another hour immediately. The history holds up to 4,096 subscriptions
and evicts the one whose last slow send was longest ago. Restart clears the history.

Unlike the original, delivery skips addresses over 2048 bytes and uses only the ten newest remaining
devices per player, breaking time ties by descending endpoint in byte order. Subscription writes and status stay unchanged.
An independent connection selects players by ID in groups of 50 for a player, roster, guild or broadcast.
Someone who joins a guild after the reply but before that read can also receive the guild message.
SQL checks the preference and returns at most 500 devices per group. The worker queues one page of sends
and then the cursor for the next page. When at most 500 sends from this broadcast remain, another page
can start, so one broadcast holds at most 1,000 sends and one continuation.
A boss broadcast continues after cancellation, so with more than about 1,000 devices some players
may receive a late appearance notice for a cancelled boss.
A failed device read skips that group. Two failed ID lookups in a row or a full queue end the remaining
broadcast. No send requires a database lock.

Bot subscriptions disappear with the bots at expedition cleanup. The game saves their opted-in devices before deletion in a
savepoint and queues those devices only after confirmed commit. Delivery has ten seconds including lookup of the host. No retries or redirects.
Only TLS 1.3 is supported. With a TLS 1.2-only service the message fails with status zero and the subscription stays.
Public address checks apply outside the comparison program. A full queue, failed read, crash or shutdown
can lose notifications. A 404 or 410 deletes by subscription ID, including any in-place refresh of that row.
At error level a failed lookup or send logs only kind and status. Zero includes a failed database read,
an invalid device key, no usable HTTPS answer or a full or stopped queue during selection. A successful removal is silent. If removal fails,
the log keeps the original HTTP status. Shutdown warns on a nonzero count of rejected or discarded jobs.

The database trial checks the settings, public address restriction, queue concurrency and deadline,
lost and refused commits, two scouts at once and response handling. Replay checks recipients, decrypted
messages and signatures. These and the scheduling and database rules are runtime checks.
