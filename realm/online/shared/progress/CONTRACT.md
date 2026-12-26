# Shared progress service

`onlineprogress` runs inside the caller's database transaction and implements quest and guild
contract progress, achievement checks and broadcasts, activity logs and admin audits.

## Promises

- `track` ignores non-positive amounts. When the action type matches an active weekly guild
  contract for the player's guild, it increments progress and, on completion, transitions the
  contract once (`status='active'`), awards guild treasury turns, renown and XP (via
  `guildworks::gain`), writes guild logs and checks member guild achievements. It then updates
  each matching active quest (enforcing prefix filters when present), clamps completed quests to
  `target_value` with `completed_at = tx.now`, and returns `QuestProgressUpdate` objects in row
  order.
- `check` resolves derived stats, `player_stats` counters, guild stats, crown group counts and
  optional mob-family kill counts across all 55 `badges` metrics, checks candidates in caller
  `stat_keys` order followed by `family_id`, and inserts newly unlocked achievements with
  `ON CONFLICT DO NOTHING RETURNING`.
- `emit` writes all `activity_logs` rows (`activity_type='achievement'`) before queueing live
  messages. For each achievement it queues `achievement_unlocked` to the player room and, when the
  player is in a zone and no `chat_activities` achievement row was posted for that player within
  the past 60,000 ms, inserts `chat_messages` and `chat_activities` (48-hour expiry) and queues
  `chat:message` to `chat:zone:<zoneId>`.
- `log` inserts one row into `activity_logs` and returns the created record.
- `admin_audit` writes an `activity_logs` entry (`activity_type='admin_action'`, `turns_spent=0`)
  with `{ "action": action, ...details }`.

## Checks

- Unit tests (`onlineprogress_test`) verify all 155 badge definitions map to valid stat/family
  metrics, all 15 quest templates match the `quests` kernel, and guild XP leveling matches the
  formula.
- Real PostgreSQL 16 trial (`bin/progress_trial` via `realm/online/trial/awards.py`) exercises
  partial and completed prefix/kill quests, guild contract completion with guild XP level-up and
  member achievement unlock, multi-achievement `check`/`emit` with 60-second chat cooldown, `log`
  and `admin_audit`.
