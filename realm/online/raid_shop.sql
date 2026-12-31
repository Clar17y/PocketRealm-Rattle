-- The fifteen items of the raid shop, for a database that no TypeScript server migrates. REPAIRS.md
-- A row that already has the name stays as it is. Seasons that begin later get their own copies.
INSERT INTO "item_templates" (
  "id", "name", "item_type", "weight_class", "set_id", "slot", "tier",
  "base_stats", "required_level", "max_durability", "sell_price"
)
SELECT
  "new"."id", "new"."name", 'armor', "new"."weight_class", "new"."set_id", "new"."slot", 4,
  "new"."base_stats"::jsonb, 10, 140, 0
FROM (VALUES
  ('expedition_vanguard_head', 'Vanguard Helm', 'heavy', 'vanguard', 'head', '{"armor":12,"health":30}'),
  ('expedition_vanguard_chest', 'Vanguard Cuirass', 'heavy', 'vanguard', 'chest', '{"armor":18,"health":50}'),
  ('expedition_vanguard_gloves', 'Vanguard Gauntlets', 'heavy', 'vanguard', 'gloves', '{"armor":8,"health":20}'),
  ('expedition_vanguard_legs', 'Vanguard Greaves', 'heavy', 'vanguard', 'legs', '{"armor":14,"health":40}'),
  ('expedition_vanguard_boots', 'Vanguard Sabatons', 'heavy', 'vanguard', 'boots', '{"armor":8,"health":20}'),
  ('expedition_sharpshooter_head', 'Sharpshooter Hood', 'medium', 'sharpshooter', 'head', '{"accuracy":8,"critChance":0.03,"critDamage":0.05}'),
  ('expedition_sharpshooter_chest', 'Sharpshooter Vest', 'medium', 'sharpshooter', 'chest', '{"accuracy":12,"critChance":0.05,"critDamage":0.08}'),
  ('expedition_sharpshooter_gloves', 'Sharpshooter Bracers', 'medium', 'sharpshooter', 'gloves', '{"accuracy":5,"critChance":0.02,"critDamage":0.03}'),
  ('expedition_sharpshooter_legs', 'Sharpshooter Leggings', 'medium', 'sharpshooter', 'legs', '{"accuracy":10,"critChance":0.04,"critDamage":0.06}'),
  ('expedition_sharpshooter_boots', 'Sharpshooter Treads', 'medium', 'sharpshooter', 'boots', '{"accuracy":5,"critChance":0.02,"critDamage":0.03}'),
  ('expedition_arcanist_head', 'Arcanist Circlet', 'light', 'arcanist', 'head', '{"magicDefence":10,"magicPower":6}'),
  ('expedition_arcanist_chest', 'Arcanist Robes', 'light', 'arcanist', 'chest', '{"magicDefence":16,"magicPower":10}'),
  ('expedition_arcanist_gloves', 'Arcanist Wraps', 'light', 'arcanist', 'gloves', '{"magicDefence":6,"magicPower":4}'),
  ('expedition_arcanist_legs', 'Arcanist Trousers', 'light', 'arcanist', 'legs', '{"magicDefence":12,"magicPower":8}'),
  ('expedition_arcanist_boots', 'Arcanist Slippers', 'light', 'arcanist', 'boots', '{"magicDefence":6,"magicPower":4}')
) AS "new" ("id", "name", "weight_class", "set_id", "slot", "base_stats")
WHERE NOT EXISTS (
  SELECT 1 FROM "item_templates" AS "old"
  WHERE "old"."name" = "new"."name" AND "old"."season_id" IS NULL
);
