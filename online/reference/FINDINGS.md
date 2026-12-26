# What the website actually sees

These observations describe the [pinned server](https://github.com/Clar17y/PocketRealm/tree/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src).
They are useful when deciding whether a difference is an intentional fix. The comparator
does not convert failures to successes or assume a refusal rolled back a transaction.

## Mail and sparring

The original [web client](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/web/src/lib/api/friends.ts#L122)
sends `recipientId`, `subject` and `body`. The [handler](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/apps/api/src/routes/friends.ts)
passes only those fields to the mail service. The `friend_mails` table has a postage amount
and no gift columns.

In `gifts/attempted-gold-and-item-gifts`, two senders add `giftGold` and `giftItemId`,
respectively. Both get 200. The database delta consists of two mail inserts and two gold
deductions of 25, from 20,000 to 19,975 each. Neither the recipient's gold nor ownership of
the item changes. The next three requests inspect the recipient and both inventories.
In `friends/friends-mail-last-postage` the same sender has exactly 25 gold. One message
succeeds and one returns `INSUFFICIENT_GOLD`.

A registered account and its player have different IDs. The original spar validator
looks for a player ID in columns holding account IDs. The distinct-ID case returns 404
even with an accepted friendship. `spar/fight` uses aligned synthetic IDs to exercise
the successful path. The same fixture covers a block, recovery and insufficient turns.

## Writes despite failure

* Both guild specialization mutations return 500 after updating the guild and its log.
  The service returns the full guild including `xp`, a JavaScript BigInt that the original
  Express JSON serializer cannot encode. Each failure is followed by a check of the
  persistent state. These are the two routes without a recorded 2xx.
* In `pvp/challenge-revenge-b-vs-a` the match and rating changes commit. An achievement
  update then tries to write `pvpWins`, which the original Prisma model does not accept.
  The client gets `INTERNAL_ERROR`. A normal challenge also has a successful recording.
* The recording for unreadable manual combat sessions uses a Redis list where the
  original expects a string. Both start and round return 503 `COMBAT_SESSION_UNAVAILABLE`.
  Removing the bad key lets the next start succeed.
* The seed omits the advertised Vanguard Gauntlets template. The expedition shop returns
  `TEMPLATE_NOT_FOUND`. A separate setup inserts a template for the advertised item, then
  exercises the real purchase and token deduction.
* `expedition/expedition-no-room-auto` returns `NO_ROOM` after clearing the next-round
  timestamp. `recovery/decayed` returns `NODE_DEPLETED` after removing the resource node.

## Concurrency

In `guild/guild-upgrade-treasury-race` two players reserve distinct 5,000-turn upgrades
against the same 5,000-turn treasury. Both returned 200. The resulting guild row held
**−5,000 turns**. Treat this as an accounting defect when assessing intentional changes.

Different schedules can give different replies or committed rows even with the same time
and random draws. Two concurrent Arena challenges against the same defender can leave
different final ratings. A guild project contribution or the final postage charge may go
to either caller. Concurrent roulette bets can appear in different orders. The matrix
lists each batch and its captured outcome. A replay compares the complete responses,
live deliveries and row changes and reports differences even if the original can also
produce them. Do not discard a difference simply because the request was concurrent.

In `rechecks`, the defender's rating moves between the challenge's admission check
and its transactional recheck. The original returns 409 `OUT_OF_BRACKET`, distinct
from 400 for a target already outside the bracket. Advancing an expedition between
reads produces 409 `CONCURRENT_MODIFICATION`. A concurrent abandonment after the
initial site read produced 409 `ENCOUNTER_SITE_UNAVAILABLE`. Failing before the
initial read instead produces 404.

## Scope of refusal coverage

The driver discovers the mounted methods and routes from Express. It separately tests
absent and invalid tokens, ordinary users on admin routes, ended and unavailable seasons,
malformed paths and bodies, endpoint and global rate limits, and specific business states.
The route matrix counts the literal outcomes. See the case JSON for distinct messages that
share a code, such as validation errors.

The [source scanner](refusals.cjs) is an additional checklist. See the [audit notes](REFUSALS.md). It traces literal errors
through statically resolved calls in the original TypeScript. Some potential errors cannot
be returned by the caller. For example, a Zod minimum rejects a nonpositive quantity
before inventory or turn services run. A guild operation asks for one role threshold
even though the helper handles both. The database rejects invalid item rarities. Some
shared helper failures are caught, and missing built-in constants or exhausted conflict
retries require conditions outside an ordinary request. This suite does not claim every
such branch has executed. In particular, a 409 from one type of race is not evidence of
every possible concurrent refusal on every route.
