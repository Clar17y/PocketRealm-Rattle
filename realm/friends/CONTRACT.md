# Two local players, private campaigns and one Friends list

Bring the [Friends screen](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/components/screens/FriendsScreen.tsx), [friend operations](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/friendService.ts) and [blocking rules](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/services/blockService.ts) into the Rattle application. Two browser clients can play independently, find each other, send and answer a request, and see the same durable relationship after a restart.

## Local identities

Provide an explicit opt-in mode on loopback in a **separate private directory**. Leave the existing solo format, browsing and launch command unchanged. Reject a solo directory as a source of multiplayer identities. Never silently take ownership of a pre-existing player file. Use between two and 64 named local accounts with one character each, provisioned by the operator. Bind the roster to the saved world. Reject duplicate names ignoring ASCII case, invalid names, reordered identities, broken stores and partially missing active worlds.

A fresh one-use invitation admits one player. Use the operating system random source for the invitations, independent opaque session identifiers and form tokens. Do not use game randomness. Keep session material out of URLs, save files, ordinary gameplay responses, reports and diagnostic logs. The local operator must have a private way to hand over an invitation. Expire the session, invalidate it on logout, replacement or restart and permit a new invitation. Use a host-only HttpOnly and SameSite cookie scoped to the running world and check the current session's form token on every authenticated write. Keep the existing exact Host and Origin checks, request size and framing constraints and no-store responses. Fail closed on malformed or ambiguous credentials.

Authorize the player before opening a campaign page, action or read API. Check the authenticated owner, path and submitted player independently. A client cannot browse a directory of private saves, switch to another owner's character, select the solo character or mint an identity. Public search and relationship summaries reveal only the intended fields. One client closing, logging out or failing a request must leave the other playable.

This mode assumes a trusted host and operator. No real accounts, passwords, email, external identity service, public network listener or production migration. A person with access to the operator terminal or the private save directory is outside the isolation boundary.

## Friends and blocks

Search with a case-insensitive username fragment. Exclude the caller and anyone blocking the caller. Preserve the original first-match behavior with fixed local roster order. List incoming, outgoing, accepted and blocked relationships separately. Keep request identities stable across acceptance. A new request after removal must not inherit the old identity.

Match the actual services' error ordering. Reject self-requests including same-account cases, blocks in either direction, duplicate and reciprocal requests, more than twenty outgoing pending requests and more than fifty accepted friends at either end. Recheck the receiver and sender caps when accepting. The receiver alone can accept. Either participant can remove a pending request or an accepted friendship using the appropriate operation. A block is directional and idempotent. It removes any outstanding relationship between the two players atomically. Only the blocker can undo it. Unblocking restores no previous friendship.

## Storage and evidence

Use one writer and one shared revision for relationship mutations. Reject stale submissions without changing anything, including on retry after a lost reply. Preserve separate campaign revisions and limits. A social action can change only the shared record. A solo gameplay action can change only its owner's file. Require canonical bounded state, safe initialization and restart, no reused identity, successful persistence before publishing a change and fail-stop handling of uncertain writes. Reject damaged or contradictory records.

Check authorization and transitions against original service code on private fixtures, including boundary counts, stale forms, competing clients, direct refusal, duplicate acceptance, cancellation, blocking, session expiry and re-entry. Exercise the actual native HTTP server and filesystem. Test reads and writes before and after authentication, across users and after restart. Distinguish proved decisions, service parity, transport tests, storage guarantees and untested operational assumptions. Measure local costs. Shared combat, sparring, mail, guilds, public hosting and the production account lifecycle remain separate work.
