"""Closed database trial for progress service and awards routes:
concurrency, token conservation, midnight/Monday rollovers, rankings/crowns, and lost COMMIT."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

from check import Proxy, player, put, server, sql, token, turns

NOW = "TIMESTAMP '2026-06-17 12:00:00'"
YESTERDAY = "TIMESTAMP '2026-06-16 00:00:00'"
SUNDAY = "TIMESTAMP '2026-06-14 00:00:00'"
PREV_MONDAY = "TIMESTAMP '2026-06-08 00:00:00'"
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
        INSERT INTO mob_templates(id,name,zone_id,level,hp,accuracy,defence,magic_defence,evasion,
                                  damage_min,damage_max,xp_reward,encounter_weight,spell_pattern)
        VALUES('{mob_id}','Field Mouse','{zone_id}',1,10,1,1,1,1,1,2,5,10,'[]'::jsonb);
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role)
        VALUES('{family_id}','{mob_id}','trash');
        INSERT INTO player_bestiary(player_id,mob_template_id,kills) VALUES('{who}','{mob_id}',500);
        INSERT INTO player_stats(player_id,total_crafts,total_rares_crafted,total_epics_crafted,updated_at)
        VALUES('{who}',1,1,1,{NOW});
        INSERT INTO pvp_ratings(id,player_id,rating,updated_at) VALUES(gen_random_uuid()::text,'{who}',1000,{NOW});
        INSERT INTO guilds(id,name,tag,leader_id,level,xp,treasury_turns,renown)
        VALUES('{guild_id}','ProgressGuild','PRG','{who}',1,0,1000,10);
        INSERT INTO guild_members(guild_id,player_id,role) VALUES('{guild_id}','{who}','leader');
        INSERT INTO guild_contracts(id,guild_id,contract_key,target_value,current_value,status,
                                    reward_guild_xp,reward_treasury_turns,reward_renown,week_started_at,expires_at)
        VALUES('00000000-0000-4000-8000-000000000605','{guild_id}','kill_count',5,0,'active',500,5000,50,{WEEK_START},{WEEK_END});
        INSERT INTO player_quests(id,player_id,quest_key,cadence,target_value,current_value,reward_amount,
                                  status,filter_value,assigned_at,expires_at)
        VALUES
            ('00000000-0000-4000-8000-000000000606','{who}','kill_prefix','daily',2,0,6,'active','tough',{NOW},{NEXT_DAY}),
            ('00000000-0000-4000-8000-000000000607','{who}','kill_mobs','daily',5,0,4,'active',NULL,{NOW},{NEXT_DAY}),
            ('00000000-0000-4000-8000-000000000608','{who}','pvp_wins','daily',2,0,5,'active',NULL,{NOW},{NEXT_DAY}),
            ('00000000-0000-4000-8000-000000000609','{who}','pvp_damage','daily',25,0,5,'active',NULL,{NOW},{NEXT_DAY});
    """)

    subprocess.run(["bin/progress_trial", who, family_id], check=True)

    # Verify quest completion rows
    quests = sql(f"""SELECT quest_key,current_value,status,completed_at IS NOT NULL
                     FROM player_quests WHERE player_id='{who}' ORDER BY quest_key""")
    assert quests == [
        ["kill_mobs", "5", "completed", "t"], ["kill_prefix", "2", "completed", "t"],
        ["pvp_damage", "25", "completed", "t"], ["pvp_wins", "2", "completed", "t"],
    ], quests

    # The guild belongs to the settlement. Quests alone leave it as it was
    guild = sql(f"SELECT level,xp,treasury_turns,renown FROM guilds WHERE id='{guild_id}'")
    assert guild == [["1", "0", "1000", "10"]], guild
    contract = sql(f"SELECT status,current_value FROM guild_contracts WHERE guild_id='{guild_id}'")
    assert contract == [["active", "0"]], contract
    assert sql(f"SELECT count(*) FROM guild_logs WHERE guild_id='{guild_id}'") == [["0"]]

    # Two Arena wins unlock one badge. The first death was counted, but not checked.
    achs = sql(f"SELECT achievement_id FROM player_achievements WHERE player_id='{who}' ORDER BY achievement_id")
    assert achs == [
        ["combat_pvp_1"], ["craft_epic_1"], ["craft_forge_25"], ["craft_rare_1"], ["craft_total_1"], ["family_vermin_500"],
    ], achs
    counted = sql(f"""SELECT total_crafts,total_forge_upgrades,total_turns_spent,total_deaths,total_salvages,updated_at
        FROM player_stats WHERE player_id='{who}'""")
    assert counted == [["1", "25", "7", "3", "0", "2026-06-17 12:02:01.001"]], counted

    # Verify one log per achievement and one each for combat and administration.
    logs = sql(f"SELECT activity_type, count(*) FROM activity_logs WHERE player_id='{who}' GROUP BY activity_type ORDER BY activity_type")
    assert logs == [["achievement", "6"], ["admin_action", "1"], ["combat", "1"]], logs

    # Verify admin_audit JSON structure
    audit = sql(f"SELECT result->>'action', result->>'amount' FROM activity_logs WHERE player_id='{who}' AND activity_type='admin_action'")
    assert audit == [["grant_tokens", "50"]], audit

    # One line in 60 seconds: step 2 spoke once, step 3 came exactly 60,000 ms later and step 4 one more
    chats = sql(f"SELECT subject_name FROM chat_activities WHERE actor_player_id='{who}' ORDER BY created_at")
    assert chats == [["Apprentice"], ["Epic Forger"]], chats
    silence = sql("SELECT subject,until_ms FROM rattle.cooldowns")
    assert silence == [[f"chat_activity:{who}:achievement", str(1_781_697_600_000 + 121_001 + 60_000)]], silence
    print("ok progress service trial")


def seed_shop_items():
    sql("""
        INSERT INTO shop_items(id,key,name,description,cost,category,weekly_limit,lifetime_limit,
                               buff_type,buff_value,buff_uses,enabled,sort_order)
        VALUES
          ('00000000-0000-4000-8000-000000000701','attribute_reset_scroll','Reset','Reset attributes',40,'reset',
           1,NULL,NULL,NULL,NULL,true,10),
          ('00000000-0000-4000-8000-000000000702','xp_boost_scroll','XP Boost Scroll','+10% XP',50,'buff',
           NULL,NULL,'xp_boost',0.1,100,true,20),
          ('00000000-0000-4000-8000-000000000703','title_token_hoarder','Token Hoarder','Unlock Token Hoarder',1000,'prestige',
           NULL,1,NULL,NULL,NULL,true,30)
        ON CONFLICT (key) DO NOTHING;
    """)


def compete(server, method, path, who, count=10):
    payload = {} if method == "POST" else None
    with ThreadPoolExecutor(count) as pool:
        jobs = [pool.submit(server.ask, method, path, who, payload) for _ in range(count)]
        return [job.result()[:2] for job in jobs]


def test_concurrent_claims_and_rerolls(s):
    who = player(610)
    put(who, 500, 0, NOW)
    sql(f"UPDATE players SET character_level=20 WHERE id='{who}'")
    status, init, _ = s.ask("GET", "/api/v1/quests", who)
    assert status == 200 and len(init["quests"]) == 4, init
    dailies = [q for q in init["quests"] if q["cadence"] == "daily"]

    # Concurrent rerolls on same daily quest: exactly 1 succeeds
    results = compete(s, "POST", f"/api/v1/quests/{dailies[0]['id']}/reroll", who, 6)
    ok_rerolls = [r for r in results if r[0] == 200]
    bad_rerolls = [r for r in results if r[0] == 400]
    assert len(ok_rerolls) == 1 and len(bad_rerolls) == 5, results
    assert sql(f"SELECT rerolls_used FROM player_quest_state WHERE player_id='{who}'") == [["1"]]

    # Complete all 4 quests
    sql(f"""UPDATE player_quests SET status='completed',current_value=target_value,completed_at={NOW}
            WHERE player_id='{who}' AND status='active'""")
    status, listed, _ = s.ask("GET", "/api/v1/quests", who)
    assert status == 200
    all_quests = listed["quests"]
    target_q = all_quests[0]

    # Concurrent double claim on the same quest: exactly 1 succeeds
    results = compete(s, "POST", f"/api/v1/quests/{target_q['id']}/claim", who, 10)
    assert sum(1 for st, _ in results if st == 200) == 1, results
    assert sum(1 for st, b in results if st == 400 and b["error"]["code"] == "QUEST_NOT_CLAIMABLE") == 9, results

    # Claim remaining quests
    expected_tokens = target_q["rewardAmount"]
    for q in all_quests[1:]:
        st, body, _ = s.ask("POST", f"/api/v1/quests/{q['id']}/claim", who, {})
        assert st == 200, body
        expected_tokens += q["rewardAmount"]

    # Concurrent daily bonus claims: exactly 1 succeeds (level 20 => 5 + 10 = 15)
    results = compete(s, "POST", "/api/v1/quests/bonus", who, 10)
    assert sum(1 for st, b in results if st == 200 and b["tokensAwarded"] == 15) == 1, results
    assert sum(1 for st, b in results if st == 400 and b["error"]["code"] == "ALREADY_CLAIMED") == 9, results
    expected_tokens += 15
    assert sql(f"SELECT quest_tokens FROM player_quest_state WHERE player_id='{who}'") == [[str(expected_tokens)]]

    # Concurrent achievement reward claims (1000 turns): exactly 1 succeeds
    sql(f"INSERT INTO player_achievements(player_id,achievement_id,unlocked_at) VALUES('{who}','explore_zones_3',{NOW})")
    results = compete(s, "POST", "/api/v1/achievements/explore_zones_3/claim", who, 10)
    assert sum(1 for st, _ in results if st == 200) == 1, results
    assert sum(1 for st, b in results if st == 400 and b["error"]["code"] == "ALREADY_CLAIMED") == 9, results
    assert turns(who) == 1500
    print("ok concurrent duplicate quest/bonus/achievement claims and rerolls")


def test_midnight_and_monday_rollovers(s):
    # Midnight rollover (mid-week): expires dailies, keeps weekly, resets rerolls and daily_bonus_claimed
    a = player(611)
    sql(f"""
        INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,daily_bonus_claimed,rerolls_used,quest_tokens)
        VALUES(gen_random_uuid()::text,'{a}',{YESTERDAY},{WEEK_START},true,1,25);
        INSERT INTO player_quests(id,player_id,quest_key,cadence,target_value,current_value,reward_amount,status,assigned_at,expires_at)
        VALUES
            ('00000000-0000-4000-8000-000000000611','{a}','kill_mobs','daily',15,5,4,'active',{YESTERDAY},{NOW}),
            ('00000000-0000-4000-8000-000000000612','{a}','weekly_kills','weekly',75,20,18,'active',{WEEK_START},{WEEK_END});
    """)
    st, body, _ = s.ask("GET", "/api/v1/quests", a)
    assert st == 200, body
    assert body["state"]["dailyBonusClaimed"] is False and body["state"]["rerollsUsed"] == 0 and body["state"]["questTokens"] == 25
    dailies = [q for q in body["quests"] if q["cadence"] == "daily"]
    weeklies = [q for q in body["quests"] if q["cadence"] == "weekly"]
    assert len(dailies) == 3 and len(weeklies) == 1
    assert weeklies[0]["id"] == "00000000-0000-4000-8000-000000000612" and weeklies[0]["currentValue"] == 20
    assert sql("SELECT status FROM player_quests WHERE id='00000000-0000-4000-8000-000000000611'") == [["expired"]]

    # Monday rollover: expires both old dailies and old weekly, creates 3 dailies + 1 new weekly
    b = player(612)
    sql(f"""
        INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,daily_bonus_claimed,rerolls_used,quest_tokens)
        VALUES(gen_random_uuid()::text,'{b}',{SUNDAY},{PREV_MONDAY},true,1,10);
        INSERT INTO player_quests(id,player_id,quest_key,cadence,target_value,current_value,reward_amount,status,assigned_at,expires_at)
        VALUES
            ('00000000-0000-4000-8000-000000000613','{b}','kill_mobs','daily',15,5,4,'active',{SUNDAY},{WEEK_START}),
            ('00000000-0000-4000-8000-000000000614','{b}','weekly_kills','weekly',75,50,18,'active',{PREV_MONDAY},{WEEK_START});
    """)
    visits = compete(s, "GET", "/api/v1/quests", b, 6)
    body = visits[0][1]
    assert all(st == 200 and result == body for st, result in visits), visits
    assert sql(f"SELECT count(*) FROM player_quests WHERE player_id='{b}' AND status='active'") == [["4"]]
    assert len([q for q in body["quests"] if q["cadence"] == "daily"]) == 3
    weeklies = [q for q in body["quests"] if q["cadence"] == "weekly"]
    assert len(weeklies) == 1 and weeklies[0]["id"] != "00000000-0000-4000-8000-000000000614" and weeklies[0]["currentValue"] == 0
    assert sql("SELECT status FROM player_quests WHERE id='00000000-0000-4000-8000-000000000614'") == [["expired"]]
    print("ok midnight and Monday rollovers")


def test_order_and_title(s):
    who = player(701)
    st, body, _ = s.ask("GET", "/api/v1/quests", who)
    assert st == 200, body
    daily = [q for q in body["quests"] if q["cadence"] == "daily"]
    times = [q["assignedAt"] for q in daily]
    assert times == ["2026-06-17T12:00:00.003Z", "2026-06-17T12:00:00.002Z", "2026-06-17T12:00:00.001Z"], times
    assert body["quests"][-1]["cadence"] == "weekly" and body["quests"][-1]["assignedAt"] == "2026-06-17T12:00:00.000Z"
    sql(f"UPDATE player_quests SET current_value=1 WHERE id='{daily[0]['id']}'")
    again = s.ask("GET", "/api/v1/quests", who)[1]
    assert [q["id"] for q in body["quests"]] == [q["id"] for q in again["quests"]]
    title = "/api/v1/achievements/title"
    assert s.ask("PUT", title, who, {"achievementId": ""})[:2] == (200, {"activeTitle": ""})
    assert sql(f"SELECT active_title='' FROM players WHERE id='{who}'") == [["t"]]
    assert s.ask("PUT", title, who, {"achievementId": None})[:2] == (200, {"activeTitle": None})
    assert sql(f"SELECT active_title IS NULL FROM players WHERE id='{who}'") == [["t"]]
    assert s.ask("PUT", title, player(90001), {"achievementId": None})[0] == 500
    print("ok daily order after updates, empty and null titles, missing player")


def test_multi_player_token_conservation(s):
    seed_shop_items()
    actors = [player(620 + i) for i in range(4)]
    for i, who in enumerate(actors, 620):
        s.tokens[who] = token(who, accountId=f"account-{i}")
        sql(f"""
            UPDATE accounts SET role='admin' WHERE id='account-{i}';
            INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,quest_tokens)
            VALUES(gen_random_uuid()::text,'{who}',{NOW},{NOW},200)
            ON CONFLICT (player_id) DO UPDATE SET quest_tokens=200;
        """)

    # Each player runs concurrent admin grants (+100 x 3) and shop purchases (attr reset weekly_limit=1 cost 40 x 4, xp boost buff x 4)
    jobs = []
    for who in actors:
        for _ in range(3):
            jobs.append((who, "POST", "/api/v1/admin/tokens/grant", {"amount": 100}))
        for _ in range(4):
            jobs.append((who, "POST", "/api/v1/shop/purchase/00000000-0000-4000-8000-000000000701", {}))
        for _ in range(4):
            jobs.append((who, "POST", "/api/v1/shop/purchase/00000000-0000-4000-8000-000000000702", {}))

    with ThreadPoolExecutor(16) as pool:
        futs = [(who, path, pool.submit(s.ask, m, path, who, b)) for who, m, path, b in jobs]
        tally = {who: {"grant": 0, "attr": 0, "xp": 0} for who in actors}
        for who, path, fut in futs:
            st, body, _ = fut.result()
            if path.endswith("/grant"):
                assert st == 200, body
                tally[who]["grant"] += 1
            elif path.endswith("0701"):
                if st == 200:
                    tally[who]["attr"] += 1
                else:
                    assert st == 400 and body["error"]["code"] == "WEEKLY_LIMIT_REACHED", body
            else:
                if st == 200:
                    tally[who]["xp"] += 1
                else:
                    assert st == 400 and body["error"]["code"] == "BUFF_ALREADY_ACTIVE", body

    for who in actors:
        assert tally[who] == {"grant": 3, "attr": 1, "xp": 1}, tally[who]
        # 200 initial + 3*100 grants - 40 attr - 50 xp = 410
        assert sql(f"SELECT quest_tokens FROM player_quest_state WHERE player_id='{who}'") == [["410"]]
        assert sql(f"SELECT count(*) FROM player_shop_purchases WHERE player_id='{who}'") == [["2"]]
    print("ok multi-player concurrent grants and shop limits conserve token sums")


def test_rankings_ties_and_crowns(s):
    p1, p2, p3 = player(630), player(631), player(632)
    sql(f"""
        UPDATE players SET character_level=50, character_xp=500000 WHERE id IN ('{p1}','{p2}');
        UPDATE players SET character_level=49, character_xp=400000 WHERE id='{p3}';
        INSERT INTO player_skills(id,player_id,skill_type,level,xp)
        VALUES
            (gen_random_uuid()::text,'{p1}','melee',40,100000),
            (gen_random_uuid()::text,'{p2}','melee',40,100000),
            (gen_random_uuid()::text,'{p1}','mining',30,50000),
            (gen_random_uuid()::text,'{p3}','melee',25,30000)
        ON CONFLICT (player_id,skill_type) DO UPDATE SET level=EXCLUDED.level,xp=EXCLUDED.xp;
        INSERT INTO player_crowns(id,player_id,category,realm_id,rank,week_start)
        VALUES
            (gen_random_uuid()::text,'{p1}','character_level','permanent',1,{WEEK_START}),
            (gen_random_uuid()::text,'{p1}','total_kills','permanent',2,{WEEK_START}),
            (gen_random_uuid()::text,'{p2}','character_level','permanent',1,{WEEK_START}),
            (gen_random_uuid()::text,'{p2}','pvp_rating','permanent',1,{WEEK_START}),
            (gen_random_uuid()::text,'{p3}','skill_melee','permanent',3,{WEEK_START});
    """)

    # Ties on character_level=50: p2 (id ...0631) ranks ahead of p1 (id ...0630) by id DESC
    st, board, _ = s.ask("GET", "/api/v1/leaderboard/character_level", p1)
    assert st == 200, board
    top2 = [(e["score"], e["username"]) for e in board["entries"][:2]]
    assert top2[0][0] == 50 and top2[1][0] == 50
    assert board["myRank"]["rank"] == 2 and board["myRank"]["crowns"] == {"gold": 1, "silver": 0, "bronze": 0}

    # The online catalog extends the 18 character, skill and kill boards.
    st, cats, _ = s.ask("GET", "/api/v1/leaderboard/categories")
    assert st == 200
    slugs = [c["slug"] for g in cats["groups"] for c in g["categories"]]
    assert len(slugs) == 28
    for slug in slugs:
        st, b, _ = s.ask("GET", f"/api/v1/leaderboard/{slug}", p1)
        assert st == 200 and b["category"] == slug, (slug, st, b)

    # Crowns ranking: p2 has 2 gold (total 2) > p1 has 1 gold 1 silver (total 2) > p3 has 1 bronze (total 1)
    st, crowns, _ = s.ask("GET", "/api/v1/leaderboard/crowns", p1)
    assert st == 200 and crowns["totalPlayers"] == 3, crowns
    assert crowns["entries"][0]["crowns"] == {"gold": 2, "silver": 0, "bronze": 0, "total": 2}
    assert crowns["entries"][1]["crowns"] == {"gold": 1, "silver": 1, "bronze": 0, "total": 2}
    assert crowns["myRank"]["rank"] == 2
    st, summary, _ = s.ask("GET", "/api/v1/leaderboard/public-summary")
    assert st == 200 and len(summary["crownCollectors"]) == 3 and summary["lastRefreshedAt"] is not None, summary
    print("ok 28 rankings with ties and crown collectors")


def test_weekly_crowns(s):
    monday = 1_781_481_600_000
    first, second, third, bot, newcomer = (player(i) for i in range(650, 655))
    sql(f"""
        UPDATE players SET is_bot=true WHERE id='{bot}';
        INSERT INTO pvp_ratings(id,player_id,rating,updated_at)
        VALUES (gen_random_uuid()::text,'{bot}',1000,{NOW}), (gen_random_uuid()::text,'{second}',1000,{NOW})
        ON CONFLICT (player_id) DO UPDATE SET rating=1000;
        INSERT INTO player_skills(id,player_id,skill_type,level,xp)
        SELECT gen_random_uuid()::text,id,'mining',10,1000 FROM players
        WHERE id IN ('{first}','{second}','{third}')
        ON CONFLICT (player_id,skill_type) DO UPDATE SET level=10,xp=1000;
    """)
    # A six-way tie in the seasonal realm exercises the cap of five crowns.
    contestants = [player(i) for i in range(660, 666)]
    sql(f"""
        INSERT INTO seasons(id,name,status,starts_at,ends_at)
        VALUES('awards-season','Summer','active',{PREV_MONDAY},{WEEK_END}+INTERVAL '1 day'),
              ('past-season','Spring','ended',{PREV_MONDAY},{WEEK_START});
        UPDATE players SET season_id='awards-season' WHERE id BETWEEN '{contestants[0]}' AND '{contestants[-1]}';
        UPDATE players SET season_id='past-season' WHERE id='{player(666)}';
    """)
    # The first two simultaneous jobs establish one baseline and pay nobody.
    subprocess.run(["bin/awards_trial", str(monday), "0"], check=True)
    assert sql("SELECT count(*) FROM player_crowns") == [["5"]]
    sql(f"""
        UPDATE players SET character_xp=character_xp+200 WHERE season_id IN ('awards-season','past-season');
        UPDATE players SET character_xp=character_xp+100 WHERE id IN ('{first}','{second}');
        UPDATE players SET character_xp=character_xp+50 WHERE id='{third}';
        UPDATE pvp_ratings SET rating=rating+CASE WHEN player_id='{bot}' THEN 100 ELSE 1 END
            WHERE player_id IN ('{bot}','{second}');
        UPDATE player_skills SET xp=xp+80 WHERE player_id='{first}' AND skill_type='mining';
        INSERT INTO player_skills(id,player_id,skill_type,level,xp)
            VALUES(gen_random_uuid()::text,'{newcomer}','weaving',90,999999);
    """)
    for category, scores in [("character_level", [100, 100, 50]), ("character_xp", [100, 100, 50]),
                             ("skill_mining", [80]), ("total_skill_level", [80]), ("skill_weaving", []),
                             ("pvp_rating", [100, 1])]:
        st, result, _ = s.ask("GET", f"/api/v1/leaderboard/{category}?period=weekly", first)
        assert st == 200 and result["period"] == "weekly", (category, result)
        assert [entry["score"] for entry in result["entries"]] == scores, result
        if category == "character_level":
            assert result["myRank"]["rank"] == 2, result
    st, summary, _ = s.ask("GET", "/api/v1/leaderboard/public-summary")
    assert st == 200 and [(e["category"], e["score"]) for e in summary["weeklyLeaders"]] == [
        ("character_xp", 100), ("pvp_rating", 100)
    ], summary

    st, seasonal, _ = s.ask("GET", "/api/v1/leaderboard/character_xp?period=weekly&seasonId=awards-season", first)
    assert st == 200 and seasonal["totalPlayers"] == 6 and seasonal["myRank"] is None, seasonal
    assert sql("SELECT count(*) FROM rattle.week_scores WHERE realm='past-season'") == [["0"]]
    # A viewer outside the first page keeps a private rank. A centered page ends at the last player.
    viewer = sql("""SELECT id FROM players WHERE season_id IS NULL AND NOT is_bot
                    ORDER BY character_level, id COLLATE "C" LIMIT 1""")[0][0]
    st, board, _ = s.ask("GET", "/api/v1/leaderboard/character_level?around_me=true", viewer)
    assert st == 200 and len(board["entries"]) == 25 and board["myRank"]["playerId"] == viewer, board
    assert board["entries"][-1]["rank"] == board["totalPlayers"] == board["myRank"]["rank"], board
    assert all("playerId" not in row and "isAdmin" not in row for row in board["entries"])
    # The following Monday pays once. A tied first place skips silver. The PvP bot cannot earn a crown.
    next_monday = monday + 604_800_000
    subprocess.run(["bin/awards_trial", str(next_monday), "1"], check=True)
    subprocess.run(["bin/awards_trial", str(next_monday + 60_000), "0"], check=True)
    earned = sql(f"""SELECT category,player_id,rank FROM player_crowns
        WHERE player_id IN ('{first}','{second}','{third}','{bot}','{newcomer}')
        AND realm_id='permanent' AND week_start={WEEK_START} ORDER BY category,player_id""")
    expected = [[cat, who, rank] for cat in ("character_level", "character_xp")
                for who, rank in ((first, "1"), (second, "1"), (third, "3"))]
    expected.extend([["pvp_rating", second, "1"], ["skill_mining", first, "1"], ["total_skill_level", first, "1"]])
    assert earned == expected, earned
    assert sql(f"""SELECT count(*) FROM player_achievements
        WHERE player_id='{first}' AND achievement_id='crowns_progression_3'""") == [["1"]]
    seasonal = sql("""SELECT player_id,rank,count(*) FROM player_crowns
                      WHERE realm_id='awards-season' GROUP BY player_id,rank ORDER BY player_id""")
    assert seasonal == [[pid, "1", "2"] for pid in contestants[1:]], seasonal
    assert sql("SELECT count(*) FROM chat_messages WHERE message='Weekly crowns awarded! 19 crowns earned this week.'") == [["1"]]
    print("ok weekly XP deltas, bot filtering, ties, duplicate clock jobs, achievements and world message")


def test_lost_commit_shop_purchase(program):
    import time
    seed_shop_items()
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=2) as s:
        # Warm up Visit throttle (60s per player) so proxy cuts the shop purchase COMMIT, not Visit
        for pid in (player(640), player(641), player(642)):
            st, _, _ = s.ask("GET", "/api/v1/achievements/title", pid)
            assert st == 200
        time.sleep(0.2)

        for i, cut in enumerate(("before", "after", "gone"), 640):
            who = player(i)
            sql(f"""
                INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,quest_tokens)
                VALUES(gen_random_uuid()::text,'{who}',{NOW},{NOW},1500);
            """)
            before_probes = proxy.probes
            proxy.plan = cut
            st, body, _ = s.ask("POST", "/api/v1/shop/purchase/00000000-0000-4000-8000-000000000703", who, {})
            if cut == "gone":
                assert st == 500 and body["error"]["code"] == "RESULT_UNKNOWN", (st, body)
                proxy.plan = None
            else:
                assert proxy.plan is None, f"{cut} did not fire"
                assert st == 200 and body["newBalance"] == 500, (st, body)
                if cut == "after":
                    assert proxy.probes > before_probes
            assert sql(f"SELECT quest_tokens FROM player_quest_state WHERE player_id='{who}'") == [["500"]]
            assert sql(f"SELECT count(*) FROM player_shop_purchases WHERE player_id='{who}'") == [["1"]]
            assert sql(f"""SELECT count(*) FROM player_achievements
                           WHERE player_id='{who}' AND achievement_id='shop_title_token_hoarder'""") == [["1"]]
            assert sql(f"SELECT count(*) FROM activity_logs WHERE player_id='{who}' AND activity_type='achievement'") == [["1"]]
    print("ok lost COMMIT during expensive prestige shop purchase (before, after, gone)")


if __name__ == "__main__":
    test_progress()
    if len(sys.argv) > 1:
        online_bin = str(Path(sys.argv[1]).absolute())
        standstill_bin = str(Path(sys.argv[1]).absolute().with_name("standstill"))
        with server(standstill_bin) as s:
            test_concurrent_claims_and_rerolls(s)
            test_midnight_and_monday_rollovers(s)
            test_multi_player_token_conservation(s)
        # These batches share the database. Reset the per-address window between
        # them because the fixed clock never advances. They compare each ranking with the rows of that moment.
        with server(standstill_bin, RANKING_SECONDS=0) as s:
            test_order_and_title(s)
            test_rankings_ties_and_crowns(s)
        with server(standstill_bin, RANKING_SECONDS=0) as s:
            test_weekly_crowns(s)
        test_lost_commit_shop_purchase(online_bin)
