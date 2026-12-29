# Discord requests

The application checks a bot key or a player session, then the route fields.
Only the three player routes receive claims. Without `DISCORD_INTERNAL_API_KEY` the status read still works,
but the 29 bot routes and unlink stay hidden. The key also supplies the default link secret.
With neither secret, no code can be verified.
A well-formed claim gets 400 DISCORD_LINK_CODE_INVALID. The original returns 500 when the link secret is absent.
A separate `DISCORD_LINK_CODE_SECRET` can still validate outstanding codes while the bot is disabled.
The links, reads, search and duels modules dispatch to the [member package](member/CONTRACT.md).
Its contract covers the writes, snapshot reads and the limits of replay.

## Community experience

The bot supplies the guild and user. They need no player link. Each guild message can earn experience once.
An excluded profile, a matching fingerprint from the last ten minutes including the boundary, or a full daily
allowance gives no grant. The profile and event commit together. A role receipt checks the profile, guild
and user together and changes only the sync and update timestamps.

Chat locks the guild and message first. Grants and adjustments lock the guild and user before the
profile. Role receipts update the profile directly.
Even a first grant has a lock. This serializes duplicate messages and competing debits across processes.
The original can hit a uniqueness error on simultaneous first grants and tries contested debits up to
five times. Staff adjustments here use the locked balance. The audit records the request, the amount
applied and the old and new XP and levels. The response carries the requested amount. Adjustments leave
chat events and daily totals alone.
Overflow stops the write. A local database refusal rolls it back to a savepoint. Both lead to an
attempted failure audit.
Connection loss or a failed commit can prevent that audit.
A profile lock timeout returns 503 without a separate failure audit. A chat grant following a staff credit
uses the locked balance for the level and role decision, so it can grant a role the original missed.
Competing messages share the last daily point under lock. The worker checks time after transaction setup,
and deleting an excluded profile before that check can make a waiting message eligible.

## Support

A report requires an active link. The current character supplies the name and realm if available.
The creation event and ticket commit together. A configured [webhook](../../triage/CONTRACT.md) uses the triage queue after commit.
Polling includes unposted new and needs-info tickets from either source, with restricted summaries withheld.
Buttons lock the ticket first. The message ID must match any non-null ID on the ticket and any nonempty
ID in the mapping. Registering the same message again can change the guild and channel.
The original reporter stays with the mapping. Thread binding
accepts the same thread again. Archiving needs a mapping but no thread. A later rebind can change the
mapping status without clearing the archive time. Repeated ticket status leaves the history untouched.
Concurrent decisions build on the last committed status. Rejecting a reopened ticket gives it a new closure time.
The first mapping for a website ticket takes the active link at insertion, so an intervening unlink can leave
the reporter absent on later posts. A creation or update date before 1970 can fail an entire ticket or notice page.

## Notices

Preferences belong to the linked guild and user, with no character requirement. Enabling always re-arms.
Reading up to 50 pending events leaves them unchanged. An acknowledgement takes two lists of up to 100 IDs each.
Repeated IDs within a list count once. Any overlap between lists fails validation before a write.
Two empty lists return zero counts after validation without a board job.
The action locks both sets in ID order, then records
deliveries before failures. A permanent failure of the second step preserves deliveries. A lost connection
before commit can undo both groups together. The fifth failure ends polling. Late delivery still counts.

With a bot key the live scheduler checks delivered events older than 30 days and enabled turn preferences
on startup and at five-minute intervals from startup. Each scan deletes at most 10,000 old delivered notices and skips locked rows.
The scan time determines the retention cutoff and last firing time. The scan selects up to 100,000 enabled
preferences with active links in preference ID order. Serving more people requires paging the list.
Anyone after the first 100,000 gets no turn notice.
Each preference has its own transaction. It rechecks the link and active character and projects the turn
bank without writing it. Regeneration and Champion status use the time the preference row is locked,
never earlier than the scan time. A new notice and disarming commit together. A
duplicate episode still disarms the preference and updates the firing time. Below cap the
preference arms again. A full board defers remaining work to the next scan.
Without a bot key these scans rest. The original scans without one too (`apps/api/src/index.ts:89-92`), so there an
alert can arm again and old delivered events disappear while the bot is switched off.
The menu reads the link and choices together. Each job checks the current preference under lock,
so disabling an alert after selection can still suppress it.

The strict desk and triage libraries cover grant limits and card formatting. The turn projection and
armed decision use the existing rules. The database trial and Discord recordings check SQL, concurrency,
HTTP responses and forwarding. These effects have no formal parity proof.
