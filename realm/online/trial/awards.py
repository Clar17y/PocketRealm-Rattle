"""Closed database trial for progress service (and later awards routes)."""

import subprocess
from check import player, sql

NOW = "TIMESTAMP '2026-06-17 12:00:00'"
WEEK_START = "TIMESTAMP '2026-06-15 00:00:00'"
WEEK_END = "TIMESTAMP '2026-06-22 00:00:00'"
NEXT_DAY = "TIMESTAMP '2026-06-18 00:00:00'"


def test_progress():
    who = player(601)
    zone_id = "00000000-0000-4000-8000-000000000601"
    family_id = "00000000-0000-4000-8000-000000000602"
    mob_id = "00000000-0000-4000-8000-000000000603"
    guild_id = "00000000-0000-4000-8000-000000000604"

    sql(f"""
        INSERT INTO zones(id,name,description,zone_type,travel_cost,is_starter)
        VALUES('{zone_id}','Test Meadow','desc','wild',100,true);
        UPDATE players SET current_zone_id='{zone_id}' WHERE id='{who}';
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
        VALUES('{family_id}','Vermin','Nest','Burrow','Warren');
        INSERT INTO mob_templates(id,name,zone_id,level,hp,accuracy,defence,magic_defence,evasion,damage_min,damage_max,xp_reward,encounter_weight,spell_pattern)
        VALUES('{mob_id}','Field Mouse','{zone_id}',1,10,1,1,1,1,1,2,5,10,'[]'::jsonb);
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role)
        VALUES('{family_id}','{mob_id}','trash');
        INSERT INTO player_bestiary(player_id,mob_template_id,kills) VALUES('{who}','{mob_id}',500);
        INSERT INTO player_stats(player_id,total_crafts,total_rares_crafted,total_epics_crafted,updated_at)
        VALUES('{who}',1,1,1,{NOW});
        INSERT INTO guilds(id,name,tag,leader_id,level,xp,treasury_turns,renown)
        VALUES('{guild_id}','ProgressGuild','PRG','{who}',1,0,1000,10);
        INSERT INTO guild_members(guild_id,player_id,role) VALUES('{guild_id}','{who}','leader');
        INSERT INTO guild_contracts(id,guild_id,contract_key,target_value,current_value,status,reward_guild_xp,reward_treasury_turns,reward_renown,week_started_at,expires_at)
        VALUES('00000000-0000-4000-8000-000000000605','{guild_id}','kill_count',5,0,'active',500,5000,50,{WEEK_START},{WEEK_END});
        INSERT INTO player_quests(id,player_id,quest_key,cadence,target_value,current_value,reward_amount,status,filter_value,assigned_at,expires_at)
        VALUES
            ('00000000-0000-4000-8000-000000000606','{who}','kill_prefix','daily',2,0,6,'active','tough',{NOW},{NEXT_DAY}),
            ('00000000-0000-4000-8000-000000000607','{who}','kill_mobs','daily',5,0,4,'active',NULL,{NOW},{NEXT_DAY});
    """)

    subprocess.run(["bin/progress_trial", who, family_id], check=True)

    # Verify quest completion rows
    quests = sql(f"SELECT quest_key,current_value,status,completed_at IS NOT NULL FROM player_quests WHERE player_id='{who}' ORDER BY quest_key")
    assert quests == [["kill_mobs", "5", "completed", "t"], ["kill_prefix", "2", "completed", "t"]], quests

    # The guild belongs to the settlement. Quests alone leave it as it was
    guild = sql(f"SELECT level,xp,treasury_turns,renown FROM guilds WHERE id='{guild_id}'")
    assert guild == [["1", "0", "1000", "10"]], guild
    contract = sql(f"SELECT status,current_value FROM guild_contracts WHERE guild_id='{guild_id}'")
    assert contract == [["active", "0"]], contract
    assert sql(f"SELECT count(*) FROM guild_logs WHERE guild_id='{guild_id}'") == [["0"]]

    # 3 achievements from step 2, 1 from step 3, 1 from step 4. The first death was counted, but not checked
    achs = sql(f"SELECT achievement_id FROM player_achievements WHERE player_id='{who}' ORDER BY achievement_id")
    assert achs == [["craft_epic_1"], ["craft_forge_25"], ["craft_rare_1"], ["craft_total_1"], ["family_vermin_500"]], achs
    counted = sql(f"""SELECT total_crafts,total_forge_upgrades,total_turns_spent,total_deaths,total_salvages,updated_at
        FROM player_stats WHERE player_id='{who}'""")
    assert counted == [["1", "25", "7", "3", "0", "2026-06-17 12:02:01.001"]], counted

    # Verify activity logs: 1 combat, 1 admin_action, 5 achievement
    logs = sql(f"SELECT activity_type, count(*) FROM activity_logs WHERE player_id='{who}' GROUP BY activity_type ORDER BY activity_type")
    assert logs == [["achievement", "5"], ["admin_action", "1"], ["combat", "1"]], logs

    # Verify admin_audit JSON structure
    audit = sql(f"SELECT result->>'action', result->>'amount' FROM activity_logs WHERE player_id='{who}' AND activity_type='admin_action'")
    assert audit == [["grant_tokens", "50"]], audit

    # One line in 60 seconds: step 2 spoke once, step 3 came exactly 60,000 ms later and step 4 one more
    chats = sql(f"SELECT subject_name FROM chat_activities WHERE actor_player_id='{who}' ORDER BY created_at")
    assert chats == [["Apprentice"], ["Epic Forger"]], chats
    silence = sql("SELECT subject,until_ms FROM rattle.cooldowns")
    assert silence == [[f"chat_activity:{who}:achievement", str(1_781_697_600_000 + 121_001 + 60_000)]], silence
    print("ok progress service trial")


if __name__ == "__main__":
    test_progress()
