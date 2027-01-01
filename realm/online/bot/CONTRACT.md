# Discord bot contract

The bot caches members for one guild but can answer interactions from others. Registration replaces the
guild commands and exits.
Only Discord sees its bot identity and interaction tokens. Only the configured game origin
receives the game key. HTTPS uses TLS 1.3 and checks the host. Redirects are refusals.
Diagnostics use fixed descriptions, counts and validated IDs. Remote bodies stay in the handlers.
Startup and registration read the process environment only. Export settings before launch.
A local .env file is ignored. With NODE_ENV=test a normal launch exits before discovery.
Registration and local comparison calls still run.

## Host commands

Setup reads the two local files described in the [guide](README.md#set-up-a-discord-server).
It sends each request once, including on a rate limit. Like the original it can leave a partial
setup. The AutoMod conflict check runs before any rule change, after roles and channels.
The webhook is saved only after the last rule succeeds. Setup prints only its last four characters.
Unlike the script it requires decimal Discord IDs, replaces the local file privately and omits
remote error text. Only the comparison binary can use a trial listener on loopback.

Emoji uploads use the bot's ordinary retry limits. The map goes to stdout in the bot setting
format instead of a generated source file. Application emoji names are accepted as setting keys
when they match the name in the value. Duel results and replays use those overrides.
A missing or invalid list of application emojis stops the upload, and so does an image folder that exists
but cannot be read. The original skips such a folder.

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
This includes rate limits during private channel setup. An incomplete response ends the call.
The game proxy must return uncompressed bodies. The client does not decode gzip.
Nesting beyond 32 arrays or objects turns the whole response into text and can hide an error code.
Game requests have no automatic retry. A transport failure has no Discord status or code
and game status zero.

## Work

Eight threads take interactions before other work. Each queue holds 256 entries.
A full queue drops and counts new work. No cache lock is held during an outside call.
The first answer reserves the interaction before sending. A definite rejection of a stale
duel update can release the reservation. An ambiguous outcome keeps it.

After the first configured guild snapshot, fetch the health channel. If it is usable, date the health card
and send it once. Then check linked roles, tickets and notices. Repeat every minute for roles and every
30 seconds for tickets and notices. Skip ticks while the same job waits or runs.
Manual and scheduled role sync share one reservation. Repeated link IDs count once per batch. Confirm a link only after every
required grant succeeds. A later poll can repeat an idempotent role grant after partial
success or loss of the receipt.
The bot evaluates chat in arrival order per guild and author until it checks the cooldown.
Only a successful XP award holds the 90 second cooldown. Release on refusal with the original
expiry as a receipt. Missing or null results and any eligibility value except JSON true release the claim.
For chat, sync the highest matching role only on a level increase. Both levels must be unsigned integers.
For a successful staff adjustment, sync even without a level increase if the new balance and level are valid.
In the configured guild, greet non-bots on an uncached join with screening complete or on a cached
change from pending to approved. Skip greetings if the channel is unusable.
Cache active threads from THREAD_LIST_SYNC in the configured guild for message XP.
Staff actions use the configured staff role IDs. Duel buttons check the target user
for acceptance and decline.

SIGTERM and SIGINT stop the process immediately. A request already sent may still take
effect. Pending work is lost. A receipt can be lost after its remote effect.

An interaction ID stays reserved for 15 minutes even if Discord refuses the first callback.
After a successful report, XP adjustment or confirmed cleanup, a refused final edit allows one
plain confirmation. A lost edit reply does not. Neither repeats the action. Check before retrying.
A report receipt needs a nonempty ID and status. An incomplete receipt can show Report failed
even if the ticket was saved. A missing XP total or level suppresses role work and the balance.

A failed test DM, including a terminal rate limit, prompts one attempt to turn the preference off.
If Discord then also refuses the private warning, the bot stops and the old menu stays. The original sends one more
reply, which wrongly says that the setting could not be changed.
Scheduled delivery releases a rate-limited event without counting it as failed.
Each poll skips null tickets and events and those without nonempty string IDs. It tries each ID
once per batch, even if an earlier attempt released its claim. Other entries can still proceed.

## Replay limits

Use `xp`, `jobs` and `expiry` to compare cooldowns, delivery and claim expiry.
The separate `redis-xp` and `redis-jobs` suites inject Redis failures and apply only
to the original. A registered ticket is released after the game acknowledges it.
A repeated ticket in a later batch can then be posted again. An ambiguous send
holds the claim until expiry. The private confirmation of a duel can fail independently of
registration of its public message. A lost ticket registration response can mean the game
already saved the message. Leave the card in place and hold its claim. Any HTTP answer other than success counts as a
refusal and permits rollback, as in the original. That includes a proxy's 502 or 504 after the game has saved the message.
The card is then deleted and does not come back, while the ticket stays in the game.
A failed rollback or an unconfirmed thread mapping may need manual repair.
In the paired trouble recording the original deletes the card after either lost registration reply.
It can then leave a saved mapping pointing to a deleted message. This bot also skips the next poll
for that ticket while the claim is live, even if the request never reached the server.

In a duel with two simultaneous acceptances, the original can return the refusal before finishing
the simulation. The server here claims and finishes in one transaction. The successful reply can
come first. Independent interaction callbacks can also arrive in either order.

A lost notice acknowledgement leaves successful sends claimed until expiry. The bot releases claims on
definite failures before acknowledging the batch. An unanswered send keeps its claim.
A lost XP role receipt is not queued for a later attempt.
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

In step 15 of `pair-notices` the answer to a challenge also names what the defender wears. This is an answer of the
[server](../parts/people/CONTRACT.md) to the website. The bot does not see it.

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

Only posts by the READY user qualify for cleanup. Without that identity cleanup stops.
A filter made blank only by stripping U+FEFF matches nothing. Leading custom emoji may
precede punctuation, but reversing them can hide the ID. A following underscore can prevent
a match even after a hyphen. For ties within a millisecond, cleanup keeps the numerically
largest snowflake even where text order differs.

Each ticket ID occupies one literal URL segment, including any percent escapes.
Only string thread and reporter IDs count, even on a conflict read. Numeric IDs can lead to
an extra creation attempt or a missing invitation. A missing follow-up title leaves a blank line.
Status edits expect LF lines and update only the first matching display. CRLF can cause a short
replacement without buttons. The thread notice waits for the edit and can miss a closing thread.

## Game data visible in Discord

- Future regeneration times give zero elapsed time. A pre-1970 regeneration time fails the bank read,
  and a pre-1970 ticket in the selected batch fails the unposted list.
- Each new draw of a link code starts its own 15 minutes. A role receipt counts the committed update even
  if the link disappears before a second read could see it.
- The two minutes for a duel start after both player lookups. If both players fail validation,
  the challenger error takes priority. Acceptance checks the time at the start of the attempt,
  so an acceptance begun just before expiry can finish later.
- The XP date and ten-minute duplicate cutoff use the worker attempt time. A wait across midnight
  or the cutoff can change eligibility. Concurrent messages cannot both earn the last daily point.
- Ranks use integer XP before display rounding, so two large scores can look equal at different ranks.
  Casino totals use 64 bits and can rank players past the original signed 32-bit limit.
- Lookups share a catalogue snapshot per request, so a newly removed drop may still appear.
  Invalid recipes can show Unknown material or a null quantity.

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
A scalar in place of an object or list can also leave the reply open. A bodyless link success
shows Link failed. Missing labels can show blank names.
Profile titles and realms require strings, and only numeric rank totals appear beside positions.
Custom skill names use native word separators and uppercase the first Unicode scalar.
Waits use unsigned 64-bit minutes.

Missing command options act like empty strings. Rank warns, lookups miss and wiki searches
for empty text. Even a match requires a list of nonempty suggestions. Missing drop or zone
lists can look empty. Wiki requires titles and URLs even after five results or for off-site rows.
Link destinations use native trimming and one escape pass, which can drop trailing Unicode
space or leave a query apostrophe literal.

Preferences require known types and boolean flags. Invalid rows fail the initial menu or
give a saved-state follow-up on refresh. Missing or non-string notice names can be delivered
and acknowledged as blank. Turn notices need both counts. Grouping assumes unsigned integers
and can misplace commas on signed or fractional input.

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

## Local comparison calls

Optional non-string settings, including null, count as absent. Web addresses do not undergo
full international domain validation. A label starting with a combining mark can reach a link.
Null maps, lists and member inputs may select defaults in message, preference and welcome helpers.
The triage builder renders missing IDs and non-string titles, statuses, privacy, category and area as blank text.
The timestamp parser rejects hour 24 and compact offsets but accepts offset seconds.
Null and hour-24 triage dates show <t:NaN:f>. Non-string expiries use fallback text
and non-string player dates are omitted.

Truncation expects nonnegative limits. With everyone enabled even the supplied icon has
mass mentions neutralized. Duel bars default to ten cells on null, truncate positive
fractional widths and reject widths above 4,000 after conversion. Action and emoji
tables use explicit keys only, so inherited JavaScript names take the ordinary fallback.
