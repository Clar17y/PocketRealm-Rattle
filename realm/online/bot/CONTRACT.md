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

Discord calls are serialized by route family through retries. A complete 5xx answer permits up to
three retries. A 429 waits for Retry-After within the call budget. An incomplete response ends
the attempt. Game calls have no automatic retry. A transport failure has no Discord status or
code and game status zero. The HTTPS reader has a 1 MiB wire limit and a ten second deadline.

## Work

Eight threads take interactions before other work. Each queue holds 256 entries.
A full queue drops and counts new work. No cache lock is held during an outside call.
The first answer reserves the interaction before sending. A definite rejection of a stale
duel update can release the reservation. An ambiguous outcome keeps it.

After the first guild snapshot, send the health card once. Start linked roles every minute,
and ticket and notice work every 30 seconds. Run all three immediately and skip ticks while
the same job waits or runs. Confirm linked roles only after every required grant succeeds.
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
holds the claim until expiry. The original keeps running jobs after gateway close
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
