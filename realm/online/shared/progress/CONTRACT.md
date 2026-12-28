# Counters, quests, achievements and action logs (`onlineprogress`)

All functions use the caller's transaction and expect the player's lock from the worker. Contracts of a guild are not in
here. The same call for a contract goes into `onlinesettle::Dues`.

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

`track` advances every active quest of this kind, and a prefix quest only for its own prefix. A quest that reaches its
target stops there and is completed at the action's time. The answer lists the quests in the order of their rows. An
amount of zero does nothing.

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
- `check` can read the four statistics of a guild, but it doesn't lock the guild. After a change of a guild
  `onlinesettle` checks all members.
- `announce` writes in this order: first one row in `activity_logs` for each achievement of all players. Then for each
  player and achievement the event `achievement_unlocked` to the player, followed by the line in the zone's chat if the
  player is in a zone. `onlinenews` keeps the 60 seconds, so of several achievements only the first gets a line.
- `emit` is `announce` for one player.
- `crown_group` uses the same category mapping as the crown counters. Guild categories have no player badge.

## Logs

`log` adds one row to `activity_logs` and returns it. `admin_audit` adds a row of the type `admin_action` without turns.
Its `action` comes first, a field with that name in the details replaces the value.

## Checks

The unit tests compare all achievements and quest templates with the kernels and cover the names and sums of the
counters. `bin/progress_trial`, started by `trial/awards.py`, checks prefix quests, counters, families,
the 60 seconds and the audit against real tables. It checks that a guild with a matching contract stays
unchanged. Two defender victories advance the win and damage quests to completion with one personal
badge notification. The damage counter stops at 25 after hits of 4 and 42.

Activity logs, admin audit details, duel histories, expedition logs and season overrides round
fractional JSON numbers to 16 significant digits, including nested lists and objects. The response
keeps the unrounded values. Use `stored` for a serialized copy and `shorten` only on storage data.
