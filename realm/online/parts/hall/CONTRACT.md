# Guild routes (`onlinehall`)

`handles` covers the 27 guild routes and the administrator's treasury grant. The application checks authentication
and the administrator's database role. Hall keeps the request ID for refusals. An unrelated route returns `Ok(None)`.

## Reads and refusals

- GET requests start in `Mode::View`. The log checks membership before refusing an invalid page. An entry is returned
  only for an explicit guild ID matching the player's membership. Equal timestamps use `ctid DESC` as the tie-breaker
  for the recording's fixed clock. Physical row order is not a permanent insertion sequence.
- A page of the guild list or of the log whose first row has a number above 64 bits is empty. The original answers 500.
- A current week's contracts are read in key order without a write receipt. If none exist, the first attempt to expire
  old contracts restarts the action as a write. The worker locks the player and guild and checks the week again.
  Generation takes 16 draws from the request seed through `guildworks::weekly`, creates three contracts in draw order
  and logs generation once.
- A failed action rolls back, except that accepting an applicant who has already joined a guild saves the rejection
  with `save_refusal`. Other pending requests remain unchanged.

For a refused page the app passes the captured guild ID and the field error to `refused_log`.
Membership is checked against that ID before returning the page error, including for members of another guild.

## Writes and accounting

- A write with an explicit guild uses a guild board key. The worker locks players and banks before guilds, in byte
  order within each group. Acceptance discovers the applicant before locking and checks the locked roster again.
  A retry from a view takes the same database locks as a write. An ID with a zero character is left out of the plan,
  because the database refuses it. The action then decides alone, and most never ask for the ID.
- Disband plans recruiting and in-progress expeditions led by the caller's guild before locking players.
  After checking leadership under the guild lock it replans if an open expedition was missed.
- Positive project contributions above 2,147,483,647 enter the same checks at that bound. The unmet
  requirement is smaller, so both materials and turns are still clipped to the exact remaining cost.
- Founding serializes case-insensitive name and tag checks under `pg_advisory_xact_lock(71001, 1)` and spends
  50,000 player turns once. Joining and completing a project award experience through `onlinesettle`.
- Upgrades, War Room treasury contributions and specialization changes each debit with a balance predicate.
  A personal contribution counts against the player's project cap. A treasury contribution never does.
- `guilds` and `guildworks` supply capacity, role checks, upgrade and project rules, tax arithmetic and weekly offers.
  The HTTP handler and SQL are exercised by tests and replay. The kernel proofs do not establish transaction behaviour.

## Differences from the recordings

- Founding and search treat underscore and percent as literal characters in guild names and tags.
  The original may interpret these as wildcards. The recordings have no wildcard example.
  A backslash in a search is a plain character, too. In the original it escapes the next one, so it never finds itself.
- Treasury race: in `guild-upgrade-treasury-race` the original spends the last 5,000 twice. One request here
  receives `400 INSUFFICIENT_TREASURY`, leaving zero. This also changes the rows removed by `guild-disband-a`.
  Either request may win. The War Room race also allows either winner, with exactly one 400-turn debit from 500.
- In `guild-admin-treasury-vs-upgrade-race` the administrator grants 5,000 to a treasury holding 3,000.
  The recording processes the 8,000-turn upgrade first, refuses it and ends at 8,000. If the grant runs first,
  the upgrade succeeds and leaves zero. Both orders preserve the balance and may affect the later disband.
- Specialization: `guild-spec-select-a` and `guild-spec-respec-a` return the updated guild with string XP and status 200.
  The original saves the same rows and fails to encode the integer XP, returning 500.

Two more differences need edited data, because no route of either version writes such rows.

- A gift of turns to a running project with an unknown key answers 500 here and changes nothing. The original
  finds no goal for it and accepts the turns.
- The stored material counts of a project keep only whole numbers from 0 to 2,147,483,647. The original also keeps
  fractions, and one entry that is no number makes it ignore the whole list. Here only that entry is ignored,
  and the next gift of materials saves the counts without it.

## Checks

The dispatch test uses checked input for all 28 addresses. `trial/hall.py` exercises the real bank, tax, membership,
competing acceptances, weekly generation, competing final War Room contributions, upgrades and interrupted commits on founding
and specialization changes. Pairs of requests also meet at one guild through two servers, in both orders: for the last free
place, a kick or a new leader against another action of that member, the last materials of a project, and a guild that is
disbanded while others act for it. They must leave the same rows as the same two requests one after the other.
The four recording suites are `guild`, `membership`, `contracts` and `tax`.
