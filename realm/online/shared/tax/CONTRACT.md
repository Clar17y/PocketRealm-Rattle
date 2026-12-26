# Contract: `onlinetax`

Shared transaction service for guild tax, turn spends with tax, guild modifiers, experience, activity logs, achievements and role checks.

## Promises

- **Signatures**: All public types and functions keep the signatures of the shared-service cut (`Rate`, `Tax`, `Spend`, `Modifiers`, `Role`, `Membership`, `Level`, `rate`, `inflated_cost`, `effective_turns`, `info`, `apply`, `spend`, `modifiers`, `guild_id`, `add_xp`, `add_log`, `require_role`).
- **Arithmetic**: Uses the proved crates `guilds` and `guildworks` for tax percentages, inflated costs, effective turns, treasury caps, level thresholds, upgrade scaling, project perk selection and specialization tier bonuses. Rejects out-of-range percentages (`>= 100` for `inflated_cost`, `> 100` for `effective_turns`) and corrupted negative row values with `Fault::BadRow`.
- **Late guild locking**: `apply` acquires `FOR NO KEY UPDATE` on the guild row after the worker already holds the player and turn bank locks, preserving the global lock order (`roots -> players/banks -> guilds`) and preventing lost treasury credits under concurrent member actions.
- **Treasury cap**: `apply` credits at most `vault(level) - treasury_turns` to `guilds.treasury_turns` and both `guild_members.{total,weekly}_turns_contributed` (updating `last_active_at` only when credit > 0), while still returning the full assessed `tax_amount` on the gross debit.
- **Zero-cost spend**: `spend(tx, player, 0)` only reads the projected turn bank state without mutating `turn_banks`, `guilds` or `guild_members`, and returns zero tax (`info` yields `null`).
- **Level-up and achievements**: `add_xp` updates `guilds.{level,xp}`, logs `guild_level_up` when the level increases, and evaluates guild achievements for all members, persisting `player_achievements`, `activity_logs`, `chat_messages` / `chat_activities` (with 60 s per-player cooldown) and queuing ordered `Done.live` events without calling the network.
- **Safety**: Fixed SQL with typed parameters, named columns, checked/saturating arithmetic, no panics on external or database data, and no secrets in logs or errors.
