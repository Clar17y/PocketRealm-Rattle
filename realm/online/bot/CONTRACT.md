# Discord bot contract

The process serves one configured guild. Registration replaces the guild commands and exits.
Only Discord sees its bot identity and interaction tokens. Only the configured game origin
receives the game key. HTTPS uses TLS 1.3 and checks the host. Redirects are refusals.
Diagnostics contain fixed descriptions. The game response code, message and body are for handlers.

## Connections

Discovery and the secure WebSocket belong to one thread. It checks the upgrade, masks outgoing
frames with fresh random bytes and accepts text messages up to 8 MiB, including continuations.
It does not request compression. A missed heartbeat acknowledgement or reconnect request
closes with 4200. A resumable invalid session sends a resume. A lost session starts fresh.
Each accepted dispatch updates the sequence before work is queued. Reconnect waits double from
one second to one minute. Authentication, shard, version and intent failures end the program.

The bot and game server share one HTTPS client. The bot asks for a 1 MiB wire limit and a
ten second deadline. A first callback has three seconds from local receipt, including queue
and retry time. The profile check before the report form has two seconds of that budget.
Only a definite missing link blocks the form. A timeout leaves the final check to submission.
An expired callback is dropped. Delivery within three seconds cannot be guaranteed.

Discord calls on the same route wait their turn through retries. Separate channels and
interaction IDs can make progress independently. The route table holds up to 8,192 entries.
A complete 5xx answer permits retries, with four attempts total. A 429 waits for Retry-After
or one second without a usable delay. If the delay will not fit, the route stays paused.
The bot treats this as a temporary limit, including during private channel setup. It releases
the notice claim without reporting a failed attempt. An incomplete response ends the call.
Game requests have no automatic retry. A transport failure has no Discord status or code
and game status zero.

## Work

Eight threads take interactions before other work. Each queue holds 256 entries.
A full queue drops and counts new work. No cache lock is held during an outside call.
The first answer reserves the interaction before sending. A definite rejection of a stale
duel update can release the reservation. An ambiguous outcome keeps it.

After the first guild snapshot, send the health card once. Start linked roles every minute,
and ticket and notice work every 30 seconds. Run all three immediately and skip ticks while
the same job waits or runs. Manual and scheduled role sync share one
reservation. Repeated link IDs count once per batch. Confirm a link only after every
required grant succeeds. A later poll can repeat an idempotent role grant after partial
success or loss of the receipt.
Only a successful XP award holds the 90 second cooldown. Release on refusal with the original
expiry as a receipt. Sync the highest matching role only on a level increase.
Welcome members on entry or when screening changes from pending to approved.

SIGTERM and SIGINT stop the process immediately. A request already sent may still take
effect. Pending work is lost. A receipt can be lost after its remote effect.

## Replay limits

Use `xp`, `jobs` and `expiry` to compare cooldowns, delivery and claim expiry.
The separate `redis-xp` and `redis-jobs` suites inject Redis failures and apply only
to the original. A registered ticket is released after the game acknowledges it.
A repeated ticket in a later batch can then be posted again. An ambiguous send
holds the claim until expiry. The private confirmation of a duel can fail independently of
registration of its public message. A lost ticket registration response can mean the game
already saved the message. Leave the card in place and hold its claim. A definite refusal
permits rollback. A failed rollback or an unconfirmed thread mapping may need manual repair.

A lost notice acknowledgement leaves the delivery suppressed until expiry. An unanswered
message send is also suppressed. A lost XP role receipt is not queued for a later attempt.
A fresh process, claim expiry or a server error after a write can lead to repeated work.
The two services do not share a transaction. The original keeps running jobs after gateway close
4014. This client reports the missing intents and exits with status 1.

## Evidence and differences

The strict gateway package checks panic freedom. Clauses cover the growth and cap of retry
delays, server retry bounds, selected fatal and expired close codes and reconnect actions.
Examples check frame parsing, masking, rate delays and calendar output. TLS, HTTP, scheduling,
cache updates, signals and end-to-end effects are tested properties outside these clauses.

The original retains claims in Redis. This client keeps at most 65,536 in memory, so it cannot
share them across hosts or remember them across restarts. Run one instance. Redis fault injection
has no effect. Each cache holds at most 8,192 entries per kind. A fatal gateway close ends
the process instead of continuing to run jobs. The client uses a single shard.
