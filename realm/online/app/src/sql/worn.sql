-- A duel refuses a hero whose pieces give more than 1,000 of the first four together, and every answer with health needs
-- at most 65,535 from them. A broken piece counts here too, because a repair brings it back.
WITH most(stat,top) AS (VALUES ('attack',1000), ('rangedPower',1000), ('magicPower',1000), ('accuracy',1000), ('health',65535))
SELECT e.player_id, 'player_equipment.' || stat FROM player_equipment e JOIN items i ON i.id=e.item_id
JOIN item_templates t ON t.id=i.template_id CROSS JOIN LATERAL (VALUES (t.base_stats), (i.bonus_stats)) s(stats) CROSS JOIN LATERAL
    jsonb_each(CASE WHEN jsonb_typeof(stats)='object' THEN stats ELSE '{}'::jsonb END) b JOIN most ON stat=b.key
WHERE jsonb_typeof(b.value)='number' GROUP BY e.player_id, stat, top HAVING sum(b.value::numeric)>top
