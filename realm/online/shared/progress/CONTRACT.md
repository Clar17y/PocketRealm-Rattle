# Counters, quests, achievements and action logs (`onlineprogress`)

Database calls use the caller's transaction. The worker locks players for personal updates.
Guild announcements can include other members without locking them. Put contract progress in `onlinesettle::Dues`.

```rust
pub fn track(tx: &mut Tx<'_>, player: &str, kind: &str, amount: u32, metadata: &Metadata) -> Work<Vec<Json>>
pub fn count(tx: &mut Tx<'_>, player: &str, counters: &[(&str, u32)]) -> Work<()>
pub fn achieve(tx: &mut Tx<'_>, player: &str, counters: &[(&str, u32)], stat_keys: Option<&[&str]>,
    families: &[String], live: &mut Vec<Live>) -> Work<()>
pub fn check(tx: &mut Tx<'_>, player: &str, stat_keys: &[&str], family_id: Option<&str>) -> Work<Vec<Achievement>>
pub fn emit(tx: &mut Tx<'_>, player: &str, achievements: &[Achievement], live: &mut Vec<Live>) -> Work<()>
pub fn announce(tx: &mut Tx<'_>, unlocked: &[(String, Vec<Achievement>)], live: &mut Vec<Live>) -> Work<()>
```

## Quests

`track` advances active quests of this kind. A prefix quest requires a match only if `filter_value` is nonempty.
A quest that reaches its target stops there and is completed at the action's time. Updates follow the query's
unspecified row order. An amount of zero does nothing.
`Quests` holds the quests of one action over several such steps and saves each changed quest once. `track` is one step,
saved at once.

## Counters

- `count` adds to `player_stats` by the original's names, all with one statement and one time. It creates a missing row.
  Zeros alone write nothing.
- The 13 names are in `COUNTERS`. Another name is `Fault::BadRow`. The largest amount of gold ever held is a maximum and
  no counter, so its owner writes it.

## Achievements

- `achieve` does one step of the original for one player: count, check, then announce everything together. Without
  `stat_keys` it checks the names of the counters, also those with a zero. An empty list checks only the families.
- `check` reads the values after the counting. It goes through the names in the caller's order, then the family, and
  inserts each achievement that is reached and missing. It returns only what this action has inserted.
- `check` can read the four guild statistics without locking the guild. `onlinesettle` checks all members when the
  guild gains a level, finishes a contract or receives dues with `joined` set.
- `announce` writes in this order: first one row in `activity_logs` for each achievement of all players. Then for each
  player and achievement the event `achievement_unlocked` to the player, followed by the line in the zone's chat if the
  player is in a zone. In `onlinenews` the first saved line starts 60 seconds of silence. A busy
  lock or prior silence can suppress every line. A refused insert leaves later lines a chance.
- `emit` is `announce` for one player.
- `crown_group` uses the same category mapping as the crown counters. Guild categories have no player badge.

## Logs

`log` adds one row to `activity_logs` and returns it. `admin_audit` adds a row of the type `admin_action` without turns.
Its `action` comes first, a field with that name in the details replaces the value.

## Checks

The unit tests compare all achievements and quest templates with the kernels and cover the names and sums of the
counters. `bin/progress_trial`, started by `trial/awards.py`, checks prefix quests, counters, families,
the 60 seconds and the audit against real tables. It checks that a guild with a matching contract stays
unchanged. Two simulated wins complete the win and damage quests and produce one personal badge notification.
The damage counter stops at 25 after hits of 4 and 42.

Activity logs, admin audit details, duel histories, expedition logs and season overrides round
fractional JSON numbers to 16 significant digits, including nested lists and objects. Season creation returns
the rounded overrides. Duel and automatic expedition replies keep the original rolls.
Use `stored` for a serialized copy and `shorten` only on storage data.

## Ranking sources

`scores` selects the same fixed SQL expressions as the weekly boards. The caller validates the category,
replaces the category placeholder with a parameter number and binds its value. The text never includes player input.
