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

## Support

A report requires an active link. The current character supplies the name and realm if available.
The creation event and ticket commit together. A configured [webhook](../../triage/CONTRACT.md) uses the triage queue after commit.
Polling includes unposted new and needs-info tickets from either source, with restricted summaries withheld.
Buttons lock the ticket first. The message ID must match any non-null ID on the ticket and any nonempty
ID in the mapping. Registering the same message again can change the guild and channel.
The original reporter stays with the mapping. Thread binding
accepts the same thread again. Archiving needs a mapping but no thread. A later rebind can change the
mapping status without clearing the archive time. Repeated ticket status leaves the history untouched.

## Notices

Preferences belong to the linked guild and user, with no character requirement. Enabling always re-arms.
Reading up to 50 pending events leaves them unchanged. An acknowledgement takes two lists of up to 100 IDs each.
Repeated IDs within a list count once. Any overlap between lists fails validation before a write.
The action locks both sets in ID order, then records
deliveries before failures. A permanent failure of the second step preserves deliveries. A lost connection
before commit can undo both groups together. The fifth failure ends polling. Late delivery still counts.

With a bot key the live scheduler checks delivered events older than 30 days and enabled turn preferences
on startup and every five minutes. Each scan deletes at most 10,000 old delivered notices and skips locked rows.
Each preference has its own transaction. It rechecks the link and active
character and projects the turn bank without writing it. A new notice and disarming commit together. A
duplicate episode still disarms the preference and updates the firing time. Below cap the
preference arms again. A full board defers remaining work to the next scan.

The strict desk and triage libraries cover grant limits and card formatting. The turn projection and
armed decision use the existing rules. The database trial and Discord recordings check SQL, concurrency,
HTTP responses and forwarding. These effects have no formal parity proof.
