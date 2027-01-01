"""Exercise the real office routes and receipts against the disposable trial database."""

from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import sys
import time

from check import Proxy, Session, ids, player, server, soon, sql, token, waits

ADMIN = player(97)
WHEEL = "/api/v1/casino/roulette/"
RED = (1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36)
SEASONS = "/api/v1/admin/seasons"
# A forgotten round can lie below the newest one, so no check may ask for just any round without a result.
NEWEST = "SELECT id FROM roulette_rounds WHERE spin_number=(SELECT max(spin_number) FROM roulette_rounds)"


def seed():
    sql("""
        UPDATE accounts SET role='admin' WHERE id='account-97';
        INSERT INTO zones (id,name,zone_type,travel_cost,is_starter) VALUES ('town','Office Town','town',1,true);
        UPDATE players SET current_zone_id='town',gold=10000 WHERE account_id IN ('account-1','account-2','account-3');
        INSERT INTO item_templates (id,name,item_type,max_durability) VALUES ('gift','Gift','weapon',99);
        INSERT INTO mob_templates (id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('mouse','Mouse','town',10,2,1,1,1,3,5);
        INSERT INTO crafting_recipes (id,skill_type,required_level,result_template_id,turn_cost,xp_reward,materials)
            VALUES ('make','weaponsmithing',1,'gift',1,5,'[{"templateId":"gift","itemTemplateId":"gift","quantity":1}]');
    """)


def client(s):
    for i in (1, 2, 3, 97):
        s.tokens[player(i)] = token(player(i), accountId=f"account-{i}", username=f"Trial{i}")


def post(s, path, payload=None):
    status, body, _ = s.ask("POST", path, ADMIN, payload)
    assert status in (200, 201), (path, status, body)
    return body


def wagers(s, other, pool):
    def bet(i):
        who, color = (1, "red") if i < 13 else (2, "black")
        return (s, other)[i % 2].ask("POST", WHEEL + "bet", player(who),
                                      {"betType": color, "betValue": color, "amount": 10})[:2]

    answers = list(pool.map(bet, range(19)))
    assert sorted(status for status, _ in answers) == [200] * 18 + [400], answers
    assert [body["error"]["code"] for status, body in answers if status == 400] == ["BET_LIMIT"]
    assert len({body["roundId"] for status, body in answers if status == 200}) == 1
    assert sql("SELECT count(*) FROM roulette_rounds") == [["1"]]
    assert sql("""SELECT p.gold,s.total_bets_placed,s.total_gold_wagered FROM players p JOIN player_stats s ON s.player_id=p.id
                  WHERE p.account_id IN ('account-1','account-2') ORDER BY p.account_id""") == [
        ["9880", "12", "120"], ["9940", "6", "60"]]
    # Cover zero too, so every possible spin must credit a winner.
    status, body, _ = s.ask("POST", WHEEL + "bet", player(3), {"betType": "straight", "betValue": "0", "amount": 10})
    assert status == 200, body
    sql("UPDATE roulette_rounds SET started_at=now() AT TIME ZONE 'UTC' - interval '61 seconds'")
    subprocess.run(["./bin/office_clock", str(time.time_ns() // 1_000_000)], check=True, timeout=30)
    assert sql("SELECT result IS NOT NULL FROM roulette_rounds") == [["t"]]
    samples = sql("""SELECT action,route,request_count,success_count,client_error_count,server_error_count,avg_ms,
                            min_ms,max_ms,p95_ms,duration_histogram->'counts'->>1
                     FROM api_latency_snapshots ORDER BY action""")
    all_actions = "/api/v1/admin/analytics/latency?period=24h"
    status, full, _ = s.ask("GET", all_actions, ADMIN)
    blank_status, blank, _ = s.ask("GET", all_actions + "&action=", ADMIN)
    assert status == blank_status == 200, (full, blank)
    expected_samples = [
        ["combat.site", "/api/v1/combat/sites", "1", "1", "0", "0", "25.6", "26", "26", "26", "1"],
        ["combat.start", "/api/v1/combat/start", "4", "2", "1", "1", "40", "10", "100", "100", "1"],
        ["inventory.action", "/api/v1/inventory/loot/:id", "1", "0", "1", "0", "12", "12", "12", "12", "0"],
        ["pvp.action", "/api/v1/pvp/history/:id", "1", "0", "1", "0", "12", "12", "12", "12", "0"],
    ]
    assert (samples, blank["actions"], blank["series"]) == (expected_samples, full["actions"], full["series"]), (
        samples, full["actions"], blank["actions"])
    status, report, _ = s.ask("GET", "/api/v1/admin/analytics/latency?period=24h&action=combat.start", ADMIN)
    assert status == 200 and len(report["actions"]) == len(report["series"]) == 1, report
    assert next(iter(report["series"][0])) == "bucketStart", report
    point = report["series"][0]
    assert (point["activeConnections"], point["connectedPlayers"], point["memoryUsageMb"]) == (4, 3, 12.5), point
    assert next(iter(report["actions"][0])) == "action", report
    for point in (report["actions"][0], report["series"][0]):
        assert point["requestCount"] == 4 and point["avgMs"] == 40 and point["errorRate"] == 0.5, point
        assert point["p50Ms"] == 25 and point["p95Ms"] == 100, point

    def settle(i):
        status, body, _ = (s, other)[i % 2].ask("GET", WHEEL + "round", player(1 + i % 3))
        assert status == 200 and body["phase"] == "result", (status, body)
        return body["result"]

    # The five-second display window can expire during the separate latency checks on a busy host.
    assert sql("SELECT resolved_at >= started_at + interval '60 seconds' FROM roulette_rounds") == [["t"]]
    sql("UPDATE roulette_rounds SET resolved_at=now() AT TIME ZONE 'UTC'")
    results = set(pool.map(settle, range(8)))
    assert len(results) == 1, results
    number = results.pop()
    red = number in RED
    totals = [240 if red else 0, 120 if number and not red else 0, 360 if not number else 0]
    actual = sql("""SELECT p.gold,count(b.payout),sum(b.amount),sum(b.payout) FROM roulette_bets b JOIN players p ON p.id=b.player_id
                    GROUP BY p.id ORDER BY p.account_id""")
    expected = [[10000 - count * 10 + paid, count, count * 10, paid] for count, paid in zip((12, 6, 1), totals)]
    assert [list(map(int, row)) for row in actual] == expected, (actual, expected)
    print("19 bets paid once across three accounts, one excess bet refused, eight readers agree",
          "two clock submissions, one result event, seven samples in two competing flushes")


def late_bet(s, other, proxy):
    sql("""UPDATE roulette_rounds SET started_at=started_at-interval '10 seconds',
           resolved_at=resolved_at-interval '10 seconds'""")
    initial = int(sql("SELECT gold FROM players WHERE account_id='account-1'")[0][0])
    for kind, value in (("red", "red"), ("black", "black"), ("straight", "-0")):
        bet = {"betType": kind, "betValue": value, "amount": 10}
        status, body, _ = s.ask("POST", WHEEL + "bet", player(1), bet)
        assert status == 200, body
    assert sql("SELECT count(*),count(result) FROM roulette_rounds") == [["2", "1"]]
    sql("UPDATE roulette_rounds SET started_at=now() AT TIME ZONE 'UTC'-interval '61 seconds' WHERE result IS NULL")
    before = proxy.probes
    proxy.plan = "after"
    for app in (s, other):
        status, body, _ = app.ask("POST", WHEEL + "bet", player(1), bet)
        assert status == 400 and body["error"]["code"] == "BETTING_CLOSED", body
    assert proxy.plan is None and proxy.probes > before
    result, count, paid, gold = sql("""
        SELECT r.result,count(b.payout),sum(b.payout),p.gold FROM roulette_rounds r
        JOIN roulette_bets b ON b.round_id=r.id JOIN players p ON p.id=b.player_id
        WHERE r.spin_number=(SELECT max(spin_number) FROM roulette_rounds)
        GROUP BY r.result,p.gold""")[0]
    expected = 360 if result == "0" else 20
    assert (int(count), int(paid), int(gold)) == (3, expected, initial - 30 + expected)
    assert not sql("SELECT 1 FROM rattle.roulette_phase WHERE round_id=(SELECT id FROM roulette_rounds ORDER BY spin_number DESC LIMIT 1)")
    assert s.ask("GET", WHEEL + "round", player(1))[1]["phase"] == "result"
    assert sql("SELECT phase FROM rattle.roulette_phase") == [["result"]]
    print("one successor, two late refusals, payment kept exactly once after lost COMMIT reply, next view announces phase")


def season(s, proxy, pool):
    sid = post(s, SEASONS, {"name": "Harvest", "startsAt": "2026-01-01T00:00:00Z",
                             "endsAt": "2026-12-31T00:00:00Z"})["season"]["id"]
    path = SEASONS + "/" + sid + "/"
    before = proxy.probes
    proxy.plan = "before"
    post(s, path + "bootstrap")
    assert proxy.plan is None and proxy.probes > before
    assert sql("""SELECT count(*) FROM crafting_recipes c JOIN item_templates i ON c.result_template_id=i.id
                  WHERE c.season_id IS NOT NULL AND c.season_id=i.season_id AND c.materials->0->>'templateId'=i.id
                  AND c.materials->0->>'itemTemplateId'=i.id""") == [["1"]]
    assert s.ask("POST", path + "bootstrap", ADMIN)[0] == 409
    post(s, path + "activate")
    sql("""
        INSERT INTO players (id,account_id,username,season_id,gold,character_level,character_xp)
            SELECT 'crop','account-4','HarvestFour',id,500,28,78400 FROM seasons WHERE status='active';
        UPDATE accounts SET active_player_id='crop' WHERE id='account-4';
        INSERT INTO player_skills (id,player_id,skill_type,xp,level) VALUES ('crop-skill','crop','mining',400,2);
        INSERT INTO items (id,owner_id,template_id) VALUES ('keep','crop','gift');
        INSERT INTO items (id,owner_id,template_id) SELECT 'discard','crop',id FROM item_templates WHERE season_id IS NOT NULL AND name='Gift';
        INSERT INTO season_reward_tiers (id,season_id,category,min_rank,max_rank,rewards)
            SELECT 'tier',id,'character_level',1,1,'{"achievementId":"first","exclusiveItemTemplateIds":["gift","gift"]}'
            FROM seasons WHERE status='active';
    """)
    post(s, path + "end")
    sql("""INSERT INTO season_archives(id,account_id,season_id,username,character_level,character_xp,
                                       attributes,skills,stats,rewards_earned)
            SELECT 'edited-archive',account_id,season_id,username,character_level,character_xp,attributes,'[]','{}','null'::jsonb
            FROM players WHERE id='crop'""")
    try:
        for _ in range(2):
            assert post(s, path + "evaluate-rewards")["hallOfFameEntries"] == 1
            earned = sql("""SELECT jsonb_typeof(rewards_earned),rewards_earned->'character_level'->>'rank',
                                   rewards_earned - 'character_level' FROM season_archives WHERE id='edited-archive'""")
            assert earned == [["object", "1", "{}"]], earned
    finally:
        sql("DELETE FROM season_archives WHERE id='edited-archive'")
    assert sql("SELECT count(*) FROM hall_of_fame_entries") == [["1"]]
    assert sql("SELECT count(*) FROM player_achievements WHERE achievement_id='first'") == [["1"]]
    assert sql("SELECT count(*) FROM items WHERE is_soulbound AND in_stash AND template_id='gift'") == [["1"]]
    before = proxy.probes
    proxy.plan = "after"
    sql(f"""INSERT INTO guilds(id,season_id,name,tag,leader_id)
            VALUES ('autumn','{sid}','Autumn','AUT','{player(1)}');
            INSERT INTO guild_expeditions(id,guild_id,tier,total_rooms,room_definitions,launched_by)
            VALUES ('harvest','autumn',1,1,'[]','{player(1)}');
            INSERT INTO guild_expeditions(id,guild_id,tier,total_rooms,room_definitions,launched_by,status)
            VALUES ('old-harvest','autumn',1,1,'[]','{player(1)}','completed')""")
    holder = Session()
    try:
        assert holder.ask("BEGIN; SELECT id FROM guild_expeditions WHERE id='old-harvest' FOR UPDATE;") == ["old-harvest"]
        job = pool.submit(post, s, path + "merge")
        waits()
        assert holder.ask("SELECT id FROM players WHERE id='crop' FOR UPDATE NOWAIT;") == ["crop"]
    finally:
        holder.close()
    result = job.result()
    assert sql("SELECT id FROM guild_expeditions WHERE guild_id='autumn'") == []
    assert proxy.plan is None and proxy.probes > before
    assert result["merged"] == 1 and not result["errors"], result
    assert sql("""SELECT p.gold,p.character_xp,p.character_level,k.xp,a.active_player_id=p.id FROM players p
                  JOIN accounts a ON a.id=p.account_id JOIN player_skills k ON k.player_id=p.id
                  WHERE p.account_id='account-4' AND k.skill_type='mining'""") == [["500", "78400", "28", "400", "t"]]
    assert sql("""SELECT leaderboard_ranks->>'character_level',merge_log->'items'->>'transferred',
                         merge_log->'items'->>'deleted',merge_log->'gold'->>'amount' FROM season_archives""") == [["1", "1", "1", "500"]]
    assert sql("SELECT count(*) FROM items WHERE in_stash AND template_id='gift'") == [["2"]]
    assert sql("SELECT count(*) FROM activity_logs WHERE result->>'action'='merge_season'") == [["1"]]
    assert sql("SELECT status FROM seasons") == [["archived"]]
    print("bootstrap cut before COMMIT, rewards twice, merge cut after COMMIT, one transfer and archive")


def partial_merge(s, other, pool):
    sql("""
        INSERT INTO seasons (id,name,status,starts_at,ends_at) VALUES ('mixed','Mixed','ended',now()-interval '1 day',now());
        INSERT INTO players (id,account_id,season_id,username,gold) VALUES
            ('fighter','account-5','mixed','Fighter',350),
            ('defender','account-26','mixed','Defender',20),
            ('launcher','account-27','mixed','Launcher',30),
            ('bettor','account-6','mixed','Bettor',400),
            ('free','account-7','mixed','Free',500);
        INSERT INTO pvp_matches (id,attacker_id,defender_id,attacker_rating,defender_rating,attacker_rating_change,
            defender_rating_change,combat_log,attacker_style,defender_style,turns_spent)
            VALUES ('arena','fighter','defender',1000,1000,0,0,'[]','melee','melee',500);
        INSERT INTO guilds(id,season_id,name,tag,leader_id) VALUES ('guild','mixed','Mixed','MIX','launcher');
        INSERT INTO guild_expeditions(id,guild_id,tier,total_rooms,room_definitions,launched_by,status)
            VALUES ('past-run','guild',1,1,'[]','launcher','completed');
        INSERT INTO roulette_bets (id,round_id,player_id,bet_type,bet_value,amount,payout)
            SELECT 'wager',id,'bettor','red','red',50,0 FROM roulette_rounds ORDER BY spin_number LIMIT 1;
        INSERT INTO items (id,owner_id,template_id) VALUES ('held','bettor','gift'),('moved','free','gift');
    """)
    results = list(pool.map(lambda app: post(app, SEASONS + "/mixed/merge"), (s, other)))
    assert sorted(result["merged"] for result in results) == [0, 1], results
    for result in results:
        errors = result["errors"]
        expected = {"fighter": "pvp_matches_attacker_id_fkey", "defender": "pvp_matches_defender_id_fkey",
                    "launcher": "guild_expeditions_launched_by_fkey", "bettor": "roulette_bets_player_id_fkey"}
        assert len(errors) == len(expected), errors
        for who, key in expected.items():
            assert any(f"player {who}:" in e and key in e for e in errors), errors
    assert sql("SELECT status FROM seasons WHERE id='mixed'") == [["ended"]]
    assert sql("SELECT id,gold FROM players WHERE season_id='mixed' ORDER BY id") == [
        ["bettor", "400"], ["defender", "20"], ["fighter", "350"], ["launcher", "30"]]
    assert not sql("SELECT player_id FROM rattle.merge_failures WHERE season_id='mixed'")
    assert sql("SELECT account_id FROM season_archives WHERE season_id='mixed'") == [["account-7"]]
    assert sql("SELECT gold FROM players WHERE season_id IS NULL AND account_id='account-7'") == [["500"]]
    assert sql("SELECT id,owner_id FROM items WHERE id IN ('held','moved') ORDER BY id") == [["held", "bettor"], ["moved", player(7)]]
    print("two concurrent merges, all four blocked histories preserved, one character transferred once")


def frozen(s):
    sql("""
        INSERT INTO seasons (id,name,status,starts_at,ends_at) VALUES ('podium','Podium','active',now()-interval '1 day',now());
        INSERT INTO players (id,account_id,season_id,username,character_level,gold) VALUES
            ('winner','account-8','podium','Winner',12,5), ('second','account-9','podium','Runner',8,5);
        UPDATE players SET gold=2147483647 WHERE account_id='account-9' AND season_id IS NULL;
        INSERT INTO season_reward_tiers (id,season_id,category,min_rank,max_rank,rewards)
            VALUES ('podium-tier','podium','character_level',1,1,'{"achievementId":"champ","exclusiveItemTemplateId":"gift"}');
    """)
    path = SEASONS + "/podium/"
    post(s, path + "end")
    sql("UPDATE players SET username='Changed',character_level=10 WHERE id='winner'")
    assert post(s, path + "evaluate-rewards")["hallOfFameEntries"] == 1
    result = post(s, path + "merge")
    assert result["merged"] == 1 and len(result["errors"]) == 1, result
    assert post(s, path + "evaluate-rewards")["hallOfFameEntries"] == 0, "second place was promoted"
    assert sql("SELECT account_id,username,value FROM hall_of_fame_entries WHERE season_id='podium'") == [["account-8", "Winner", "12"]]
    assert sql("SELECT player_id FROM player_achievements WHERE achievement_id='champ'") == [[player(8)]]
    assert not sql(f"SELECT id FROM items WHERE owner_id='{player(9)}' AND is_soulbound")
    sql("UPDATE players SET gold=0 WHERE account_id='account-9' AND season_id IS NULL")
    assert post(s, path + "merge")["merged"] == 1
    assert sql("""SELECT leaderboard_ranks->>'character_level' FROM season_archives
                  WHERE season_id='podium' ORDER BY account_id""") == [["1"], ["2"]]
    print("end-time name, score, grants and both ranks survive partial merge and repeat evaluation")


def legacy(s):
    sql("""
        INSERT INTO seasons (id,name,status,starts_at,ends_at) VALUES ('legacy','Legacy','ended',now()-interval '1 day',now());
        INSERT INTO players (id,account_id,season_id,username,character_level) VALUES
            ('old1','account-10','legacy','Old1',8), ('old2','account-11','legacy','Old2',8);
    """)
    post(s, SEASONS + "/legacy/evaluate-rewards")
    sql("UPDATE players SET character_level=20 WHERE id='old1'")
    assert post(s, SEASONS + "/legacy/merge")["merged"] == 2
    ranks = sql("SELECT leaderboard_ranks->>'character_level' FROM season_archives WHERE season_id='legacy' ORDER BY account_id")
    assert ranks == [["2"], ["1"]], ranks
    print("legacy season without tiers freezes tied ranks on first use")


def own_season(s):
    who = player(1100)
    sql(f"""
        INSERT INTO seasons (id,name,status,starts_at,ends_at) VALUES ('own','Own','ended',now()-interval '1 day',now());
        INSERT INTO players (id,account_id,season_id,username) VALUES ('{who}','account-97','own','Owner');
        UPDATE accounts SET active_player_id='{who}' WHERE id='account-97';
        INSERT INTO players (id,account_id,season_id,username,gold) VALUES ('rest','account-17','own','Rest',10);
        UPDATE players SET gold=2147483647 WHERE account_id='account-17' AND season_id IS NULL;
    """)
    s.tokens[who] = token(who, accountId="account-97", seasonId="own")
    status, body, _ = s.ask("POST", SEASONS + "/own/merge", who)
    assert status == 200 and body["merged"] == 1, (status, body)
    assert sql("SELECT player_id FROM activity_logs WHERE result->>'seasonId'='own'") == [[ADMIN]]
    status, body, _ = s.ask("POST", SEASONS + "/own/evaluate-rewards", who)
    assert status == 200 and body["hallOfFameEntries"] == 0, (status, body)
    assert sql("SELECT player_id FROM activity_logs WHERE result->>'action'='evaluate_season_rewards' AND result->>'seasonId'='own'") == [[ADMIN]]
    status, body, _ = s.ask("POST", "/api/v1/admin/premium/grant", who, {"playerId": player(20), "days": 7})
    assert status == 200 and body["purchase"]["championDaysGranted"] == 7, (status, body)
    assert sql("SELECT player_id FROM activity_logs WHERE result->>'action'='grant_premium'") == [[ADMIN]]
    sql("UPDATE players SET gold=0 WHERE account_id='account-17' AND season_id IS NULL")
    status, body, _ = s.ask("POST", SEASONS + "/own/merge", who)
    assert status == 200 and body["merged"] == 1, (status, body)
    assert sql("SELECT player_id FROM activity_logs WHERE result->>'seasonId'='own'") == [[ADMIN], [ADMIN], [ADMIN]]
    print("seasonal administrator merged, evaluation, premium and merge audits written to permanent character")


def empty_board(s):
    sql("""
        INSERT INTO seasons (id,name,status,starts_at,ends_at) VALUES ('empty','Empty','active',now()-interval '1 day',now());
        INSERT INTO season_reward_tiers (id,season_id,category,min_rank,max_rank,rewards)
            VALUES ('empty-tier','empty','character_level',1,1,'{"achievementId":"late"}');
    """)
    post(s, SEASONS + "/empty/end")
    # A starter transaction that read active before End can finish inserting afterwards.
    sql("INSERT INTO players(id,account_id,username,season_id) VALUES ('late','account-18','Late','empty')")
    assert post(s, SEASONS + "/empty/evaluate-rewards")["hallOfFameEntries"] == 0, "empty board was rebuilt"
    assert post(s, SEASONS + "/empty/merge")["merged"] == 1
    assert sql("SELECT leaderboard_ranks FROM season_archives WHERE season_id='empty'") == [["{}"]]
    print("late starter cannot win a season that ended empty")


def busy_pair(s):
    sql("""
        INSERT INTO seasons (id,name,status,starts_at,ends_at) VALUES ('busy','Busy','ended',now()-interval '1 day',now());
        INSERT INTO players(id,account_id,username,season_id) VALUES ('busy-one','account-19','OnlyOne','busy');
    """)
    with ThreadPoolExecutor(1) as pool:
        holder = Session()
        try:
            holder.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(19)}' FOR UPDATE;")
            job = pool.submit(post, s, SEASONS + "/busy/merge")
            waits()
            assert not job.done(), "the transfer passed the busy recipient"
        finally:
            holder.close()
        answer = job.result()
        assert answer["merged"] == 1 and not answer["errors"], answer
    print("single transfer waits for a busy recipient")


def backlog(s, meter, pool):
    sql(f"""
        INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('queue','Queue','active',now()-interval '1 day',now());
        INSERT INTO accounts(id,email,password_hash)
        SELECT 'side'||i,'side'||i||'@example.invalid','disabled' FROM generate_series(1,3050) i;
        INSERT INTO players(id,account_id,username)
        SELECT 'main'||i,'side'||i,'Main'||i FROM generate_series(1,3050) i;
        INSERT INTO players(id,account_id,username,season_id,gold)
        SELECT 'side'||i,'side'||i,'Side'||lpad(i::text,4,'0'),'queue',3 FROM generate_series(1,3050) i;
        INSERT INTO roulette_rounds(id,result,resolved_at) VALUES ('old',1,now());
        INSERT INTO roulette_bets(id,round_id,player_id,bet_type,bet_value,amount,payout)
        SELECT 'bet'||i,'old','side'||i,'red','red',10,20 FROM generate_series(1,3000) i;
        INSERT INTO guilds(id,season_id,name,tag,leader_id) VALUES ('past','queue','Past','PST','{player(1)}');
        INSERT INTO guild_expeditions(id,guild_id,tier,total_rooms,room_definitions,launched_by,status)
        SELECT 'run'||i,'past',1,1,'[]','{player(1)}','completed' FROM generate_series(1,6500) i;
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
        VALUES ('mice','Mice','Den','Den','Den');
        INSERT INTO encounter_sites(id,player_id,zone_id,mob_family_id,name,size,mobs)
        SELECT 'site'||i,'{player(1)}','town','mice','Den','small','[]' FROM generate_series(1,10000) i;
        INSERT INTO activity_logs(id,player_id,activity_type,turns_spent,result)
        SELECT 'history'||i,'side3001','travel',1,'{{}}' FROM generate_series(1,5000) i;
        ANALYZE;
    """)
    post(s, SEASONS+"/queue/end")
    left = 50
    elapsed = 0
    while left:
        status, result, seconds = s.ask("POST", SEASONS+"/queue/merge", ADMIN)
        assert status == 200 and 0 < result["merged"] <= left, (status, str(result)[:200], seconds)
        elapsed += seconds
        left -= result["merged"]
        blocked = result["errors"][:3000]
        assert len(blocked) == 3000 and all("roulette_bets_player_id_fkey" in e for e in blocked)
        assert result["errors"][3000:] == ([f"{3000+left} characters remaining"] if left else [])
        print("free characters merged", result["merged"], "remaining", left, "seconds", seconds, flush=True)
    assert sql("SELECT count(*) FROM players WHERE season_id='queue'") == [["3000"]]
    assert sql("SELECT count(*),sum(gold) FROM players WHERE id LIKE 'main%' AND gold=3") == [["50","150"]]
    assert sql("SELECT count(*) FROM activity_logs WHERE player_id='side3001'") == [["0"]]
    assert sql("""SELECT count(*) FROM pg_indexes WHERE schemaname='public' AND
            ((indexname='rattle_encounter_sites_source_log_id' AND indexdef LIKE '%(source_log_id)') OR
             (indexname='rattle_player_equipment_item_id' AND indexdef LIKE '%(item_id)'))""") == [["2"]]
    print("3000 blocked before 50 free, 6500 expeditions, 5000 logs beside 10000 sites, seconds", elapsed)

    # With only blocked characters left, the number of statements is independent of both populations.
    # Hold the last expedition in byte order to distinguish set locking from skipping the locks.
    holder = Session()
    try:
        holder.ask("BEGIN; SELECT id FROM guild_expeditions WHERE id='run999' FOR UPDATE;")
        meter.reset()
        job = pool.submit(post, s, SEASONS+"/queue/merge")
        until = time.monotonic() + 4
        while not sql("""SELECT 1 FROM pg_stat_activity WHERE wait_event_type='Lock'
                         AND query ILIKE '%guild_expeditions%' AND query ILIKE '%FOR NO KEY UPDATE%'"""):
            assert not job.done() and time.monotonic() < until, "no wait for the expedition lock"
            time.sleep(0.01)
    finally:
        holder.close()
    result = job.result()
    assert result["merged"] == 0 and len(result["errors"]) == 3000
    assert 0 < meter.total == meter.completed < 30, (meter.total, meter.completed)
    print("all blocked, expedition lock observed, statements", meter.total)


class CutReply(Proxy):
    skip = None
    outage = False
    acknowledge = False

    def down(self, far, near):
        while data := self.read(far):
            if self.plan == "closed":
                break
            if self.skip is not None and b"COMMIT\0" in data:
                if not self.skip:
                    self.skip = None
                    if self.outage:
                        self.plan = "closed"
                    if self.acknowledge:
                        # Deliver COMMIT, then lose the next statement's reply.
                        self.write(near, data)
                        continue
                    break
                self.skip -= 1
            self.write(near, data)
        self.cut(near, far)


def lost_transfer(program):
    cut = CutReply()
    with server(program, cut.url, WORKERS=1) as app:
        client(app)
        for index, skip in enumerate((1, 2), 40):
            key = "lost"+str(index)
            sql(f"""INSERT INTO seasons(id,name,status,starts_at,ends_at)
                    VALUES ('{key}','{key}','active',now()-interval '1 day',now());
                    INSERT INTO players(id,account_id,username,season_id,gold)
                    VALUES ('{key}','account-{index}','Solo','{key}',35)""")
            post(app, SEASONS+"/"+key+"/end")
            # Planning, character transfer, final audit. Lose one of the latter two replies.
            cut.skip = skip
            probes = cut.probes
            result = post(app, SEASONS+"/"+key+"/merge")
            assert cut.skip is None and cut.probes > probes
            assert result["merged"] == 1 and not result["errors"], result
            assert sql(f"SELECT gold FROM players WHERE id='{player(index)}'") == [["35"]]
            assert sql(f"SELECT count(*) FROM season_archives WHERE season_id='{key}'") == [["1"]]
            assert sql(f"""SELECT count(*) FROM activity_logs
                           WHERE result->>'seasonId'='{key}' AND result->>'action'='merge_season'""") == [["1"]]
    print("lost character and final audit COMMIT replies, no double credit or audit")


def merge_outage(program):
    cut = CutReply()
    cut.outage = True
    answers = []
    with server(program, cut.url, WORKERS=1) as app:
        client(app)
        # A definite refusal of the first COMMIT leaves no pending receipt and no earlier work.
        sql("""INSERT INTO seasons(id,name,status,starts_at,ends_at)
                   VALUES ('refused','Refused','ended',now()-interval '1 day',now());
               CREATE FUNCTION rattle.refuse_board() RETURNS trigger LANGUAGE plpgsql AS $$
                   BEGIN RAISE EXCEPTION 'cancel' USING ERRCODE='57014'; END $$;
               CREATE CONSTRAINT TRIGGER refuse_board AFTER INSERT ON rattle.season_board
                   DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.season_id='refused')
                   EXECUTE FUNCTION rattle.refuse_board()""")
        try:
            status, body, _ = app.ask("POST", SEASONS + "/refused/merge", ADMIN)
            assert (status, body["error"]["code"]) == (503, "BUSY"), body
            assert not sql("SELECT 1 FROM rattle.season_board WHERE season_id='refused'")
        finally:
            sql("DROP TRIGGER refuse_board ON rattle.season_board; DROP FUNCTION rattle.refuse_board()")

        # An ended legacy season needs a board. Then come two transfers and the final report.
        for i, (skip, acknowledge) in enumerate(((0, False), (1, False), (1, True), (3, False))):
            key = f"offline{i}"
            path = SEASONS + "/" + key + "/merge"
            first = 60 + 2*i
            sql(f"""INSERT INTO seasons(id,name,status,starts_at,ends_at)
                    VALUES ('{key}','{key}','ended',now()-interval '1 day',now());
                    INSERT INTO players(id,account_id,username,season_id,gold) VALUES
                    ('{key}a','account-{first}','Alpha{i}','{key}',35),
                    ('{key}b','account-{first+1}','Beta{i}','{key}',42)""")
            cut.skip, cut.acknowledge = skip, acknowledge
            status, body, _ = app.ask("POST", path, ADMIN)
            assert cut.skip is None and cut.plan == "closed"
            cut.plan = None
            answers.append((status, body["error"]["code"]))
            print(key, "commit", skip+1, "acknowledged", acknowledge, answers[-1], flush=True)

            def saved(count, closed):
                assert sql(f"SELECT score FROM rattle.season_board WHERE season_id='{key}' AND category=''") == [["0"]]
                assert sql(f"SELECT count(*) FROM season_archives WHERE season_id='{key}'") == [[str(count)]]
                assert sql(f"SELECT count(*) FROM players WHERE season_id='{key}'") == [[str(2-count)]]
                assert sql(f"SELECT gold FROM players WHERE id IN ('{player(first)}','{player(first+1)}') ORDER BY id") == [
                    ["35" if count else "0"], ["42" if count == 2 else "0"]]
                assert sql(f"SELECT status FROM seasons WHERE id='{key}'") == [["archived" if closed else "ended"]]
                assert sql(f"""SELECT count(*) FROM activity_logs
                               WHERE result->>'seasonId'='{key}' AND result->>'action'='merge_season'""") == [[str(int(closed))]]

            saved(min(skip, 2), skip == 3)
            if skip == 3:
                status, body, _ = app.ask("POST", path, ADMIN)
                assert (status, body["error"]["code"]) == (500, "INTERNAL_ERROR"), body
            else:
                result = post(app, path)
                assert result["merged"] == 2-skip and not result["errors"], result
            saved(2, True)
    assert answers == [(500, "RESULT_UNKNOWN")] * 4, answers


def other_histories(program):
    """The search for characters that cannot move leaves the histories of other players alone, also when two players own
    them all. PostgreSQL then expects to find everybody in the first rows and prefers to scan."""
    sql(f"""
        INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('small','Small','ended',now()-interval '1 day',now());
        INSERT INTO players(id,account_id,username,season_id,gold) VALUES
            ('small-free','account-34','SmallFree','small',5), ('small-bettor','account-35','SmallBettor','small',6);
        INSERT INTO roulette_rounds(id,result,resolved_at) VALUES ('long-ago',1,now());
        INSERT INTO roulette_bets(id,round_id,player_id,bet_type,bet_value,amount,payout)
            SELECT 'other'||i,'long-ago',CASE WHEN i=0 THEN 'small-bettor' ELSE '{player(1)}' END,'red','red',10,20
            FROM generate_series(0,20000) i;
        INSERT INTO pvp_matches(id,attacker_id,defender_id,attacker_rating,defender_rating,attacker_rating_change,
            defender_rating_change,combat_log,attacker_style,defender_style,turns_spent)
            SELECT 'other'||i,'{player(1)}','{player(2)}',1000,1000,0,0,'[]','melee','melee',500 FROM generate_series(1,20000) i;
        ANALYZE;
    """)

    def reads():
        # A connection hands in its counts at the latest when it ends.
        soon("SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend' AND pid<>pg_backend_pid()", [["0"]])
        histories = "WHERE relname IN ('roulette_bets','pvp_matches')"
        return int(sql(f"""SELECT (SELECT sum(seq_tup_read) FROM pg_stat_user_tables {histories})
                                + (SELECT sum(idx_tup_read) FROM pg_stat_user_indexes {histories})""")[0][0])

    def merge():
        with server(program, WORKERS=1) as app:
            client(app)
            return post(app, SEASONS + "/small/merge")

    # The first request also writes the final standings, and they count the bets of everybody.
    first = merge()
    before = reads()
    second = merge()
    count = reads() - before
    assert (first["merged"], second["merged"]) == (1, 0) and first["errors"] == second["errors"], (first, second)
    error, = second["errors"]
    assert "player small-bettor:" in error and "roulette_bets_player_id_fkey" in error, error
    assert 0 < count < 100, count
    print("a season with one bet beside 40000 history rows of other players, rows read", count)


def isolated(s, pool):
    sql("""
        INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('solo','Solo','active',now()-interval '1 day',now());
        INSERT INTO players(id,account_id,username,season_id,gold) VALUES
            ('first','account-21','A','solo',7),('fail','account-22','B','solo',8),('last','account-23','C','solo',9);
        CREATE FUNCTION refuse_delete() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'rollback this character'; END $$;
        CREATE TRIGGER stop_one BEFORE DELETE ON players FOR EACH ROW WHEN (OLD.id='fail') EXECUTE FUNCTION refuse_delete();
    """)
    post(s, SEASONS+"/solo/end")
    lock = Session()
    try:
        lock.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(23)}' FOR UPDATE;")
        job = pool.submit(post, s, SEASONS+"/solo/merge")
        waits()
        assert lock.ask(f"SELECT gold FROM players WHERE id='{player(21)}' FOR UPDATE NOWAIT;") == ["7"]
        assert sql("SELECT player_id FROM rattle.merge_failures WHERE season_id='solo'") == [["fail"]]
        assert sql(f"SELECT gold FROM players WHERE id='{player(22)}'") == [["0"]]
    finally:
        lock.close()
    answer = job.result()
    assert answer["merged"] == 2 and len(answer["errors"]) == 1 and "fail:" in answer["errors"][0], answer
    sql("""
        DROP TRIGGER stop_one ON players;
        INSERT INTO players(id,account_id,username,season_id,gold) VALUES ('new','account-24','Z','solo',10);
        CREATE TABLE deletion_order(n bigserial,who text);
        CREATE FUNCTION note_order() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN INSERT INTO deletion_order(who) VALUES (OLD.id); RETURN OLD; END $$;
        CREATE TRIGGER ordered BEFORE DELETE ON players FOR EACH ROW WHEN (OLD.season_id='solo') EXECUTE FUNCTION note_order();
    """)
    assert post(s, SEASONS+"/solo/merge")["merged"] == 2
    assert sql("SELECT who FROM deletion_order ORDER BY n") == [["new"],["fail"]]
    assert sql(f"SELECT gold FROM players WHERE id='{player(22)}'") == [["8"]]
    assert not sql("SELECT 1 FROM rattle.merge_failures WHERE season_id='solo'")
    print("first pair released while last waits, failed pair rolled back, one error, retry behind new character")


def late_portion(s):
    sql("""INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('late','Late','active',now()-interval '1 day',now());
           INSERT INTO players(id,account_id,username,season_id) VALUES ('late-one','account-33','LateOne','late')""")
    post(s, SEASONS+"/late/end")
    subprocess.run(["./bin/office_clock", str(time.time_ns() // 1_000_000), "late"], check=True, timeout=15)
    assert sql("SELECT id FROM players WHERE season_id='late'") == [["late-one"]]
    print("arrival 6100 ms before routing, no character started")


def integration(program):
    # Only the app can install these before a request and retain arrival through role lookup.
    # The disposable lab may already have applied the trial schema.
    sql("""DROP INDEX IF EXISTS public.rattle_encounter_sites_source_log_id;
           DROP INDEX IF EXISTS public.rattle_player_equipment_item_id;
           DROP TABLE IF EXISTS rattle.merge_failures;""")
    with server(program, WORKERS=1) as app, ThreadPoolExecutor(1) as pool:
        client(app)
        installed = sql("""SELECT to_regclass('rattle.merge_failures') IS NOT NULL,
                            to_regclass('public.rattle_encounter_sites_source_log_id') IS NOT NULL,
                            to_regclass('public.rattle_player_equipment_item_id') IS NOT NULL""")
        sql("""
            INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('delay','Delay','active',now()-interval '1 day',now());
            INSERT INTO players(id,account_id,username,season_id) VALUES ('delay-one','account-33','DelayOne','delay');
            CREATE FUNCTION slow_exchange() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN PERFORM pg_sleep(3.5); RETURN NEW; END $$;
            CREATE TRIGGER slow_bank BEFORE UPDATE ON turn_banks FOR EACH ROW EXECUTE FUNCTION slow_exchange();
            CREATE CONSTRAINT TRIGGER slow_player AFTER UPDATE OF gold ON players DEFERRABLE INITIALLY DEFERRED
                FOR EACH ROW EXECUTE FUNCTION slow_exchange();
        """)
        post(app, SEASONS+"/delay/end")
        # The changes wait and so does COMMIT, each below the five-second timeout. The role lookup queues behind both.
        busy = pool.submit(app.ask, "POST", "/api/v1/casino/exchange", player(1), {"turns": 10})
        with_sleep = "SELECT 1 FROM pg_stat_activity WHERE datname=current_database() AND wait_event='PgSleep' LIMIT 1"
        until = time.monotonic()+4
        while not sql(with_sleep):
            assert time.monotonic() < until and not busy.done(), "exchange never occupied worker"
            time.sleep(0.02)
        status, body, elapsed = app.ask("POST", SEASONS+"/delay/merge", ADMIN)
        assert busy.result()[0] == 200
        print("startup objects", installed, "delayed merge", status, body, "seconds", elapsed, flush=True)
        assert installed == [["t","t","t"]], installed
        assert elapsed >= 6 and status == 200 and body["merged"] == 0 and body["errors"] == ["1 characters remaining"], body
        assert sql("SELECT id FROM players WHERE season_id='delay'") == [["delay-one"]]


def large(s):
    sql("""
        INSERT INTO seasons (id,name,status,starts_at,ends_at) VALUES ('large','Large','active',now()-interval '1 day',now());
        INSERT INTO players (id,account_id,season_id,username,gold)
            SELECT 'big'||i,'account-'||i,'large','Large'||lpad(i::text,4,'0'),3 FROM generate_series(1,1000) i;
    """)
    for start in range(1, 1001, 100):
        sql(f"""INSERT INTO activity_logs (id,player_id,activity_type,turns_spent,result)
                SELECT 'log'||i||'-'||j,'big'||i,'travel',1,'{{}}'
                FROM generate_series({start},{start + 99}) i, generate_series(1,500) j""")
    path = SEASONS + "/large/"
    post(s, path + "end")
    before = int(sql("SELECT sum(gold) FROM players WHERE season_id IS NULL")[0][0])
    left = 1000
    portions = []
    tail = Session()
    try:
        assert tail.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(1000)}' FOR UPDATE;") == [player(1000)]
        first = s.ask("POST", path + "merge", ADMIN)
    finally:
        tail.close()
    while left:
        status, body, elapsed = first if not portions else s.ask("POST", path + "merge", ADMIN)
        assert status == 200 and 0 < body["merged"] <= left, (status, body)
        left -= body["merged"]
        portions.append(body["merged"])
        print("large portion", body["merged"], "remaining", left, "seconds", round(elapsed, 2), flush=True)
        assert body["errors"] == ([f"{left} characters remaining"] if left else []), body
        assert sql("SELECT status FROM seasons WHERE id='large'") == [["ended" if left else "archived"]]
        assert sql("SELECT count(*) FROM players WHERE season_id='large'") == [[str(left)]]
    assert len(portions) > 1, portions
    assert sql("SELECT count(*) FROM activity_logs WHERE result->>'seasonId'='large' AND result->>'action'='merge_season'") == [
        [str(len(portions))]]
    assert sql("""SELECT count(*),count(DISTINCT leaderboard_ranks->>'character_level') FROM season_archives
                  WHERE season_id='large'""") == [["1000", "1000"]]
    assert sql("SELECT sum(gold) FROM players WHERE season_id IS NULL") == [[str(before + 3000)]]
    assert not sql("SELECT 1 FROM activity_logs WHERE player_id LIKE 'big%' LIMIT 1")


def balance_cache(s):
    path = "/api/v1/admin/analytics/balance?period="
    status, first, _ = s.ask("GET", path + "7d", ADMIN)
    assert status == 200, first
    sql(f"INSERT INTO activity_logs (id,player_id,activity_type,turns_spent,result) VALUES ('cache','{player(51)}','travel',1,'{{}}')")
    again = s.ask("GET", path + "7d", ADMIN)[1]
    assert again == first, "balance recomputed"
    assert s.ask("GET", path + "30d", ADMIN)[1]["activePlayers"] == first["activePlayers"] + 1
    print("balance snapshot reused within period, fresh in another")


def many_samples(s):
    sql("""
        INSERT INTO api_latency_snapshots (id,bucket_start,bucket_size_seconds,action,method,route,request_count,success_count,
            client_error_count,server_error_count,avg_ms,min_ms,max_ms,p50_ms,p75_ms,p90_ms,p95_ms,p99_ms,duration_histogram,
            active_connections,connected_players,event_loop_lag_ms,memory_usage_mb)
        SELECT 'sample'||i, date_trunc('minute',now())-(i/10)*interval '1 minute',60,'combat.start','GET','route'||(i%10),
            4,2,1,1,40,10,100,20,30,100,100,100,
            '{"upperBoundsMs":[25,50,100,200,400,800,1600,3200,6400,12800,null],"counts":[2,1,1,0,0,0,0,0,0,0,0]}',
            2,3,1.25,8 FROM generate_series(1,100010) i
    """)
    status, data, _ = s.ask("GET", "/api/v1/admin/analytics/latency?period=7d&action=combat.start", ADMIN)
    assert status == 200, (status, data)
    summary, = data["actions"]
    assert summary["requestCount"] == 400044 and summary["avgMs"] == 40 and summary["errorRate"] == 0.5, summary
    assert summary["p50Ms"] == 25 and summary["p95Ms"] == 100, summary
    assert sum(x["requestCount"] for x in data["series"]) == 400044
    assert data["series"][0]["connectedPlayers"] == 3
    print("100011 latency rows grouped into", len(data["series"]), "hourly buckets")


def stored_bets(s):
    # Seed one draws 8. Corrupt both a winning and a losing straight bet for each spelling.
    sql(f"""INSERT INTO roulette_rounds(id,started_at) VALUES ('edited',now()-interval '61 seconds');
            UPDATE players SET gold=100 WHERE id='{player(81)}';
            INSERT INTO roulette_bets(id,round_id,player_id,bet_type,bet_value,amount)
            SELECT 'edited'||kind||n,'edited','{player(81)}',kind,n,10
            FROM (VALUES (''),('other')) t(kind) CROSS JOIN (VALUES ('7'),('8')) v(n)""")
    tick = subprocess.run(["./bin/office_clock", str(time.time_ns() // 1_000_000), "edited"], timeout=30)
    rows = sql("""SELECT bet_type,bet_value,payout FROM roulette_bets WHERE round_id='edited' ORDER BY bet_type,bet_value""")
    assert rows == [[kind, n, paid] for kind in ("", "other") for n, paid in (("7", "0"), ("8", "360"))], rows
    assert tick.returncode == 0 and sql(f"SELECT gold FROM players WHERE id='{player(81)}'") == [["820"]]
    sql("UPDATE roulette_rounds SET resolved_at=now() WHERE id='edited'")
    status, page, _ = s.ask("GET", WHEEL + "round", player(1))
    assert status == 200 and [b["betType"] for b in page["bets"]] == ["straight"] * 4, page
    for kind in ("", "other"):
        assert s.ask("POST", WHEEL + "bet", player(1), {"betType": kind, "betValue": "8", "amount": 10})[0] == 400


def wheel_retry(s):
    sql("""UPDATE roulette_rounds SET resolved_at=resolved_at-interval '10 seconds',started_at=started_at-interval '10 seconds'""")
    assert s.ask("GET", WHEEL + "round", player(2))[0] == 200
    assert s.ask("POST", WHEEL + "bet", player(2), {"betType": "black", "betValue": "black", "amount": 10})[0] == 200
    sql("UPDATE roulette_rounds SET started_at=now()-interval '61 seconds' WHERE result IS NULL")
    proxy = Proxy()
    proxy.plan = "before"
    run = subprocess.run(["./bin/office_clock", str(time.time_ns() // 1_000_000), "retry"],
                         env=dict(os.environ, DATABASE_URL=proxy.url), timeout=30)
    assert proxy.plan is None and proxy.probes > 0 and run.returncode == 0, "phase lost across rollback"
    print("result and phase both delivered after pre-COMMIT cut")


def forgotten_round(s, pool):
    """The original forgets a round that nobody visits for 70 seconds. Its row stays below the newer rounds."""
    sql(f"""
        INSERT INTO roulette_rounds(id,started_at) VALUES ('forgotten',now()-interval '1 hour');
        INSERT INTO roulette_bets(id,round_id,player_id,bet_type,bet_value,amount) VALUES
            ('stake-1','forgotten','{player(1)}','red','red',10), ('stake-2','forgotten','{player(2)}','black','black',10);
        INSERT INTO roulette_rounds(id,started_at,resolved_at,result)
            VALUES ('finished',now()-interval '10 minutes',now()-interval '9 minutes',7);
    """)
    holder = Session()

    def idle_tick():
        holder.ask(f"BEGIN; SELECT id FROM players WHERE id IN ({ids((player(1), player(2)))}) FOR UPDATE;")
        subprocess.run(["./bin/office_clock", str(time.time_ns() // 1_000_000), "idle"], check=True, timeout=30)
        holder.ask("COMMIT;")

    try:
        idle_tick()
        independent_bet(s, pool)
        idle_tick()
    finally:
        holder.close()
    still_forgotten()
    print("the clock never waits for the bettors of a forgotten round, below a finished round and below a running one")


def still_forgotten():
    assert sql("""SELECT r.result,r.resolved_at,count(*),count(b.payout) FROM roulette_rounds r
                  JOIN roulette_bets b ON b.round_id=r.id WHERE r.id='forgotten' GROUP BY r.id""") == [["", "", "2", "0"]]


def independent_bet(s, pool):
    sql("UPDATE roulette_rounds SET started_at=started_at-interval '10 seconds', resolved_at=resolved_at-interval '10 seconds'")
    bet = {"betType": "red", "betValue": "red", "amount": 10}
    # Both wagers initially see no round. The second must join the round opened by the first.
    first_gate, second_gate = Session(), Session()
    try:
        first_gate.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(1)}' FOR UPDATE;")
        second_gate.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(2)}' FOR UPDATE;")
        first = pool.submit(s.ask, "POST", WHEEL + "bet", player(1), bet)
        waits()
        follower = pool.submit(s.ask, "POST", WHEEL + "bet", player(2), bet)
        waits(2)
        first_gate.ask("COMMIT;")
        status, opened, _ = first.result()
        assert status == 200, opened
        waits()
        assert not second_gate.ask(NEWEST + " FOR NO KEY UPDATE SKIP LOCKED;"), \
            "second opener did not share the newly created round"
    finally:
        first_gate.close()
        second_gate.close()
    assert follower.result()[1]["roundId"] == opened["roundId"]
    holder = Session()
    try:
        holder.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(1)}' FOR UPDATE;")
        status, body, _ = s.ask("POST", WHEEL + "bet", player(2), bet)
        assert status == 200, (status, body)
        pending = pool.submit(s.ask, "POST", WHEEL + "bet", player(1), bet)
        waits()
        # The waiting wager already excludes a draw, but another wager can finish on this same server.
        assert not holder.ask(NEWEST + " FOR NO KEY UPDATE SKIP LOCKED;"), \
            "wager did not take the round before the player"
        second = pool.submit(s.ask, "POST", WHEEL + "bet", player(2), bet)
        status, again, _ = second.result(timeout=2)
        assert status == 200 and again["roundId"] == body["roundId"] and not pending.done(), again
    finally:
        holder.close()
    assert pending.result()[0] == 200
    print("a wager blocked on its player excludes a draw but leaves other players free")


def racing_draw(s, pool):
    # This time both the clock and a late wager see a payment due. Queue an unrelated action
    # immediately behind the clock on the first bettor. Only the draw needs that player.
    sql("UPDATE roulette_rounds SET started_at=now()-interval '61 seconds' WHERE result IS NULL")
    gate, next_action = Session(), Session()
    try:
        lock = f"BEGIN; SELECT id FROM players WHERE id='{player(1)}' FOR UPDATE;"
        gate.ask(lock)
        draw = pool.submit(subprocess.run, ["./bin/office_clock", str(time.time_ns() // 1_000_000), "retry"], check=True, timeout=30)
        waits()
        next_action.send(lock)
        waits(2)
        bet = {"betType": "red", "betValue": "red", "amount": 10}
        late = pool.submit(s.ask, "POST", WHEEL + "bet", player(3), bet)
        waits(3)
        gate.ask("COMMIT;")
        draw.result()
        status, body, _ = late.result(timeout=2)
        assert status == 400 and body["error"]["code"] == "BETTING_CLOSED", (status, body)
    finally:
        gate.close()
        next_action.close()
    print("late wager drops the paid roster after waiting for the clock")


def crowded_wheel(program):
    # Keep the HTTP clock in the betting window. Only the periodic worker sees the deadline.
    sql("""UPDATE roulette_rounds SET started_at=started_at-interval '10 seconds', resolved_at=resolved_at-interval '10 seconds';
           UPDATE players SET current_zone_id='town',gold=10000 WHERE username IN
               (SELECT 'Trial'||i FROM generate_series(101,300) i)""")
    people = range(101, 301)
    spots = (("red", "red"), ("black", "black"), ("straight", "0"))
    with server(program, WORKERS=12, PER_ADDRESS=2048) as app, ThreadPoolExecutor(96) as pool:
        for i in people:
            app.tokens[player(i)] = token(player(i), accountId=f"account-{i}", username=f"Trial{i}")
        status, page, _ = app.ask("GET", WHEEL + "round", player(101))
        assert status == 200 and page["phase"] == "betting", page

        def place(i):
            kind, value = spots[i % 3]
            return app.ask("POST", WHEEL + "bet", player(i), {"betType": kind, "betValue": value, "amount": 100},
                           headers={"x-forwarded-for": f"192.0.2.{i - 100}"})

        for i, (status, body, _) in zip(people, pool.map(place, people)):
            assert status == 200 and body["roundId"] == page["roundId"] and body["goldRemaining"] == 9900, (i, status, body)

        # Pause the draw after it locks the round, before it can pay. Race a second wave against it.
        holder = Session()
        try:
            holder.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(101)}' FOR UPDATE;")
            tick = str(time.time_ns() // 1_000_000 + 61000)
            draw = pool.submit(subprocess.run, ["./bin/office_clock", tick, "retry"], check=True, timeout=30)
            waits()
            assert not holder.ask(NEWEST + " FOR SHARE SKIP LOCKED;")
            late = [pool.submit(place, i) for i in people]
            waits(2)
        finally:
            holder.close()
        draw.result()
        for i, job in zip(people, late):
            status, body, _ = job.result()
            assert status == 400 and body["error"]["code"] == "BETTING_CLOSED", (i, status, body)
            assert body["error"]["message"] == "Betting window closed", body

    rows = sql("""SELECT p.id,b.round_id,b.bet_type,b.bet_value,b.amount,b.payout,p.gold,s.total_bets_placed,s.total_gold_wagered
                  FROM players p JOIN roulette_bets b ON b.player_id=p.id JOIN player_stats s ON s.player_id=p.id
                  WHERE p.username IN (SELECT 'Trial'||i FROM generate_series(101,300) i) ORDER BY p.id""")
    assert len(rows) == 200, len(rows)
    latest, result = sql("SELECT id,result FROM roulette_rounds ORDER BY spin_number DESC LIMIT 1")[0]
    assert latest == page["roundId"]
    number = int(result)
    red = number in RED
    paid = (200 if red else 0, 200 if number and not red else 0, 3600 if not number else 0)
    for i, row in zip(people, rows):
        payout = paid[i % 3]
        assert row == [player(i), page["roundId"], *spots[i % 3], "100", str(payout), str(9900 + payout), "1", "100"], row
    print("200 bets settled once, 200 closed refusals, wagered 20000, paid", sum(int(row[5]) for row in rows))


def winners(s, meter):
    sql("""
        INSERT INTO accounts(id,email,password_hash)
        SELECT 'win'||i,'win'||i||'@example.invalid','disabled' FROM generate_series(1,3000) i;
        INSERT INTO players(id,account_id,username,gold,current_zone_id)
        SELECT 'win'||i,'win'||i,'Winner'||i,CASE WHEN i IN (1,2) THEN 99999 ELSE 10 END,'town'
        FROM generate_series(1,3000) i;
        INSERT INTO player_stats(player_id,peak_gold_held,updated_at) VALUES ('win2',200000,now());
        INSERT INTO roulette_rounds(id,started_at) VALUES ('many',now()-interval '61 seconds');
        INSERT INTO roulette_bets(id,player_id,round_id,bet_type,bet_value,amount)
        SELECT 'bet'||i||kind,'win'||i,'many',kind,value,10 FROM generate_series(1,3000) i
        CROSS JOIN (VALUES ('red','red'),('black','black'),('straight','0')) b(kind,value);
    """)
    meter.reset()
    status, body, elapsed = s.ask("GET", WHEEL+"round", player(1))
    assert status == 200 and body["phase"] == "result", (status, body)
    assert 0 < meter.total == meter.completed < 40, (meter.total, meter.completed)
    payout = 360 if body["result"] == 0 else 20
    assert sql(f"""SELECT count(*) FROM players p JOIN player_stats s ON s.player_id=p.id WHERE p.id LIKE 'win%'
                   AND p.gold=(CASE WHEN p.id IN ('win1','win2') THEN 99999 ELSE 10 END)+{payout}
                   AND s.peak_gold_held=CASE WHEN p.id='win2' THEN 200000 ELSE p.gold END""") == [["3000"]]
    assert sql("SELECT player_id,achievement_id FROM player_achievements WHERE player_id LIKE 'win%'") == [["win1","casino_gold_100k"]]
    assert sql("SELECT count(payout),sum(payout) FROM roulette_bets WHERE round_id='many'") == [["9000",str(3000*payout)]]
    print("3000 winners, only new peaks unlock, statements", meter.total, "seconds", elapsed)


def capped(s):
    sql("""UPDATE roulette_rounds SET resolved_at=resolved_at-interval '10 seconds',started_at=started_at-interval '10 seconds';
        UPDATE players SET gold=2147483647 WHERE account_id='account-3'""")
    for kind, value in (("red", "red"), ("black", "black"), ("straight", "0")):
        bet = {"betType": kind, "betValue": value, "amount": 10}
        assert s.ask("POST", WHEEL + "bet", player(3), bet)[0] == 200
    sql("""UPDATE players SET gold=2147483646 WHERE account_id='account-3';
        UPDATE roulette_rounds SET started_at=now()-interval '61 seconds' WHERE result IS NULL""")
    status, body, _ = s.ask("GET", WHEEL + "round", player(3))
    assert status == 200 and body["phase"] == "result", (status, body)
    assert sql("""SELECT count(b.payout),sum(b.payout)>0,max(p.gold) FROM roulette_bets b JOIN players p ON p.id=b.player_id
                  WHERE round_id=(SELECT id FROM roulette_rounds ORDER BY spin_number DESC LIMIT 1)""") == [["3", "t", "2147483647"]]
    sql("UPDATE players SET gold=10000 WHERE account_id='account-3'")
    print("capped winner, every bet settled")


def main(program):
    # The replay resets all public tables with TRUNCATE after clearing the private rows.
    assert not sql("""SELECT conname FROM pg_constraint c JOIN pg_class target ON target.oid=c.confrelid
                      WHERE c.connamespace='rattle'::regnamespace AND target.relnamespace='public'::regnamespace"""), \
        "private foreign key prevents the public table reset"
    seed()
    if "outage" in sys.argv[2:]:
        merge_outage(program)
        return
    if "integration" in sys.argv[2:]:
        integration(program)
        return
    if "repairs" in sys.argv[2:] or "winners" in sys.argv[2:]:
        from statements import Meter
        meter = Meter()
        meter.reset()
        with server(program, meter.url, WORKERS=1) as app, ThreadPoolExecutor(1) as pool:
            client(app)
            if "winners" in sys.argv[2:]:
                winners(app, meter)
                return
            backlog(app, meter, pool)
            isolated(app, pool)
            late_portion(app)
        lost_transfer(program)
        merge_outage(program)
        other_histories(program)
        return
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s, server(program, WORKERS=4) as other, ThreadPoolExecutor(20) as pool:
        client(s)
        client(other)
        if "archive" in sys.argv[2:]:
            season(s, proxy, pool)
            return
        if "stored" in sys.argv[2:]:
            stored_bets(s)
            return
        if "wheel" in sys.argv[2:]:
            forgotten_round(s, pool)
            racing_draw(s, pool)
            wheel_retry(s)
            crowded_wheel(program)
            still_forgotten()
            return
        absent = player(7400)
        s.tokens[absent] = token(absent, accountId="account-1")
        for path, payload in [("/api/v1/casino/exchange", {"turns": 10}),
                              (WHEEL + "bet", {"betType": "red", "betValue": "red", "amount": 10})]:
            status, body, _ = s.ask("POST", path, absent, payload)
            assert status == 400 and body["error"]["code"] == "NO_ZONE", (status, body)
        if "boundaries" in sys.argv[2:]:
            wagers(s, other, pool)
            partial_merge(s, other, pool)
            for check in (busy_pair, empty_board, own_season, capped):
                check(s)
            return
        wagers(s, other, pool)
        late_bet(s, other, proxy)
        season(s, proxy, pool)
        partial_merge(s, other, pool)
        balance_cache(s)
        many_samples(s)
        frozen(s)
        legacy(s)
        busy_pair(s)
        empty_board(s)
        own_season(s)
        forgotten_round(s, pool)
        racing_draw(s, pool)
        wheel_retry(s)
        large(s)
        capped(s)
        stored_bets(s)
    crowded_wheel(program)
    still_forgotten()


if __name__ == "__main__":
    main(sys.argv[1])
