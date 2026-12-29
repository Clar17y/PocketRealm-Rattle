# Pure chat, activity and text rules (`newspure`)

Pure Rattle crate (`#![never_panics]`) holding the deterministic text, channel,
title-display, rarity, chat-activity formatting and NPC-reaction rules shared by
`onlinenews` and `onlinepeople`.

## Promises

- `sanitize_user_text` strips C0 control characters (except `\t`, `\n`, `\r`),
  DEL (`U+007F`), and C1 control characters (`U+0080..=U+009F`), matching
  `apps/api/src/utils/sanitize.ts`.
- `trimmed` removes JavaScript whitespace including `U+FEFF` and excluding
  `U+0085`.
- `truncate_utf16` never exceeds the requested UTF-16 code unit bound and never
  panics on multi-byte or astral characters.
- `escape_like` escapes `\`, `%`, and `_` with `\` and wraps the pattern in `%`.
- `chat_rate_limit_ms` returns 2000 ms for `"world"` and 1000 ms for every other
  channel type.
- `resolve_title_display` resolves an achievement ID via `realm/badges` to its
  title text, optional tier (`> 0`), and optional style (non-empty).
- `format_activity_message`, `npc_relevance`, and `npc_reaction_line` match
  `packages/shared/src/constants/chatActivity.ts` for all six activity event
  types and all 35 NPC keys.
- No database, network, clock, randomness or panic is possible in this crate.
- `notice` returns the Discord type and fields for Arena, boss defeat and expedition
  events. `appearance` supplies the boss and zone for SQL's `boss_appeared` event.
  Examples and replay check the contents. The caller selects recipients in the transaction.
