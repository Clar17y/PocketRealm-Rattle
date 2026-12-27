# Contract: `onlinehall`

Online HTTP action handler for all 28 guild routes (`hall` part in `online-plan.md` section 6).

## Promises

- **Route coverage**: Dispatches all 28 guild routes (1 admin treasury route + 27 `/api/v1/guild*` routes) after `api::routes::check`, returning `Ok(None)` for all other routes.
- **Refusal parity**: Checks business preconditions in the original's order and returns the original's HTTP status, error code and message. Persists request rejection (`save_refusal = true`) when accepting a join request whose applicant already joined another guild.
- **Concurrency and locking**:
  - Read routes run in `Mode::Snapshot`; all mutating routes (including `GET /api/v1/guild/:id/contracts`, which may expire old contracts and generate weekly contracts) run in `Mode::Write`.
  - Write routes declare board `shared_keys` (`guild/{id}`), expand `roster` for join-request acceptance, and lock guilds in `Act::guilds` (`FOR NO KEY UPDATE`, `COLLATE "C"`).
  - Guild creation serializes case-insensitive name/tag checks via `pg_advisory_xact_lock(71001, 1)` (disjoint from `Root::Slot` bigint keys).
  - Treasury debits (`upgrades/activate`, `projects/:projectId/contribute/turns` with `source = "guild"`, `specialization/respec`) use checked SQL predicates (`AND treasury_turns >= $cost`), so the treasury never goes below zero.
- **Deterministic RNG**: Weekly contract generation uses `guildworks::weekly(tx.rng.x, level)` advancing the request LCG stream identically to the original.
- **Log ordering**: `GET /api/v1/guild/:id/log` orders by `created_at DESC, ctid DESC`, matching newest-inserted-first order even under a fixed clock.
- **Named differences from recorded original**:
  1. `guild/guild-upgrade-treasury-race` (and 2 cascading delete rows in `guild/guild-disband-a`): Decided and named repair — the original allowed two simultaneous 5,000-turn upgrades to drive the treasury to `-5,000`; `onlinehall` serializes them so one succeeds (`0` treasury) and the second returns `400 INSUFFICIENT_TREASURY`.
  2. `guild/guild-spec-select-a` and `guild/guild-spec-respec-a`: Decided and named repair — the original saved the guild and log then failed with `500 INTERNAL_ERROR` while JSON-encoding `BigInt` `xp`; `onlinehall` returns `200` with the updated guild DTO (`xp` as string) and identical database rows.
  3. Steps owned by other parts not yet merged on `research/server`: `guild/guild-chat-history-*` (`people`), 9 of 10 steps in `contracts` (`world`, `battle`, `rounds`, `people`, `goods`, causing `read-weekly-contracts` to see `0` progress), and all 6 steps in `tax` (`goods`, `world`, `battle`).
