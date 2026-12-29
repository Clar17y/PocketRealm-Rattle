# Discord bot contract

The bot caches members for one guild but can answer interactions from others. Registration replaces the
guild commands and exits.
Only Discord sees its bot identity and interaction tokens. Only the configured game origin
receives the game key. HTTPS uses TLS 1.3 and checks the host. Redirects are refusals.
Diagnostics contain fixed descriptions. The game response code, message and body are for handlers.

## Connections

Discovery and the secure WebSocket belong to one thread. It checks the upgrade, masks outgoing
frames with fresh random bytes and accepts text messages up to 8 MiB, including continuations.
It does not request compression. A missed heartbeat acknowledgement or reconnect request
closes with 4200. After Identify or Resume the bot waits up to 15 seconds for READY or RESUMED.
Each replayed event that advances the sequence during Resume restarts those 15 seconds.
If Discord reports an invalid but resumable session, the bot sends another Resume without
extending a running deadline. On expiry the bot closes with 4200 and counts a failed attempt.
A lost session starts fresh.
Each accepted dispatch updates the sequence before work is queued. Even a repeated sequence
on RESUMED confirms the connection. After losing a confirmed connection, keep trying to
resume until at least three attempts have failed and at least two minutes have passed
without READY or RESUMED. If Discord rules out resuming, discard the session immediately.
Dropping the session loses missed events. The new snapshot sends no greetings and missed messages earn
no XP. Members still pending can get a greeting on approval. Reconnect waits double from one second
to one minute. A connection confirmed for at least 30 seconds resets the next wait to one second.
Space new sign-ins at least five seconds apart. Count each Identify against the budget
from discovery. When it runs out, wait for the reset and check again. Resume costs no start.
If the initial discovery fails, the program exits. A missing or invalid `session_start_limit`
is a failure. Both `remaining` and `reset_after` must be unsigned 32-bit integers.
A valid reply with zero starts counts as success. On later discovery failures, retry
with waits doubling from one second to one minute. A discovery 401 ends the program. Unless logging is
silent, it reports a refused bot identity. Authentication, shard, version and intent
failures on the gateway also end the program.

The bot and game server use the same HTTPS library. The bot asks for a 1 MiB wire limit and a
ten second deadline. A first callback has three seconds from local receipt, including queue
and retry time. The profile check before the report form has two seconds of that budget.
Reports require a guild. Only an explicit missing link from the profile check blocks the form there. A
timeout leaves the final check to submission.
An expired callback is dropped. Delivery within three seconds cannot be guaranteed.

Discord calls on the same route wait their turn through retries. Separate channels and
interaction IDs can make progress independently. The route table holds up to 8,192 entries.
A complete 5xx answer permits retries, with four attempts total. For a 429 use `Retry-After`, then the
body's `retry_after`, then one second. If the delay will not fit, the route stays paused.
A global limit pauses every request using the bot identity, including retries. Interaction
callbacks and token webhooks still use their own route limits. A later limit can extend
the pause. Requests already sent can still complete.
The bot treats this as a temporary limit, including during private channel setup. It releases
the notice claim without reporting a failed attempt. An incomplete response ends the call.
Game requests have no automatic retry. A transport failure has no Discord status or code
and game status zero.

## Work

Eight threads take interactions before other work. Each queue holds 256 entries.
A full queue drops and counts new work. No cache lock is held during an outside call.
The first answer reserves the interaction before sending. A definite rejection of a stale
duel update can release the reservation. An ambiguous outcome keeps it.

After the first configured guild snapshot, schedule one health card. Skip it if the channel is unusable.
Then check linked roles, tickets and notices. Repeat every minute for roles and every 30 seconds for
tickets and notices. Skip ticks while
the same job waits or runs. Manual and scheduled role sync share one
reservation. Repeated link IDs count once per batch. Confirm a link only after every
required grant succeeds. A later poll can repeat an idempotent role grant after partial
success or loss of the receipt.
Only a successful XP award holds the 90 second cooldown. Release on refusal with the original
expiry as a receipt. Sync the highest matching role on a level gain from chat or after any successful
staff adjustment.
In the configured guild, greet non-bots on an uncached join with screening complete or on a cached
change from pending to approved. Skip greetings if the channel is unusable.
Cache active threads from THREAD_LIST_SYNC in the configured guild for message XP.
Staff actions use the configured staff role IDs. Duel buttons check the target user
for acceptance and decline.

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

A lost notice acknowledgement leaves successful sends claimed until expiry. The bot releases claims on
definite failures before acknowledging the batch. An unanswered send keeps its claim. A lost XP role receipt is not queued for a later attempt.
A fresh process, claim expiry or a server error after a write can lead to repeated work.
The two services do not share a transaction. The original keeps running jobs after gateway close
4014. This client exits with status 1 and reports the missing intents unless logging is silent.

## Evidence and differences

The strict gateway package checks panic freedom. Clauses cover the growth and cap of retry
delays, server retry bounds, minimum sign-in spacing, the wait on an exhausted budget,
the failure and time thresholds for abandoning a session, selected close codes and reconnect actions.
Tests drive sign-in writes, waits and discovery replies with a simulated clock.
Examples check frame parsing, masking, rate delays and calendar output. TLS, HTTP, scheduling,
cache updates, signals and end-to-end effects are tested properties outside these clauses.

The original retains claims in Redis. This client keeps at most 65,536 in memory, so it cannot
share them across hosts or remember them across restarts. Run one instance. Redis fault injection
has no effect. Each cache holds at most 8,192 entries per kind. A fatal gateway close ends
the process instead of continuing to run jobs. The client uses a single shard.

## Support cards

Cleanup reads the headline ID before looking for a support ticket hint. The original
can group a card under another ticket mentioned in its title and delete the wrong card.
A status edit uses the last status line before Privacy, or the last status on older cards
without that label. It leaves summary text alone. Pressing the current status again
leaves the card and buttons intact. The original can replace the whole card with a short
update in both cases. In `support-status` step 7 this bot omits the redundant message edit.
The game update, thread notice and private confirmation still run.

## Malformed game replies

Handlers check the data needed to build a card. A missing, blank or colon-containing duel ID makes a
challenge fail privately before posting. Resolution leaves the acknowledged challenge alone unless it
has a valid ID, both names, a draw flag and a winner's name for a win. A replay needs a nonblank ID, an
entries list, a Boolean `hasMore` and positive integers for page and page size. Otherwise the bot warns
privately and keeps the public card.
These match `malformed-duel`. Opening a thread needs only the matching ticket ID from the game.
Archiving also needs a mapped thread.
After a confirmed status write the bot tries to edit the card if it can build an update. A successful
follow-up read without the matching ticket gives a private failure and no thread notice, as in
`malformed` steps 19 to 21. A failed read skips the notice but reports success.

Our server always supplies the following fields. If a resolved duel lacks its players or result,
this bot sends no message. The original builds a card from what remains. Without a ticket number
on a report, this bot says "Report failed" and the original prints `undefined`. If the ticket context
has a different number or none, this bot refuses the action. The original uses that context.

Player commands accept either an object or a list in the requested field. Missing or null skills leave
the reply showing "thinking", as in the original (`malformed` steps 28 to 30). An object gives a
no-skills card here. The original tries to call `map`.
The following replies deliberately differ. Step numbers include the initial ready step.

| Suite | Steps | Original | This bot |
| --- | --- | --- | --- |
| malformed | 2, 3 | Link code `undefined` | Link failed |
| malformed | 4 | Link code `null` | Link failed |
| malformed | 5, 6, 7 | Thinking | Load failed |
| malformed | 31, 32, 33 | Thinking | Wiki unavailable |
| malformed | 35, 36, 37 | Thinking | Lookup unavailable for item |
| malformed | 39, 40, 41 | Thinking | Lookup unavailable for mob |
| malformed | 43, 44, 45 | Thinking | Lookup unavailable for resource |
