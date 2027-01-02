# People, mail, chat and the Arena

`onlinepeople::handles(&Route)` owns 33 signed-in HTTP routes under `/api/v1/friends`,
`/api/v1/chat/` and `/api/v1/pvp/`. The application gives `route(route, input, claims, id, seed)`
a checked request. It gets an action for this part or `Ok(None)` for another part.

## Friends and letters

Requests, acceptance, refusal, removal and directional blocks belong to accounts. Name search
escapes wildcard characters. It excludes your account and accounts that blocked you.
It sets `player` to one substring match or `null`. Neither server specifies an order, so their choices can differ.
The friends list and friend profiles show active characters and their online status.
A block removes friendships in both directions. Sending a letter requires distinct accounts,
an accepted friendship, no block in either direction and enough gold on the sending character.
The fee is `mail::PRICE`. Payment, insertion and trimming to 100 received and 50 sent letters
share a transaction. System mail is excluded from Sent. Pages hold 20 letters. A recipient
opening an unread letter marks it read. Deletion hides only that side until both sides delete it.
Mail and Arena history return an empty page if the offset exceeds the signed 64-bit range.
The original passes the offset to Prisma. Commit 2097ee21 reports a 500 for oversized pages.

The worker locks players and banks in ID order. Friendship, block and mail writes and spars include players from
both accounts, found through the row for requests by ID. Arena contests use player IDs.
A challenge checks the bracket both before and after locking. Two simultaneous opposite requests leave one pending
row. A second removal sees a missing friendship. If a block wins the lock, no postage is taken.

## Chat

History verifies the room, excludes expired activity, applies the message filter and returns
the latest messages in chronological order with current titles. An NPC reaction is a write.
`onlinenews` searches the newest 200 unexpired announcements from the last 48 hours.
It records the first relevant announcement with no previous reaction for that player and NPC.

```rust
pub fn chat(socket: String, actor: Claims, event: String, value: Json,
            seed: u32) -> Option<Box<dyn Act + Send>>
```

The hub limits events per player before any lookup. It trims text and strips controls except `\t`, `\n` and `\r`.
It checks membership through the board. The app then limits sends by player and channel type.
It submits the write once for `chat:send`. Other event names return `None`.

- The action rechecks the world, casino, current zone or guild channel. Clean text must
  contain 1 to 200 UTF-16 units. A saved player line in that channel within the past 2 seconds for world
  or 1 second otherwise also prevents a send. Room and rate errors reach only the sender.
  After commit the app queues `chat:message` with any active title for `chat:CHANNEL`.
- The application handles `chat:pin` and `chat:unpin` directly through its read-only
  administrator lookup. It rejects a non-admin before checking fields. A valid pin emits
  `chat:pinned` with an ID and message. Unpin clears both fields. Pins are transient.
- The bridge calls `onlinepeople::set_online_players(&ids)` when the set of players with
  authenticated live sessions changes. The initial set is empty. No friend-specific socket
  event appears in the friends recording. The server stores push subscriptions and reads Discord links.
  With push enabled a scout names the signed-in player and notifies the target, even on a self-scout.
  A challenge notifies the defender with the match ID. With the bot key set, both actions can also
  queue a Discord notice. If the attacker beats another player, the original sends neither. This server does.
  Friendly spars send the defender a system letter only.
  An unread match or scout dated before 1970 can fail its page while still counting as unread.
  Acknowledgements write only unread rows, so repeating one skips rows already marked read.

## Sparring and Arena

Spar finds the accepted friendship by the account of the attacker and fights the active character of the other one.
The original looks for player IDs in the account columns and so finds nobody. This is [one of the repairs](../../REPAIRS.md#friends-can-spar).
If the friend begins to play a new character while the spar waits for the locks, it starts again with that one.
It spends turns and sends the result by system letter. It leaves ratings alone.
The prices of all four actions and the K-factor of the ratings are [shared numbers](../../NUMBERS.md#what-actions-cost).
On a draw, the letter tells the defender that the attacker lost, as in the original.
The answers of a spar and of a challenge name what the opponent wears in `defenderGear`, from the slot to the name of the item.
A broken item is in it, an empty slot is not. The website draws the opponent with it. The original has no such field,
but a later version of it has the same one.
Scout and challenge check activity lockout before field errors. Ratings are created on demand.
Bracket and turn refusals retain the applicable initialization writes. A challenge that moves
outside the bracket while waiting for the bank gets 409, also if the turns are too few. The original checks
the turns first and answers 400 then. Nobody pays in either case. The locked pair decides both ratings,
streaks and the match. Account roles from the database govern cooldown and rating exemptions.
For an unarmed Arena attacker, the reply and saved match group weapon damage and costs
under the strongest combat skill. The displayed style stays melee.
Combat uses `onlinefighters` preparation and log mapping and the `pvp` kernel. The adapter
requires equipment and plans representable by the kernel. After every fight the damage of each
side advances its quests. A win also counts for achievements, quests and the contract of the winner's guild,
even [against another player](../../REPAIRS.md#beating-another-player-counts). Settlement comes last.
The live result retains full precision.
The attacker's damage by skill contains the wounds that go on, each under the skill of the action that dealt it last.
The stored match and subsequent history responses use 16 significant digits for fractions.

The ladder looks up to 500 points beyond each end of the base bracket.
It widens in steps of 50 until ten opponents qualify or it reaches those bounds.
Match details are for participants only. Notification reads leave flags untouched. Acknowledgements
affect only the defender or scout target. Omitted IDs select all, empty match IDs select none
and empty scout IDs select all. `specs/Lib.antt` states the selector rule.

## Recording differences

- In `friends-request-mutual-race` the original saved both directions. Serial execution
  returns `ALREADY_PENDING` to the second sender. After `friends-decline-pending`,
  `friends-block-c-blocks-a` removes one friendship in the original and none here.
- In `contended-spar` the original lost its bank update and returned 409. The board waits,
  initializes the skills and spends 200 turns. The subsequent `fight` starts with those
  skills and 200 fewer turns.
- The recordings have no `defenderGear`, so every answer of a challenge or a spar differs in this field.
  In `later-costs` and `later-attributes` of later versions only chests differ as well.
- In `friends` the original answers three spars of real friends with 404. Here the first ends with `IS_RECOVERING`, the second
  with `INSUFFICIENT_TURNS`, and the third is a fight. Its letter is then in the mailbox of the friend and counts as unread.
- In `found-fights` the IDs of two players are also those of two befriended accounts that belong to others. The original lets these
  players spar. Here they get 404.
- In `walk-crowd-5` and `walk-crowd-9` four of the spars that the original refuses become fights. Later steps show their letters
  and 200 fewer turns. `walk-fights-1` gives each player an account with the same ID, so the original finds the friends there too.
- In `challenge-revenge-b-vs-a` a saved victory returns 200. The original returned 500.
  A saved human victory in `push-matches` also returns 200 where the original returned 500.
  Both have the [credit and the notices](../../REPAIRS.md#beating-another-player-counts) of every other fight.
  So the achievement Gladiator comes with the victory in `winner` and no longer with the later one in `beat-bot`.
  In `race-challenge-c` both wins count toward rating and streak. The second match starts
  at the updated rating, which also appears when `notif-read-all-c` acknowledges the match.
  The bridge checks current zone membership. The original sent Gladiator announcements to former listeners
  three times in `race-challenge-c`, twice in `push-arena` and once each in `push-expired` and `push-pvp`.
- A listener removed from a zone room must refresh membership even after returning to the zone.
  The original checks membership for player messages, pins and unpins but skips this check for activity announcements.
  A connected, signed-in page sends `chat:switch-zone` when it enters a new zone.
- In the tavern's `discover-neighbors` the actor receives the achievement before the discovery.
  All eight NPC reactions match, including repeated visits and expired announcements.
- In the shared rechecks, `opponent-moved` matches. The expedition's `round-advanced` matches
  its recorded refusal. The combat site's `abandon-in-progress` completes before abandonment (see battle).

## Checks

Build `//realm/online/parts/people/trials:people_trial`, `online` and `standstill`. In the
lab's run directory, put `people_trial` in `bin/` and both servers side by side. Run
`python3 people.py ./online` against the disposable database. The trial checks simultaneous
requests and removals, delivery against a block, postage, folder limits, interrupted commits,
friendly duels (with too few turns, twice at once, against each other, beside the end of the friendship,
with a lost COMMIT, with each refusal and with a friend who changes the character), what an opponent wears,
chat and NPC reactions, ladder expansion, rival challenges, privacy, notifications and guild wins.
