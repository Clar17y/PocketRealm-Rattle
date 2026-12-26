# Shared service `news` (`onlinenews`)

Owned by `people`. Provides the shared social, chat, notification and presence
operations called inside an action's `Tx` without touching the network directly.

## Surface

- **Presence** (updated by the application door thread from `onlinelive::Hub`):
  - `set_online_players(&[String])` replaces the active set of online player IDs.
  - `mark_online(&str)` / `mark_offline(&str)` adjust a single player ID.
  - `is_online(&str) -> bool` and `online_players() -> BTreeSet<String>` query
    current online presence for `GET /api/v1/friends` and friend profiles.
- **Live delivery helpers** (all append to `Done.live`, delivered after `COMMIT`):
  - `notify_player(live, player_id, event, payload)` targets `Target::Room(player_id)`.
  - `emit_room(live, room, event, payload)` targets `Target::Room(room)`.
  - `emit_socket(live, socket, event, payload)` targets `Target::Socket(socket)`.
- **Blocking** (`apps/api/src/services/blockService.ts:15`):
  - `is_blocked(tx, blocker_player_id, blocked_player_id) -> Work<bool>`
  - `is_blocked_accounts(tx, blocker_account_id, blocked_account_id) -> Work<bool>`
- **Chat & system messages** (`chatService.ts`, `systemMessageService.ts`):
  - `save_message(tx, channel_type, channel_id, player_id, username, message, message_type)`
  - `emit_system_message(tx, live, channel_type, channel_id, message, message_type)`
  - `push_title_fields(fields, active_title_id)` appends `{title, titleTier?, titleStyle?}`
    in the original's field order using `realm/badges`.
- **Chat activity & NPC reactions** (`chatActivityService.ts`):
  - `broadcast_rare_loot_activity`
  - `broadcast_craft_activity`
  - `broadcast_zone_discovery_activity`
  - `broadcast_achievement_activity`
  - `broadcast_boss_defeat_activity`
  - `get_npc_activity_reaction(tx, player_id, npc_key) -> Work<Option<NpcReaction>>`
- **Pure helpers**: re-exports everything from `newspure`.

## Guarantees

- Every SQL query uses fixed statements with typed parameters and explicit column names.
- All timestamps use `Tx.now` with the day+ms epoch formula matching `rowbase`.
- Activity cooldowns (`60_000 ms` per `(actor_player_id, event_type)`) are checked
  transactionally against `chat_activities`, avoiding stale cross-suite state.
- `get_npc_activity_reaction` handles duplicate reaction races via `ON CONFLICT DO NOTHING`.
