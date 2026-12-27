# What the server says in the chat (`onlinenews`)

All functions use the caller's transaction. They append messages to `live`, which the worker sends after the COMMIT. The
texts and limits come from the pure crate `newspure` in `pure/`.

```rust
pub fn system(tx: &mut Tx<'_>, channel_type: &str, channel_id: &str, message: &str, activity: bool,
    live: &mut Vec<Live>) -> Work<Message>
pub fn activity(tx: &mut Tx<'_>, item: &Activity, live: &mut Vec<Live>) -> Work<()>
pub fn is_blocked(tx: &mut Tx<'_>, blocker: &str, blocked: &str) -> Work<bool>
```

- `system` adds one row to `chat_messages` and sends `chat:message` to the room `chat:CHANNEL`. A text ends after 200
  UTF-16 units, in the table and in the message.
- `activity` announces an event of the original's list, in the world or in one zone. The order of the rows is
  `rattle.cooldowns`, `chat_messages`, `chat_activities`. The last row expires after 48 hours.
- An unknown event, or an event for a zone without its ID, is `Fault::BadRow`.
- `is_blocked` follows the accounts of both players. Blocks have a direction, and a missing player blocks nobody.
- `notify_player` does nothing. Push and Discord are out of scope.

## One line in 60 seconds

- A player gets one line for each kind of event in 60 seconds. Within that time `activity` writes nothing and sends
  nothing. An event without a player has no limit.
- The end of the silence is a row in `rattle.cooldowns` with the key `chat_activity:PLAYER:KIND`, in milliseconds of the
  action's clock `tx.now`. The next line is possible after more than 60,000 ms, not at exactly 60,000.
- The row belongs to the action. If the action fails, the silence is undone together with the line. The original keeps
  such a key in Redis, on Redis's own clock.
- An announcement never waits. `activity` only tries the lock for player and kind. An action that holds a guild also
  announces for other members, and one of them may just be waiting for that guild. Whoever has the lock speaks in this
  minute, so the other announcement is dropped, as it would be within the 60 seconds.
- `trial/receipts.sql` creates the table. An older installation gets it with its first activity. Rows whose time has
  passed have no effect and can be deleted at any time.
- Whoever resets the game's tables for a comparison has to empty this table as well, like Redis for the original.
  Otherwise the silence goes on, and with a clock that stands still it never ends.

## Checks

The unit tests cover rooms, texts and the length. `trial/awards.py` checks a silent second at exactly 60,000 ms and the
next line one millisecond later. `trial/settle.py` checks a second member within the minute, and an announcement for a
member who is waiting for the guild.
