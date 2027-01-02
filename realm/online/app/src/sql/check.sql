-- Only stable keys and field names leave this query. Keep separate failures on the same row.
SELECT p.id, 'players.' || issue
FROM players p CROSS JOIN LATERAL (VALUES
    ('tutorial_step', tutorial_step NOT BETWEEN -1 AND 13),
    ('character_level', character_level NOT BETWEEN 1 AND 100),
    ('character_xp', character_xp NOT BETWEEN 0 AND 1000000000),
    ('attribute_points', attribute_points NOT BETWEEN 0 AND 160),
    ('attributes', jsonb_typeof(attributes) IS DISTINCT FROM 'object'),
    ('current_hp', current_hp < 0), ('current_mana', current_mana < 0), ('current_stamina', current_stamina < 0),
    ('recovery_cost', recovery_cost < 0), ('gold', gold < 0), ('expedition_tokens', expedition_tokens < 0),
    ('turn_bank', NOT is_bot AND NOT EXISTS (SELECT 1 FROM turn_banks b WHERE b.player_id=p.id))
) AS fields(issue,bad) WHERE bad
UNION ALL
SELECT p.id, 'players.' || a.key FROM players p CROSS JOIN LATERAL
    jsonb_each(CASE WHEN jsonb_typeof(attributes)='object' THEN attributes ELSE '{}'::jsonb END) a
WHERE a.key IN ('vitality','strength','dexterity','intelligence','luck','evasion','spirit','speed','perception')
  AND CASE WHEN jsonb_typeof(a.value)='number'
           THEN a.value::numeric NOT BETWEEN 0 AND 160 OR trunc(a.value::numeric)<>a.value::numeric ELSE true END
UNION ALL
SELECT p.id, 'players.attribute budget' FROM players p CROSS JOIN LATERAL
    jsonb_each(CASE WHEN jsonb_typeof(attributes)='object' THEN attributes ELSE '{}'::jsonb END) a
WHERE a.key IN ('vitality','strength','dexterity','intelligence','luck','evasion','spirit','speed','perception') AND jsonb_typeof(a.value)='number'
GROUP BY p.id HAVING sum(a.value::numeric)+p.attribute_points > 160
UNION ALL
SELECT player_id, 'turn_banks.current_turns' FROM turn_banks WHERE current_turns NOT BETWEEN 0 AND 100000
UNION ALL
SELECT player_id, 'turn_banks.regen_progress' FROM turn_banks WHERE regen_progress NOT BETWEEN 0 AND 99
UNION ALL
SELECT id, 'player_skills.' || issue FROM player_skills CROSS JOIN LATERAL (VALUES
    ('level', level NOT BETWEEN 1 AND 100), ('xp', xp NOT BETWEEN 0 AND 1000000000),
    ('daily_xp_gained', daily_xp_gained NOT BETWEEN 0 AND 1000000000),
    ('skill_type', skill_type NOT IN ('melee','ranged','magic','mining','foraging','woodcutting','refining','tanning','weaving',
       'weaponsmithing','armorsmithing','leatherworking','tailoring','alchemy','jewelcrafting'))
) AS fields(issue,bad) WHERE bad
UNION ALL
SELECT id, 'items.' || issue FROM items CROSS JOIN LATERAL (VALUES
    ('quantity', quantity NOT BETWEEN 1 AND 1000000),
    ('rarity', rarity NOT IN ('common','uncommon','rare','epic','legendary')),
    ('durability', current_durability < 0 OR max_durability < 0 OR current_durability > max_durability),
    ('bonus_stats', bonus_stats IS NOT NULL AND jsonb_typeof(bonus_stats) NOT IN ('object','null'))
) AS fields(issue,bad) WHERE bad
UNION ALL
SELECT DISTINCT s.id, s.field FROM (SELECT id, 'items.bonus_stats' AS field, bonus_stats AS stats FROM items
    UNION ALL SELECT id, 'item_templates.base_stats', base_stats FROM item_templates) s CROSS JOIN LATERAL
    jsonb_each(CASE WHEN jsonb_typeof(stats)='object' THEN stats ELSE '{}'::jsonb END) b
WHERE CASE WHEN jsonb_typeof(b.value)='number' THEN b.value::numeric NOT BETWEEN 0 AND
        CASE WHEN b.key IN ('attack','rangedPower','magicPower','accuracy') THEN 1000 ELSE 65535 END
    OR b.key NOT IN ('critChance','critDamage') AND trunc(b.value::numeric)<>b.value::numeric ELSE true END
UNION ALL
SELECT owner_id || '/' || template_id, 'items.stack total' FROM items GROUP BY owner_id, template_id HAVING sum(quantity)>1000000
UNION ALL
SELECT i.id, 'items.template_id' FROM items i LEFT JOIN item_templates t ON t.id=i.template_id
WHERE t.id IS NULL OR (NOT t.stackable AND i.quantity<>1)
UNION ALL
SELECT e.player_id || '/' || e.slot, 'player_equipment.slot' FROM player_equipment e
LEFT JOIN items i ON e.item_id=i.id LEFT JOIN item_templates t ON i.template_id=t.id
WHERE e.slot NOT IN ('main_hand','off_hand','head','chest','legs','boots','gloves','belt','ring','neck','charm','backpack')
   OR (e.item_id IS NOT NULL AND (i.owner_id IS DISTINCT FROM e.player_id OR t.slot IS DISTINCT FROM e.slot OR i.in_stash))
UNION ALL
SELECT template_id, 'combat_template_slots.count' FROM combat_template_slots GROUP BY template_id HAVING count(*)>20
UNION ALL
SELECT id, 'guild_expeditions.theme_id' FROM guild_expeditions
WHERE theme_id IS NULL OR theme_id NOT IN ('spider_nest','wolf_pack','bandit_camp','corrupted_grove')
UNION ALL
SELECT player_id || '/' || mob_template_id, 'player_expedition_bestiary.theme' FROM player_expedition_bestiary
WHERE theme NOT IN ('spider_nest','wolf_pack','bandit_camp','corrupted_grove')
UNION ALL
SELECT id, 'guild_expeditions.tier' FROM guild_expeditions WHERE tier NOT BETWEEN 1 AND 3
UNION ALL
SELECT id, 'guild_expeditions.room_definitions' FROM guild_expeditions WHERE CASE WHEN jsonb_typeof(room_definitions)='array'
    THEN total_rooms NOT BETWEEN 1 AND 8 OR jsonb_array_length(room_definitions)<>total_rooms ELSE true END
UNION ALL
SELECT expedition_id, 'guild_expedition_members.count' FROM guild_expedition_members GROUP BY expedition_id HAVING count(*)>64
UNION ALL
SELECT encounter_id || '/' || round_number, 'boss_participants.count' FROM boss_participants
GROUP BY encounter_id,round_number HAVING count(*)>64
UNION ALL
SELECT id, 'guilds.treasury_turns' FROM guilds WHERE treasury_turns<0
UNION ALL
SELECT id, 'guilds.level' FROM guilds WHERE level<1
UNION ALL
SELECT id, 'resource_nodes.capacity' FROM resource_nodes WHERE min_capacity<0 OR max_capacity<min_capacity
UNION ALL
SELECT id, 'player_resource_nodes.capacity' FROM player_resource_nodes WHERE remaining_capacity<0 OR decayed_capacity<0
UNION ALL
SELECT id, 'mob_templates.combat' FROM mob_templates WHERE hp NOT BETWEEN 1 AND 1000000
    OR damage_min<0 OR damage_max<damage_min OR damage_max>1000000
UNION ALL
SELECT 'main', 'zones.is_starter' WHERE NOT EXISTS (SELECT 1 FROM zones WHERE is_starter AND season_id IS NULL)
UNION ALL
SELECT id, 'zones.travel_cost' FROM zones WHERE travel_cost < 0
UNION ALL
SELECT 'starter_wayfinder_buckler', 'item_templates.starter' WHERE NOT EXISTS
    (SELECT 1 FROM item_templates WHERE id='starter_wayfinder_buckler' AND slot='off_hand')
UNION ALL
SELECT id, 'item_templates.item_type' FROM item_templates
WHERE (stackable AND item_type NOT IN ('resource','consumable')) OR (NOT stackable AND item_type NOT IN ('armor','weapon'))
UNION ALL
SELECT id, 'crafting_recipes.turn_cost' FROM crafting_recipes WHERE turn_cost < 0
UNION ALL
SELECT id, 'crafting_recipes.materials' FROM crafting_recipes r WHERE CASE WHEN jsonb_typeof(materials)='array'
    THEN jsonb_array_length(materials) NOT BETWEEN 1 AND 3 OR EXISTS (
        SELECT 1 FROM jsonb_array_elements(r.materials) part LEFT JOIN item_templates t ON t.id=part->>'templateId'
        WHERE t.id IS NULL OR CASE WHEN jsonb_typeof(part->'quantity')='number'
            THEN (part->>'quantity')::numeric NOT BETWEEN 1 AND 1000000
              OR trunc((part->>'quantity')::numeric)<>(part->>'quantity')::numeric ELSE true END)
    ELSE true END
UNION ALL
SELECT id, 'encounter_sites.mobs' FROM encounter_sites s WHERE CASE WHEN jsonb_typeof(mobs->'mobs')='array'
    THEN EXISTS (
        SELECT 1 FROM jsonb_array_elements(s.mobs->'mobs') m LEFT JOIN mob_templates t ON t.id=m->>'mobTemplateId'
        WHERE t.id IS NULL OR coalesce(m->>'role','') NOT IN ('trash','elite','boss','mini_boss')
          OR coalesce(m->>'status','') NOT IN ('alive','defeated','decayed')
          OR jsonb_typeof(m->'slot') IS DISTINCT FROM 'number'
          OR coalesce(m->>'prefix','') NOT IN
             ('','weak','frail','tough','gigantic','swift','ferocious','shaman','venomous','ancient','spectral'))
    OR EXISTS (
        SELECT 1 FROM jsonb_array_elements(s.mobs->'mobs') m WHERE m->>'status'='alive'
        GROUP BY coalesce(m->>'room','1') HAVING count(*)>5)
    ELSE true END
UNION ALL
SELECT b.id, 'boss_encounters.mob_template_id' FROM boss_encounters b JOIN mob_templates t ON t.id=b.mob_template_id
WHERE t.name NOT IN ('Alpha Wolf','Ancient Spirit')
UNION ALL
SELECT id, 'skill_point_allocations.allocations' FROM skill_point_allocations a
WHERE CASE WHEN jsonb_typeof(allocations)='object' THEN EXISTS (
    SELECT 1 FROM jsonb_each(a.allocations) v WHERE CASE WHEN jsonb_typeof(v.value)='number'
    THEN v.value::numeric<0 OR v.value::numeric<>trunc(v.value::numeric) ELSE true END) ELSE true END
