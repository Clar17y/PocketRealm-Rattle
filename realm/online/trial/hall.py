"""Closed database trials for service tax and part hall."""

from pathlib import Path
import subprocess
import sys

from check import player, put, server, sql, turns

NOW = "TIMESTAMP '2026-06-17 12:00:00'"
OLD = "TIMESTAMP '2026-06-10 12:00:00'"
GUILD = "11111111-1111-4111-8111-111111111111"


def test_tax_service(program: str):
    alice, bob, carol, dave = player(1), player(2), player(3), player(4)
    put(alice, 10_000, 0, NOW)
    put(bob, 10_000, 0, NOW)
    put(carol, 10_000, 0, NOW)
    put(dave, 10_000, 0, NOW)
    sql(f"""
        DELETE FROM guild_logs WHERE guild_id = '{GUILD}';
        DELETE FROM guild_upgrades WHERE guild_id = '{GUILD}';
        DELETE FROM guild_projects WHERE guild_id = '{GUILD}';
        DELETE FROM guild_members WHERE guild_id = '{GUILD}';
        DELETE FROM guilds WHERE id = '{GUILD}';
        DELETE FROM player_achievements WHERE player_id IN ('{alice}','{bob}','{carol}');
        DELETE FROM activity_logs WHERE player_id IN ('{alice}','{bob}','{carol}');
        INSERT INTO guilds (id, name, tag, leader_id, level, xp, tax_rate, specialization, treasury_turns, created_at)
        VALUES ('{GUILD}', 'Tax Trial', 'TAX', '{alice}', 10, 0, 10, 'warfare', 0, {OLD});
        INSERT INTO guild_members (guild_id, player_id, role, joined_at, last_active_at)
        VALUES
            ('{GUILD}', '{alice}', 'leader', {OLD}, {NOW}),
            ('{GUILD}', '{bob}', 'officer', {OLD}, {NOW}),
            ('{GUILD}', '{carol}', 'member', {OLD}, {OLD});
        INSERT INTO guild_upgrades (id, guild_id, upgrade_type, tier, activated_at, expires_at, activated_by)
        VALUES
            ('22222222-2222-4222-8222-222222222221', '{GUILD}', 'xp_boost', 1, {NOW}, {NOW} + INTERVAL '2 hours', '{alice}'),
            ('22222222-2222-4222-8222-222222222222', '{GUILD}', 'gathering_yield', 10, {NOW}, {NOW} + INTERVAL '2 hours', '{alice}'),
            ('22222222-2222-4222-8222-222222222223', '{GUILD}', 'iron_skin', 1, {OLD}, {OLD} + INTERVAL '2 hours', '{alice}');
        INSERT INTO guild_projects (id, guild_id, project_key, turns_contributed, materials_progress, status, started_at, completed_at)
        VALUES
            ('33333333-3333-4333-8333-333333333331', '{GUILD}', 'war_room', 150000, '{{}}'::jsonb, 'completed', {OLD}, {OLD}),
            ('33333333-3333-4333-8333-333333333332', '{GUILD}', 'guild_forge', 150000, '{{}}'::jsonb, 'completed', {OLD}, {OLD}),
            ('33333333-3333-4333-8333-333333333333', '{GUILD}', 'advanced_forge', 500000, '{{}}'::jsonb, 'completed', {OLD}, {OLD});
    """)
    try:
        bin_trial = Path("bin/tax_trial")
        if bin_trial.exists():
            subprocess.run([str(bin_trial)], check=True, timeout=60)
            logs = sql(f"SELECT event_type, message FROM guild_logs WHERE guild_id = '{GUILD}' ORDER BY created_at;")
            assert ["trial_event", "Trial log"] in logs, logs
            assert ["guild_level_up", "Guild reached level 5"] in logs, logs
            print("ok tax_trial direct against real tables")

        # Also exercise onlinetax::apply through the live HTTP server (hp/rest in a 10% tax guild).
        sql(f"""
            UPDATE guilds SET level = 10, treasury_turns = 349998, tax_rate = 10 WHERE id = '{GUILD}';
            UPDATE guild_members SET total_turns_contributed = 0, weekly_turns_contributed = 0, last_active_at = {OLD}
            WHERE player_id = '{carol}';
            UPDATE players SET current_hp = 10, last_hp_regen_at = {NOW}, is_recovering = false,
                current_stamina = 10, last_stamina_regen_at = {NOW},
                current_mana = 10, last_mana_regen_at = {NOW} WHERE id = '{carol}';
        """)
        put(carol, 500, 0, NOW)
        standstill = str(Path(program).absolute().with_name("standstill"))
        with server(standstill) as s:
            status, body, _ = s.ask("POST", "/api/v1/hp/rest", carol, {"turns": 100})
            assert status == 200, (status, body)
            # Treasury had 2 turns of headroom (349998 -> 350000).
            assert sql(f"SELECT treasury_turns FROM guilds WHERE id = '{GUILD}';") == [["350000"]]
            assert sql(f"SELECT total_turns_contributed, weekly_turns_contributed FROM guild_members WHERE player_id = '{carol}';") == [["2", "2"]]
            assert sql(f"SELECT last_active_at FROM guild_members WHERE player_id = '{carol}';") == [["2026-06-17 12:00:00"]]
        print("ok service tax through HTTP server against real tables")
    finally:
        sql(f"""
            DELETE FROM guild_logs WHERE guild_id = '{GUILD}';
            DELETE FROM guild_upgrades WHERE guild_id = '{GUILD}';
            DELETE FROM guild_projects WHERE guild_id = '{GUILD}';
            DELETE FROM guild_members WHERE guild_id = '{GUILD}';
            DELETE FROM guilds WHERE id = '{GUILD}';
            DELETE FROM player_achievements WHERE player_id IN ('{alice}','{bob}','{carol}');
            DELETE FROM activity_logs WHERE player_id IN ('{alice}','{bob}','{carol}');
        """)


if __name__ == "__main__":
    test_tax_service(sys.argv[1])
