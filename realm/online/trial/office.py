"""Exercise the real office routes and receipts against the disposable trial database."""

from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import sys
import time

from check import Proxy, Session, player, server, sql, token, waits

ADMIN = player(97)
WHEEL = "/api/v1/casino/roulette/"
RED = (1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36)
SEASONS = "/api/v1/admin/seasons"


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
    assert sql("""SELECT action,request_count,success_count,client_error_count,server_error_count,avg_ms,min_ms,max_ms,p95_ms
                  FROM api_latency_snapshots ORDER BY action""") == [
        ["combat.site", "1", "1", "0", "0", "44", "44", "44", "44"],
        ["combat.start", "4", "2", "1", "1", "40", "10", "100", "100"]]
    status, report, _ = s.ask("GET", "/api/v1/admin/analytics/latency?period=24h&action=combat.start", ADMIN)
    assert status == 200 and len(report["actions"]) == len(report["series"]) == 1, report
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
          "two clock submissions, one result event, five samples in two competing flushes")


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
    for _ in range(2):
        assert post(s, path + "evaluate-rewards")["hallOfFameEntries"] == 1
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
            ('bettor','account-6','mixed','Bettor',400),
            ('free','account-7','mixed','Free',500);
        INSERT INTO pvp_matches (id,attacker_id,defender_id,attacker_rating,defender_rating,attacker_rating_change,
            defender_rating_change,combat_log,attacker_style,defender_style,turns_spent)
            SELECT 'arena','fighter',id,1000,1000,0,0,'[]','melee','melee',500 FROM players WHERE account_id='account-97';
        INSERT INTO roulette_bets (id,round_id,player_id,bet_type,bet_value,amount,payout)
            SELECT 'wager',id,'bettor','red','red',50,0 FROM roulette_rounds ORDER BY spin_number LIMIT 1;
        INSERT INTO items (id,owner_id,template_id) VALUES ('held','bettor','gift'),('moved','free','gift');
    """)
    results = list(pool.map(lambda app: post(app, SEASONS + "/mixed/merge"), (s, other)))
    assert sorted(result["merged"] for result in results) == [0, 1], results
    for result in results:
        errors = result["errors"]
        assert len(errors) == 2 and any("pvp_matches_attacker_id_fkey" in e for e in errors), errors
        assert any("roulette_bets_player_id_fkey" in e for e in errors), errors
    assert sql("SELECT status FROM seasons WHERE id='mixed'") == [["ended"]]
    assert sql("SELECT id,gold FROM players WHERE season_id='mixed' ORDER BY id") == [["bettor", "400"], ["fighter", "350"]]
    assert sql("SELECT account_id FROM season_archives WHERE season_id='mixed'") == [["account-7"]]
    assert sql("SELECT gold FROM players WHERE season_id IS NULL AND account_id='account-7'") == [["500"]]
    assert sql("SELECT id,owner_id FROM items WHERE id IN ('held','moved') ORDER BY id") == [["held", "bettor"], ["moved", player(7)]]
    print("two concurrent merges, two blocked histories preserved, one character transferred once")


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
    sql("UPDATE players SET gold=0 WHERE account_id='account-17' AND season_id IS NULL")
    status, body, _ = s.ask("POST", SEASONS + "/own/merge", who)
    assert status == 200 and body["merged"] == 1, (status, body)
    assert sql("SELECT player_id FROM activity_logs WHERE result->>'seasonId'='own'") == [[ADMIN], [ADMIN]]
    print("seasonal administrator merged, both audits written to permanent character")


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
            for _ in range(12):
                if job.done() or sql("SELECT 1 FROM pg_stat_activity WHERE wait_event_type='Lock' LIMIT 1"):
                    break
        finally:
            holder.close()
        answer = job.result()
        assert answer["merged"] == 1 and not answer["errors"], answer
    print("single transfer waits for a busy recipient")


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
        assert not second_gate.ask("SELECT id FROM roulette_rounds WHERE result IS NULL FOR NO KEY UPDATE SKIP LOCKED;"), \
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
        assert not holder.ask("SELECT id FROM roulette_rounds WHERE result IS NULL FOR NO KEY UPDATE SKIP LOCKED;"), \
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
            assert not holder.ask("SELECT id FROM roulette_rounds WHERE result IS NULL FOR SHARE SKIP LOCKED;")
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
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s, server(program, WORKERS=4) as other, ThreadPoolExecutor(20) as pool:
        client(s)
        client(other)
        if "wheel" in sys.argv[2:]:
            independent_bet(s, pool)
            racing_draw(s, pool)
            wheel_retry(s)
            crowded_wheel(program)
            return
        absent = player(7400)
        s.tokens[absent] = token(absent, accountId="account-1")
        for path, payload in [("/api/v1/casino/exchange", {"turns": 10}),
                              (WHEEL + "bet", {"betType": "red", "betValue": "red", "amount": 10})]:
            status, body, _ = s.ask("POST", path, absent, payload)
            assert status == 400 and body["error"]["code"] == "NO_ZONE", (status, body)
        if "boundaries" in sys.argv[2:]:
            for check in (busy_pair, empty_board, own_season):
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
        independent_bet(s, pool)
        racing_draw(s, pool)
        wheel_retry(s)
        large(s)
        capped(s)
    crowded_wheel(program)


if __name__ == "__main__":
    main(sys.argv[1])
