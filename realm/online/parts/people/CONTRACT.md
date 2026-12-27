# People, mail, chat and the Arena

`onlinepeople::handles(&Route)` owns 33 signed-in HTTP routes under `/api/v1/friends`,
`/api/v1/chat/` and `/api/v1/pvp/`. The application gives `route(route, input, claims, id, seed)`
a checked request. It gets an action for this part or `Ok(None)` for another part.

## Friends and letters

Requests, acceptance, refusal, removal and directional blocks belong to accounts. Name search
escapes wildcard characters. Lists and profiles show active characters and their presence.
A block removes friendships in both directions. Sending a letter requires distinct accounts,
an accepted friendship, no block in either direction and enough gold on the sending character.
The fee is `mail::PRICE`. Payment, insertion and trimming to 100 received and 50 sent letters
share a transaction. System mail is excluded from Sent. Pages hold 20 letters. A recipient
opening an unread letter marks it read. Deletion hides only that side until both sides delete it.

The worker locks players and banks in ID order. For pair writes, the roster includes players
from both accounts, resolved through the friendship, block or letter for requests by row ID.
All checks run against the locked state. Two simultaneous opposite requests leave one pending
row. A second removal sees a missing friendship. If a block wins the lock, no postage is taken.

## Chat

History verifies the room, excludes expired activity, applies the message filter and returns
the latest messages in chronological order with current titles. An NPC reaction is a write.
`onlinenews` records the first relevant unseen announcement for the player and NPC.

```rust
pub fn chat(socket: String, actor: Claims, event: String, value: Json, seed: u32,
            confirmed_admin: bool) -> Option<Box<dyn Act + Send>>
```

For a checked `Effect::Chat`, submit the returned action once through the board. Deliver
`Done.live` through the bridge after commit. Unknown events return `None`. Keep the hub's
room membership checks. Supply the application's current database role decision for pins
and false for sends. The role in the claims is display data only. The hub trims text before removing controls.

- `chat:send` checks world, casino, current zone or guild, cleans text and accepts 1 to
  200 UTF-16 units. It checks saved player messages per actor and channel type in the last
  2 seconds for world or 1 second otherwise. A successful send saves a message and emits
  `chat:message` with any active title to `chat:CHANNEL`. Room and rate errors reach the sender.
- `chat:pin` and `chat:unpin` reject a non-admin before checking fields. A valid pin emits
  `chat:pinned` with an ID and message. Unpin clears both fields. Pins are transient.
- Call `onlinepeople::set_online_players(&ids)` on a change to the set of players with
  authenticated live sessions. The initial set is empty. No friend-specific socket event
  appears in the friends recording. Push and Discord are outside the server.

The application currently handles live chat directly. Its socket replay exercises that path.
It still needs to publish presence and use the part's action for live title enrichment.
The separate `people_trial` binary submits chat actions directly to the board. It tests
the hub-to-part interface with supplied presence snapshots, including a disconnect.

## Sparring and Arena

Spar checks the accepted friendship as the legacy endpoint does, using player IDs in the
account columns. It spends turns and sends the result by system letter. It leaves ratings alone.
Scout and challenge check activity lockout before field errors. Ratings are created on demand.
Bracket and turn refusals retain the applicable initialization writes. A challenge that moves
outside the bracket while waiting for the bank gets 409. The locked pair decides both ratings,
streaks and the match. Account roles from the database govern cooldown and rating exemptions.
Combat uses `onlinefighters` preparation and log mapping and the `pvp` kernel. The adapter
requires equipment and plans representable by the kernel. Damage advances quests. Only wins
count for guild contracts and settlement comes last.

The ladder considers only ratings inside the maximum expansion of 500 points on each side.
It widens in steps of 50 until ten opponents qualify or it reaches those bounds.
Match details are for participants only. Notification reads leave flags untouched. Acknowledgements
affect only the defender or scout target. Omitted IDs select all, empty match IDs select none
and empty scout IDs select all. `specs/Lib.antt` states the selector rule.

## Recording differences

- Mutual requests serialize. The original saved both directions, changing later list or block
  rows. Two presence fields stay false until the hub publishes its snapshot.
- A contended spar can succeed where the original lost its bank update and returned 409.
  This moves initialization and spending to the earlier step. A won revenge returns 200
  after saving. Concurrent wins against two attackers keep both rating changes and streaks.
- Live combat results keep full precision. Match history uses the original driver's 16
  significant digits. Storage preserves an exact live number when the conversion would
  move it by one representable step. Larger changes follow the driver's conversion.
  A read acknowledgement can show that same stored difference before and after setting the flag.
- In the concurrent Arena challenges the recording sends the Gladiator announcement to three
  sockets whose players have already left the zone. The bridge checks current membership.
- In the tavern series, exploration sends an achievement and a discovery in a different order.
  The reaction routes return the same lines, including repeated visits and expired announcements.
  The other differing rechecks concern expedition and combat site resolution.

## Checks

Build `//realm/online/parts/people/trials:people_trial` together with `online` and `standstill`
before running `trial/people.py ./online` in the disposable database. The trial checks simultaneous
requests and removals, delivery against a block, postage, folder limits, interrupted commits,
chat and NPC reactions, ladder expansion, rival challenges, privacy, notifications and guild wins.
