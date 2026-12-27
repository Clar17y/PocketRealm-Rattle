# Guild routes (`onlinehall`)

`handles` covers the 27 guild routes and the administrator's treasury grant. The application checks authentication
and the administrator's database role. Hall keeps the request ID for refusals. An unrelated route returns `Ok(None)`.

## Reads and refusals

- GET requests start in `Mode::View`. The log checks membership before refusing an invalid page. An entry is returned
  only for an explicit guild ID matching the player's membership. Equal timestamps use `ctid DESC` as the tie-breaker
  for the recording's fixed clock. Physical row order is not a permanent insertion sequence.
- A current week's contracts are read in key order without a write receipt. If none exist, the first attempt to expire
  old contracts restarts the action as a write. The worker locks the player and guild and checks the week again.
  Generation takes 16 draws from the request seed through `guildworks::weekly`, creates three contracts in draw order
  and logs generation once.
- A failed action rolls back, except that accepting an applicant who has already joined a guild saves the rejection
  with `save_refusal`. Other pending requests remain unchanged.

The shared `Input::Refused` contains no address. When a member of A requests B's log with an invalid page, hall can
check only whether the player belongs to any guild. It returns the page error (400) where the original returns 403.
A valid page for B and a guildless player's invalid page both return 403. Neither error returns log entries.

## Writes and accounting

- A write with an explicit guild uses a guild board key. The worker locks players and banks before guilds, in byte
  order within each group. Acceptance discovers the applicant before locking and checks the locked roster again.
  A retry from a view takes the same database locks as a write.
- Founding serializes case-insensitive name and tag checks under `pg_advisory_xact_lock(71001, 1)` and spends
  50,000 player turns once. Joining and completing a project award experience through `onlinesettle`.
- Upgrades, War Room treasury contributions and specialization changes each debit with a balance predicate.
  A personal contribution counts against the player's project cap. A treasury contribution never does.
- `guilds` and `guildworks` supply capacity, role checks, upgrade and project rules, tax arithmetic and weekly offers.
  The HTTP handler and SQL are exercised by tests and replay. The kernel proofs do not establish transaction behaviour.

## Differences from the recordings

- In `guild-upgrade-treasury-race` the original spends the last 5,000 twice. One request here receives
  `400 INSUFFICIENT_TREASURY`, leaving zero. This also changes the rows removed by `guild-disband-a`.
  Either request may win. The War Room race also allows either winner, with exactly one 400-turn debit from 500.
- In `guild-admin-treasury-vs-upgrade-race` the administrator grants 5,000 to a treasury holding 3,000.
  The recording processes the 8,000-turn upgrade first, refuses it and ends at 8,000. If the grant runs first,
  the upgrade succeeds and leaves zero. Both orders preserve the balance and may affect the later disband.
- `guild-spec-select-a` and `guild-spec-respec-a` return the updated guild with string XP and status 200.
  The original saves the same rows and fails to encode the integer XP, returning 500.

The following differences in the `contracts` suite depend on other parts. They remain open.

- In `join-boss-round`, rounds can spawn the boss but has no signup handler yet. The 404 leaves
  `boss_rounds` at zero.
- In `defend-arena`, people sends the quest counter `pvp_damage` to settlement as a guild contract.
  Settlement rejects the unknown key, so the action returns 500 and rolls back the defender's `pvp_wins` credit.
- In `read-weekly-contracts`, the two missing credits above account for both differing counts. The page
  reports stored progress and never adds credit while reading it.
- In `craft-for-rarity-1`, the twelve IDs in the crafting response's `stateUpdates.inventoryAdded` appear
  in reverse order. The item lookup has no explicit ordering. The item rows and both crafting counters match.

## Checks

The dispatch test uses checked input for all 28 addresses. `trial/hall.py` exercises the real bank, tax, membership,
competing acceptances, weekly generation, competing final War Room contributions, upgrades and interrupted commits on founding
and specialization changes.
The four recording suites are `guild`, `membership`, `contracts` and `tax`.
