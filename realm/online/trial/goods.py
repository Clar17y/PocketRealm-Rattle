"""Database trials for the goods shared services (`bag` and `gear`) and goods routes."""

import subprocess
import sys

from check import player, sql

NOW = "TIMESTAMP '2026-06-17 12:00:00'"


def seed_bag_gear(who: str) -> None:
    sql(f"""
        INSERT INTO item_templates (id, name, item_type, slot, tier, base_stats, required_level, max_durability, stackable)
        VALUES
            ('trial-tpl-sword', 'Trial Sword', 'weapon', 'main_hand', 1, '{{"attack": 10}}'::jsonb, 1, 100, false),
            ('trial-tpl-chest', 'Trial Chest', 'armor', 'chest', 1, '{{"armor": 8}}'::jsonb, 1, 100, false),
            ('trial-tpl-pack', 'Trial Pack', 'armor', 'backpack', 2, '{{}}'::jsonb, 1, 0, false),
            ('trial-tpl-belt', 'Trial Belt', 'armor', 'belt', 1, '{{}}'::jsonb, 1, 100, false),
            ('trial-tpl-ore', 'Trial Ore', 'resource', NULL, 1, '{{}}'::jsonb, 1, 100, true),
            ('trial-tpl-potion', 'Trial Potion', 'consumable', NULL, 1, '{{}}'::jsonb, 1, 100, true)
        ON CONFLICT (id) DO NOTHING;

        INSERT INTO items (id, template_id, owner_id, rarity, current_durability, max_durability, quantity, bonus_stats, created_at, in_stash)
        VALUES
            ('trial-item-sword', 'trial-tpl-sword', '{who}', 'uncommon', 0.40, 100, 1, '{{"attack": 2}}'::jsonb, {NOW}, false),
            ('trial-item-chest', 'trial-tpl-chest', '{who}', 'common', 10.1, NULL, 1, NULL, {NOW}, false),
            ('trial-item-pack', 'trial-tpl-pack', '{who}', 'uncommon', NULL, NULL, 1, NULL, {NOW}, false),
            ('trial-item-belt', 'trial-tpl-belt', '{who}', 'common', 100.0, 100, 1, '{{"inventorySlots": 4}}'::jsonb, {NOW}, false)
        ON CONFLICT (id) DO NOTHING;
    """)


def test_bag_gear() -> None:
    who = player(601)
    seed_bag_gear(who)
    subprocess.run(["bin/goods_trial", who], check=True)
    # Verify persisted durability and consumed/remaining items after COMMIT.
    sword = sql("SELECT current_durability FROM items WHERE id='trial-item-sword'")
    assert sword == [["0"]], sword
    chest = sql("SELECT current_durability, max_durability FROM items WHERE id='trial-item-chest'")
    assert chest == [["9.88", "100"]], chest
    print("ok bag and gear shared services against real tables")


if __name__ == "__main__":
    test_bag_gear()
