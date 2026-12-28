# People, mail, chat and the Arena

`onlinepeople::handles(&Route)` owns 33 signed-in HTTP routes under `/api/v1/friends`,
`/api/v1/chat/` and `/api/v1/pvp/`. The application gives `route(route, input, claims, id, seed)`
a checked request. It gets an action for this part or `Ok(None)` for another part.

## Friends and letters

Requests, acceptance, refusal, removal and directional blocks belong to accounts. Name search
escapes wildcard characters. If a part of a name fits several players, it finds one of them. Neither server
asks for an order, so the original can find another one. Lists and profiles show active characters and their presence.
A block removes friendships in both directions. Sending a letter requires distinct accounts,
an accepted friendship, no block in either direction and enough gold on the sending character.
The fee is `mail::PRICE`. Payment, insertion and trimming to 100 received and 50 sent letters
share a transaction. System mail is excluded from Sent. Pages hold 20 letters. A recipient
opening an unread letter marks it read. Deletion hides only that side until both sides delete it.
A page of letters or of the Arena's history whose first row has a number above 64 bits is empty. The original answers 500.

The worker locks players and banks in ID order. For pair writes, the roster includes players
from both accounts, resolved through the friendship, block or letter for requests by row ID.
All checks run against the locked state. Two simultaneous opposite requests leave one pending
row. A second removal sees a missing friendship. If a block wins the lock, no postage is taken.

## Chat

History verifies the room, excludes expired activity, applies the message filter and returns
the latest messages in chronological order with current titles. An NPC reaction is a write.
`onlinenews` records the first relevant unseen announcement for the player and NPC.

```rust
pub fn chat(socket: String, actor: Claims, event: String, value: Json,
            seed: u32) -> Option<Box<dyn Act + Send>>
```

The hub trims the text, removes controls and checks membership. The application limits
sends by player and channel type before asking the board. It submits the returned action
once for `chat:send`. Only sends create board writes. Other event names return `None`.

- The action rechecks the world, casino, current zone or guild channel. Clean text must
  contain 1 to 200 UTF-16 units. A saved player line in that channel within the past 2 seconds for world
  or 1 second otherwise also prevents a send. Room and rate errors reach only the sender.
  On commit the bridge delivers `chat:message` with any active title to `chat:CHANNEL`.
- The application handles `chat:pin` and `chat:unpin` directly through its read-only
  administrator lookup. It rejects a non-admin before checking fields. A valid pin emits
  `chat:pinned` with an ID and message. Unpin clears both fields. Pins are transient.
- The bridge calls `onlinepeople::set_online_players(&ids)` when the set of players with
  authenticated live sessions changes. The initial set is empty. No friend-specific socket
  event appears in the friends recording. Push and Discord are outside the server.

## Sparring and Arena

Spar checks the accepted friendship as the legacy endpoint does, using player IDs in the
account columns. It spends turns and sends the result by system letter. It leaves ratings alone.
If the friend has no character with that ID, the answer is 500 before anything is paid. The original takes
the 200 turns first and then fails.
Scout and challenge check activity lockout before field errors. Ratings are created on demand.
Bracket and turn refusals retain the applicable initialization writes. A challenge that moves
outside the bracket while waiting for the bank gets 409, also if the turns are too few. The original checks
the turns first and answers 400 then. Nobody pays in either case. The locked pair decides both ratings,
streaks and the match. Account roles from the database govern cooldown and rating exemptions.
Combat uses `onlinefighters` preparation and log mapping and the `pvp` kernel. The adapter
requires equipment and plans representable by the kernel. After a win against a human, the
attacker gets the saved result with status 200. Neither side receives quest, badge or guild
credit, matching the writes before the original failed. For a draw, a successful defence or
a fight against a bot, damage advances quests. Only wins count for guild contracts and
settlement comes last. The live result retains full precision.
The attacker's damage by skill contains the wounds that go on, each under the skill of the action that dealt it last.
The stored match and subsequent history responses use 16 significant digits for fractions.

The ladder considers only ratings inside the maximum expansion of 500 points on each side.
It widens in steps of 50 until ten opponents qualify or it reaches those bounds.
Match details are for participants only. Notification reads leave flags untouched. Acknowledgements
affect only the defender or scout target. Omitted IDs select all, empty match IDs select none
and empty scout IDs select all. `specs/Lib.antt` states the selector rule.

## Recording differences

- In `friends-request-mutual-race` the original saved both directions. Serial execution
  returns `ALREADY_PENDING` to the second sender. The later `friends-block-c-blocks-a`
  therefore removes one row.
- In `contended-spar` the original lost its bank update and returned 409. The board waits,
  initializes the skills and spends 200 turns. The subsequent `fight` starts with those
  skills and 200 fewer turns.
- In `challenge-revenge-b-vs-a` a saved victory returns 200. The original returned 500.
  In `race-challenge-c` both wins count toward rating and streak. The second match starts
  at the updated rating, which also appears when `notif-read-all-c` acknowledges the match.
  The bridge checks current zone membership. Three former listeners received the Gladiator
  announcement in the recording after leaving the zone.
- A page that a line has dropped from the room of a zone stays out when its player returns, until it asks for its rooms
  again. In the original it was never dropped and hears everything. The website asks at each change of the zone.
- In the tavern's `discover-neighbors` the actor receives the achievement before the discovery.
  All eight NPC reactions match, including repeated visits and expired announcements.
- In the shared rechecks, `opponent-moved` matches. The expedition's `round-advanced` matches
  its recorded refusal. The combat site's `abandon-in-progress` completes before abandonment (see battle).

## Checks

Build `//realm/online/parts/people/trials:people_trial` together with `online` and `standstill`
before running `trial/people.py ./online` in the disposable database. The trial checks simultaneous
requests and removals, delivery against a block, postage, folder limits, interrupted commits,
friendly duels (with too few turns, twice at once, against each other, beside the end of the friendship,
with a lost COMMIT), chat and NPC reactions, ladder expansion, rival challenges, privacy, notifications and guild wins.
