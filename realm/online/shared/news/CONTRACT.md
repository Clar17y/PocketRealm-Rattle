# What the server says in the chat (`onlinenews`)

Database operations use the caller's transaction. Announcements append messages to `live` for delivery after commit. The
texts and limits come from the pure crate `newspure` in `pure/`.

```rust
pub fn system(tx: &mut Tx<'_>, channel_type: &str, channel_id: &str, message: &str, activity: bool,
    live: &mut Vec<Live>) -> Work<()>
pub fn activity(tx: &mut Tx<'_>, item: &Activity, live: &mut Vec<Live>) -> Work<()>
pub fn is_blocked(tx: &mut Tx<'_>, blocker: &str, blocked: &str) -> Work<bool>
```

- Each system line or activity has its own savepoint. A permanent database refusal drops that line, including
  its cooldown, message, activity and live event. The action continues. Private achievement notifications remain.
  Player chat uses the ordinary transaction and still reports a failed save.
- `system` adds one row to `chat_messages` and sends `chat:message` to the room `chat:CHANNEL`. A text ends after 200
  UTF-16 units, in the table and in the message.
- `activity` announces an event in the world or in one zone. For a player it must first write `rattle.cooldowns`.
  Each announcement writes `chat_messages` and then `chat_activities`. The last row expires after 48 hours.
- An unknown event, or an event for a zone without its ID, is `Fault::BadRow`.
- A rare loot announcement chooses the highest rarity among named drops of at least rare quality.
  The first drop at that rarity supplies the name, template ID and quantity.
- `is_blocked` follows the accounts of both players. Blocks have a direction, and a missing player blocks nobody.
- With a configured bot key, `notify_player` writes a Discord event for an opted-in active link of the player's
  account. The character need not be active. Scheduled and administrator boss spawns
  notify all opted-in active links. Player discoveries send no Discord notice.
  A permanent refusal of a notice rolls back only that step. A rollback of the action removes every new event.
  No key means no query and no event. These writes never contact Discord. The bot polls the
  [pending list](../../parts/discord/CONTRACT.md#notices). Browser push has separate preferences and delivery.
  Targeted messages and boss broadcasts read links and preferences together, so a later link cannot use
  a withdrawn opt-in. Even with no recipients the insert needs a write lock on the outbox.
  A conflicting table lock can time out and roll back the game action.

## One line in 60 seconds

- A player gets one line for each kind of event in 60 seconds. Within that time `activity` writes nothing and sends
  nothing. An event without a player has no limit.
- The end of the silence is a row in `rattle.cooldowns` with the key `chat_activity:PLAYER:KIND`, in milliseconds of the
  action's clock `tx.now`. At exactly 60,000 ms the row still blocks the next line if it exists.
  Hourly cleanup can delete it at that instant.
- The row belongs to the action. A rollback undoes the silence and the line together. A
  committed refusal can keep both. The original keeps
  such a key in Redis, on Redis's own clock.
- An action holding a guild lock may announce for a member whose own action is waiting for that guild.
  If the advisory lock for the player and event kind is busy, `activity` drops the line without waiting for the lock.
  This can happen even if the holder is still on cooldown or later rolls back.
- `trial/receipts.sql` creates the table. The application checks for it at startup. Rows whose time has
  passed have no effect and can be deleted at any time.
- Whoever resets the game's tables for a comparison has to empty this table as well, like Redis for the original.
  Otherwise the silence goes on, and with a clock that stands still it never ends.

## Player messages and reactions

`save_message` stores a player line of up to 200 UTF-16 units. The caller checks access,
cleans the text, enforces the rate limit and queues the event. `push_title_fields` appends
known titles. `set_online_players` replaces the in-process set queried by `is_online`.

`get_npc_activity_reaction(tx, player_id, npc_key)` checks up to 200 announcements created in the last 48 hours
and expiring now or later. Both cutoffs are inclusive. It sorts by creation time and ID, both descending.
The window is taken before excluding prior reactions. It returns a line only after inserting
a new reaction for this player, NPC and activity. A rollback makes it available again.

## Checks

The unit tests cover rooms, texts and the length. `trial/awards.py` checks a silent second at exactly 60,000 ms and the
next line one millisecond later. `trial/settle.py` checks a second member within the minute, and an announcement for a
member who is waiting for the guild. [discord_desk.py](../../trial/discord_desk.py) checks the notice
recipients and the game action after a refused notice insert.
