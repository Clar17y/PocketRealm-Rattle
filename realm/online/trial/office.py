"""Exercise the real office routes and receipts against the disposable trial database."""

from concurrent.futures import ThreadPoolExecutor
import subprocess
import sys
import time

from check import Proxy, Session, player, server, sql, token, waits

ADMIN = player(97)
WHEEL = "/api/v1/casino/roulette/"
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
    red = number in (1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36)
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
    print("one successor, two late refusals, payment kept exactly once after lost COMMIT reply")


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
            VALUES ('harvest','autumn',1,1,'[]','{player(1)}')""")
    holder = Session()
    try:
        assert holder.ask("BEGIN; SELECT id FROM guild_expeditions WHERE id='harvest' FOR UPDATE;") == ["harvest"]
        job = pool.submit(post, s, path + "merge")
        waits()
        assert holder.ask("SELECT id FROM players WHERE id='crop' FOR UPDATE NOWAIT;") == ["crop"]
    finally:
        holder.close()
    result = job.result()
    assert sql("SELECT id FROM guild_expeditions WHERE id='harvest'") == []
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


def main(program):
    seed()
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s, server(program, WORKERS=4) as other, ThreadPoolExecutor(20) as pool:
        client(s)
        client(other)
        absent = player(7400)
        s.tokens[absent] = token(absent, accountId="account-1")
        for path, payload in [("/api/v1/casino/exchange", {"turns": 10}),
                              (WHEEL + "bet", {"betType": "red", "betValue": "red", "amount": 10})]:
            status, body, _ = s.ask("POST", path, absent, payload)
            assert status == 400 and body["error"]["code"] == "NO_ZONE", (status, body)
        wagers(s, other, pool)
        late_bet(s, other, proxy)
        season(s, proxy, pool)
        partial_merge(s, other, pool)


if __name__ == "__main__":
    main(sys.argv[1])
