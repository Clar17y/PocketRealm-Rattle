# Awards part

`onlineawards` handles 16 routes covering quests, achievements, titles, the token shop, admin
token grants, leaderboards and weekly crown collectors.

## Routes and state transitions

- **Quests** (`GET /api/v1/quests`, `POST /api/v1/quests/bonus`, `POST /api/v1/quests/:id/claim`,
  `POST /api/v1/quests/:id/reroll`): lazy daily (UTC midnight) and weekly (UTC Monday midnight)
  resets expire prior open quests and assign new quests using the request RNG stream in the
  original's Fisher-Yates + category-spread order. Duplicate claims and rerolls serialize under
  the player lock and atomic SQL guards. `POST /api/v1/quests/bonus` persists newly initialized
  `player_quest_state` rows even on refusal (`save_refusal = created`), matching the original.
- **Achievements and titles** (`GET /api/v1/achievements`, `GET /api/v1/achievements/unclaimed-count`,
  `POST /api/v1/achievements/:id/claim`, `GET /api/v1/achievements/title`,
  `PUT /api/v1/achievements/title`): resolves all 55 metrics via `onlineprogress::resolve_all_values`
  and `badges` rules, hides secret titles/descriptions until unlocked, omits undefined optional
  fields, awards attribute points, turn bank refunds (`onlineturns::change`) or legendary family
  reward items, and validates title ownership before updating `players.active_title`.
- **Token shop and admin tokens** (`GET /api/v1/shop`, `POST /api/v1/shop/purchase/:itemId`,
  `POST /api/v1/admin/tokens/grant`): enforces token balance, weekly/lifetime limits, buff
  stacking, 12-hour XP efficiency window, recovery/expedition/encumbrance (`onlinebag`) locks,
  guild leader/officer role for contract rerolls (with `guildworks::reroll`), and prestige title
  notifications (`onlineprogress::emit`). Buff purchases include `stateUpdates.buffs`. Admin token
  grants upsert `player_quest_state` and record an `admin_action` audit row.
- **Rankings and crowns** (`GET /api/v1/leaderboard/categories`, `/public-summary`, `/crowns`,
  `/:category`): serves all 28 categories directly from SQL in `score DESC, id COLLATE "C" DESC`
  tie-break order (matching Redis `ZREVRANGE`), computes `around_me` windows, strips `playerId`
  and `isAdmin` from public `entries` while keeping them on `myRank`, aggregates lifetime crowns
  with `total > gold > silver > bronze > username ASC` tie-breaking, and sets matching
  `Cache-Control` headers.

## Known differences and dependencies

- Weekly leaderboard deltas (`?period=weekly`) return empty when no weekly baseline snapshot is
  present, matching the original's unseeded weekly state.
- `replay questing` and `replay tavern` depend on routes owned by `battle`, `world`, `goods`,
  `people` and `office` that are not yet implemented; `replay shop` vex steps belong to `goods`,
  and `replay overview` zone/event/bestiary steps belong to `world` and `rounds`.

## Checks

- Unit tests (`onlineawards_test`) verify routing for all 16 endpoints and rejection of unknown
  categories.
- Replay suites: `quests` (38/38 equal), `shop` (32/32 token-shop steps equal), `overview`
  (9/9 leaderboard steps equal), plus edge cases in `baglimits` (5/5 shop limit steps equal),
  `catalog` (2/2 achievement claim steps equal), and `admin` (`admin-tokens-grant` equal).
- Real PostgreSQL 16 trial (`realm/online/trial/awards.py`): concurrent duplicate quest/bonus/
  achievement claims and rerolls, midnight and Monday rollovers, multi-player token conservation,
  all 28 rankings with ties and crown collectors, and lost COMMIT (before, after, gone) on a
  prestige shop purchase.
