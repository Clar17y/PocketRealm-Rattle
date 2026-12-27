"""Exercise the real office routes and receipts against the disposable trial database."""

from concurrent.futures import ThreadPoolExecutor
import sys
import time

from check import Proxy, player, server, sql, token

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
    time.sleep(2)
    clock = sql("SELECT result IS NOT NULL FROM roulette_rounds") == [["t"]]

    def settle(i):
        status, body, _ = (s, other)[i % 2].ask("GET", WHEEL + "round", player(1 + i % 3))
        assert status == 200 and body["phase"] == "result", (status, body)
        return body["result"]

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
          "clock settled" if clock else "HTTP settled, clock hook absent")


def season(s, proxy):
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
    result = post(s, path + "merge")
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


def main(program):
    seed()
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s, server(program, WORKERS=4) as other, ThreadPoolExecutor(20) as pool:
        client(s)
        client(other)
        wagers(s, other, pool)
        season(s, proxy)


if __name__ == "__main__":
    main(sys.argv[1])
