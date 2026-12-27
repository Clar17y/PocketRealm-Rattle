# Season merge installation

Apply these statements alongside the other private tables at startup, after the public migrations.
The two nonunique indexes are the only additions on the original tables. They let foreign-key
checks find an equipment slot or encounter site without scanning every unrelated row on deletion.
The private failure queue has no foreign keys to public rows.

```sql
CREATE INDEX IF NOT EXISTS rattle_encounter_sites_source_log_id ON encounter_sites(source_log_id);
CREATE INDEX IF NOT EXISTS rattle_player_equipment_item_id ON player_equipment(item_id);
CREATE TABLE IF NOT EXISTS rattle.merge_failures (
    season_id text NOT NULL, player_id text NOT NULL, failed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (season_id,player_id)
);
```

The database role needs permission to create these indexes. On a large existing installation,
apply them before serving traffic. The first merge also checks for missing objects to support upgrades.

Run the office trial with the extra argument `repairs` for the large blocked roster, independent
commits and lost replies, `boundaries` for all four blockers, audit and latency order, or `winners`
for the 3,000-player draw. The `integration` check requires startup installation of the objects
above and the app passing the pre-guard clock to `route_since`. Run `awards_scale.py ./online 20000 end`
for a season end across multiple requests and process restarts.
