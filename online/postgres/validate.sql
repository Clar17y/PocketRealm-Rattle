-- PocketRealm parity schema validation (49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31)
DO $pocketrealm_validate$
DECLARE
  expected_tables text[] := ARRAY[
    'accounts',
    'activity_logs',
    'api_latency_snapshots',
    'boss_encounters',
    'boss_participants',
    'chat_activities',
    'chat_messages',
    'chest_drop_tables',
    'combat_template_slots',
    'combat_templates',
    'crafting_recipes',
    'discord_account_links',
    'discord_bot_audit_events',
    'discord_community_profiles',
    'discord_duels',
    'discord_link_codes',
    'discord_notification_events',
    'discord_notification_preferences',
    'discord_xp_events',
    'drop_tables',
    'email_verification_tokens',
    'encounter_sites',
    'expedition_cooldowns',
    'friend_mails',
    'friendships',
    'guild_contracts',
    'guild_expedition_members',
    'guild_expeditions',
    'guild_join_requests',
    'guild_logs',
    'guild_members',
    'guild_project_contributions',
    'guild_projects',
    'guild_upgrades',
    'guilds',
    'hall_of_fame_entries',
    'item_augments',
    'item_templates',
    'items',
    'mob_families',
    'mob_family_members',
    'mob_templates',
    'password_reset_tokens',
    'persisted_mobs',
    'player_achievements',
    'player_bestiary',
    'player_bestiary_prefixes',
    'player_blocks',
    'player_boss_rotations',
    'player_buffs',
    'player_crowns',
    'player_equipment',
    'player_expedition_bestiary',
    'player_npc_activity_reactions',
    'player_quest_state',
    'player_quests',
    'player_recipes',
    'player_resource_nodes',
    'player_shop_purchases',
    'player_skills',
    'player_stats',
    'player_zone_discoveries',
    'player_zone_explorations',
    'players',
    'premium_purchases',
    'push_subscriptions',
    'pvp_cooldowns',
    'pvp_matches',
    'pvp_ratings',
    'pvp_scout_logs',
    'refresh_tokens',
    'resource_nodes',
    'roulette_bets',
    'roulette_rounds',
    'season_archives',
    'season_reward_tiers',
    'seasons',
    'shop_items',
    'skill_point_allocations',
    'support_ticket_discord_threads',
    'support_ticket_events',
    'support_tickets',
    'turn_banks',
    'world_events',
    'zone_connections',
    'zone_mob_families',
    'zones'
  ]::text[];
  missing_tables text[];
  extra_tables text[];
  actual_enums text[];
  enum_rec record;
  actual_labels text[];
  missing_items text[];
BEGIN
  IF current_database() <> 'pocketrealm_parity' THEN
    RAISE EXCEPTION 'schema validation refused: expected database pocketrealm_parity, got %', current_database();
  END IF;

  SELECT array_agg(e ORDER BY e)
  INTO missing_tables
  FROM unnest(expected_tables) AS e
  WHERE NOT EXISTS (
    SELECT 1
    FROM pg_catalog.pg_class c
    JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') AND c.relname = e
  );
  IF missing_tables IS NOT NULL THEN
    RAISE EXCEPTION 'schema validation failed: missing tables: %', missing_tables;
  END IF;

  SELECT array_agg(c.relname ORDER BY c.relname)
  INTO extra_tables
  FROM pg_catalog.pg_class c
  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p')
    AND NOT (c.relname = ANY(expected_tables));
  IF extra_tables IS NOT NULL THEN
    RAISE EXCEPTION 'schema validation failed: unexpected tables: %', extra_tables;
  END IF;

  SELECT array_agg(t.typname ORDER BY t.typname)
  INTO actual_enums
  FROM pg_catalog.pg_type t
  JOIN pg_catalog.pg_namespace n ON n.oid = t.typnamespace
  WHERE n.nspname = 'public' AND t.typtype = 'e';
  IF actual_enums IS DISTINCT FROM ARRAY['ConditionType', 'ResourceType']::text[] THEN
    RAISE EXCEPTION 'schema validation failed: expected enums [ConditionType, ResourceType], got %', actual_enums;
  END IF;

  FOR enum_rec IN
    SELECT * FROM (VALUES
      ('ConditionType', ARRAY['resource_below', 'resource_above', 'has_buff', 'has_debuff', 'no_buff', 'no_debuff', 'any_debuff', 'any_magic_dot']::text[]),
      ('ResourceType', ARRAY['hp', 'stamina', 'mana']::text[])
    ) AS v(enum_name, expected_labels)
  LOOP
    SELECT array_agg(e.enumlabel ORDER BY e.enumsortorder)
    INTO actual_labels
    FROM pg_catalog.pg_type t
    JOIN pg_catalog.pg_namespace n ON n.oid = t.typnamespace
    JOIN pg_catalog.pg_enum e ON e.enumtypid = t.oid
    WHERE n.nspname = 'public' AND t.typtype = 'e' AND t.typname = enum_rec.enum_name;
    IF actual_labels IS DISTINCT FROM enum_rec.expected_labels THEN
      RAISE EXCEPTION 'schema validation failed: enum % mismatch: %', enum_rec.enum_name, actual_labels;
    END IF;
  END LOOP;

  SELECT array_agg(v.label || ':' || v.tbl || '.' || v.conname ORDER BY v.label, v.tbl, v.conname)
  INTO missing_items
  FROM (VALUES
    ('pk', 'accounts', 'accounts_pkey'),
    ('pk', 'players', 'players_pkey'),
    ('pk', 'turn_banks', 'turn_banks_pkey'),
    ('pk', 'player_skills', 'player_skills_pkey'),
    ('pk', 'item_templates', 'item_templates_pkey'),
    ('pk', 'items', 'items_pkey'),
    ('pk', 'zones', 'zones_pkey'),
    ('pk', 'guilds', 'guilds_pkey'),
    ('fk', 'accounts', 'accounts_active_player_id_fkey'),
    ('fk', 'players', 'players_account_id_fkey'),
    ('fk', 'players', 'players_season_id_fkey'),
    ('fk', 'turn_banks', 'turn_banks_player_id_fkey'),
    ('fk', 'player_skills', 'player_skills_player_id_fkey'),
    ('fk', 'items', 'items_template_id_fkey'),
    ('fk', 'items', 'items_owner_id_fkey'),
    ('fk', 'guilds', 'guilds_season_id_fkey')
  ) AS v(label, tbl, conname)
  WHERE NOT EXISTS (
    SELECT 1
    FROM pg_catalog.pg_constraint con
    JOIN pg_catalog.pg_class tbl ON tbl.oid = con.conrelid
    JOIN pg_catalog.pg_namespace n ON n.oid = tbl.relnamespace
    WHERE n.nspname = 'public'
      AND tbl.relname = v.tbl
      AND con.conname = v.conname
      AND con.contype = CASE v.label WHEN 'pk' THEN 'p' ELSE 'f' END
      AND con.convalidated
  );
  IF missing_items IS NOT NULL THEN
    RAISE EXCEPTION 'schema validation failed: missing constraints: %', missing_items;
  END IF;

  SELECT array_agg(v.tbl || '.' || v.idxname ORDER BY v.tbl, v.idxname)
  INTO missing_items
  FROM (VALUES
    (true, 'accounts', 'accounts_email_key'),
    (true, 'accounts', 'accounts_active_player_id_key'),
    (true, 'player_skills', 'player_skills_player_id_skill_type_key'),
    (true, 'players', 'players_account_id_season_id_key'),
    (true, 'guilds', 'guilds_name_key'),
    (true, 'guilds', 'guilds_tag_key'),
    (false, 'players', 'players_account_id_idx'),
    (false, 'players', 'players_season_id_idx'),
    (false, 'items', 'items_owner_id_in_stash_idx'),
    (false, 'items', 'items_owner_id_template_id_in_stash_idx'),
    (false, 'zones', 'zones_season_id_idx'),
    (false, 'guilds', 'guilds_level_idx')
  ) AS v(is_unique, tbl, idxname)
  WHERE NOT EXISTS (
    SELECT 1
    FROM pg_catalog.pg_index i
    JOIN pg_catalog.pg_class idx ON idx.oid = i.indexrelid
    JOIN pg_catalog.pg_class tbl ON tbl.oid = i.indrelid
    JOIN pg_catalog.pg_namespace n ON n.oid = tbl.relnamespace
    WHERE n.nspname = 'public'
      AND tbl.relname = v.tbl
      AND idx.relname = v.idxname
      AND i.indisunique = v.is_unique
      AND i.indisvalid
      AND i.indisready
  );
  IF missing_items IS NOT NULL THEN
    RAISE EXCEPTION 'schema validation failed: missing or invalid indexes: %', missing_items;
  END IF;
END
$pocketrealm_validate$;
SELECT 'schema-ok' AS status;
