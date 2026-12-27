"""Real-database trials for shared/events and parts/rounds.

    rounds.py SERVER [NAME...]
"""
from __future__ import annotations

import gzip
import json
import subprocess
import sys

from concurrent.futures import ThreadPoolExecutor
from check import Proxy, put, receipts, server, sql, token, turns
import rows


def events(_program):
    names = rows.tables()
    rows.load(names)
    player_id = sql("SELECT id FROM players ORDER BY id LIMIT 1;")[0][0]
    zone_id = sql("SELECT id FROM zones WHERE zone_type = 'wild' ORDER BY id LIMIT 1;")[0][0]
    # Older trial databases predate the private cooldown table.
    sql("""CREATE TABLE IF NOT EXISTS rattle.cooldowns(subject text PRIMARY KEY, until_ms bigint NOT NULL);
        DELETE FROM rattle.cooldowns WHERE subject IN ('events:scheduler','events:boss');""")
    # Point the player at a nonexistent encounter site so check_activity must clear it.
    sql(f"UPDATE players SET active_encounter_site_id = '00000000-0000-4000-8000-00000000dead' WHERE id = '{player_id}';")
    run = subprocess.run(["./bin/events_trial", player_id, zone_id], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    stale = sql(f"SELECT active_encounter_site_id FROM players WHERE id = '{player_id}';")[0][0]
    assert stale == "", f"expected cleared site lockout, got {stale!r}"
    chat_count = int(sql("SELECT count(*) FROM chat_messages;")[0][0])
    assert chat_count == 4, f"expected 4 system messages (2 spawn + 2 expire), got {chat_count}"
    print("  events service passed spawn, caps, effects, cancel, expire, messages and lockout cleanup")


def shop(program):
    rows.load(rows.tables())
    sql("""INSERT INTO item_templates(id,name,item_type,slot,tier,base_stats,required_level,max_durability,stackable,set_id)
        VALUES(gen_random_uuid()::text,'Vanguard Cuirass','armor','chest',1,'{"defence":18,"maxHp":50}',1,100,false,'vanguard');""")
    actors = sql("SELECT id,account_id FROM players WHERE NOT is_bot ORDER BY id LIMIT 2")
    assert len(actors) == 2
    a, b = (actor[0] for actor in actors)
    sql(f"""UPDATE players SET expedition_tokens=120,
        current_zone_id=(SELECT id FROM zones WHERE zone_type='town' LIMIT 1) WHERE id IN ('{a}','{b}');""")
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s:
        for player, account in actors:
            s.tokens[player] = token(player, accountId=account)

        def buy(who):
            status, body, _ = s.ask("POST", "/api/v1/expedition/shop/purchase", who, {"itemId": "vanguard_chest"})
            if status != 200:
                assert status == 400 and body["error"]["code"] == "INSUFFICIENT_TOKENS", (status, body)
            else:
                assert body["tokensRemaining"] == 0 and body["item"]["isSoulbound"]
            return status

        with ThreadPoolExecutor(6) as pool:
            outcomes = list(pool.map(buy, [a, b, a, b, a, b]))
        assert outcomes.count(200) == 2
        for who in (a, b):
            totals = sql(f"""SELECT p.expedition_tokens,count(i.id) FROM players p
                LEFT JOIN items i ON p.id=i.owner_id AND i.is_soulbound
                WHERE p.id='{who}' GROUP BY p.id;""")
            assert totals == [["0", "1"]], totals
        for cut in ("before", "after"):
            sql(f"UPDATE players SET expedition_tokens=120 WHERE id='{a}';")
            before = receipts()
            count = int(sql(f"SELECT count(*) FROM items WHERE owner_id='{a}';")[0][0])
            proxy.plan = cut
            assert buy(a) == 200 and proxy.plan is None
            assert receipts() == before + 1, (before, receipts())
            assert int(sql(f"SELECT count(*) FROM items WHERE owner_id='{a}';")[0][0]) == count + 1
            assert sql(f"SELECT expedition_tokens FROM players WHERE id='{a}';") == [["0"]]
    print("  shop passed simultaneous purchases and lost COMMIT before and after")


def expedition_fixture():
    with gzip.open(rows.RECORDINGS / "conquest.json.gz") as stream:
        setup = json.load(stream)["steps"][0]["setup"]
    rows.load(rows.tables(), setup)
    actors = sql("SELECT p.id,p.account_id FROM players p JOIN guild_members m ON m.player_id=p.id ORDER BY m.role")
    return actors


def expedition(program):
    actors = expedition_fixture()
    a, b = (actor[0] for actor in actors)
    for who in (a, b):
        put(who, 1000)
    balance = int(sql("SELECT treasury_turns FROM guilds;")[0][0])
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s:
        for who, account in actors:
            s.tokens[who] = token(who, accountId=account)
        # Complete the independent first-visit write before arming the connection cut.
        assert s.ask("GET", "/api/v1/expedition/cooldowns", a)[0] == 200
        proxy.plan = "after"
        before = receipts()
        status, body, _ = s.ask("POST", "/api/v1/expedition/launch", a, {"tier": 1})
        assert status == 201 and proxy.plan is None, (status, body)
        assert receipts() == before + 1, (before, receipts())
        assert int(sql("SELECT treasury_turns FROM guilds;")[0][0]) == balance - 50000
        assert sql("SELECT count(*) FROM guild_expeditions;") == [["1"]]
        assert sql("SELECT count(*) FROM guild_logs WHERE event_type='expedition_launched';") == [["1"]]
        path = "/api/v1/expedition/" + body["expedition"]["id"]

        def join(who):
            status, body, _ = s.ask("POST", path + "/signup", who, {})
            if status != 200:
                assert status == 400 and body["error"]["code"] == "ALREADY_SIGNED_UP", (status, body)
            return status

        with ThreadPoolExecutor(4) as pool:
            result = list(pool.map(join, (a, b, a, b)))
        assert sorted(result) == [200, 200, 400, 400]
        assert sql("SELECT count(*) FROM guild_expedition_members;") == [["2"]]
        assert 1400 <= turns(a) + turns(b) <= 1410
        for action in ("force-start", "abandon"):
            status, body, _ = s.ask("POST", path + "/" + action, a, {})
            assert status == 200, (action, status, body)
        assert sql("SELECT count(*) FROM expedition_cooldowns;") == [["2"]]
        assert sql("SELECT status FROM guild_expeditions;") == [["failed"]]
    print("  one launch across lost COMMIT, two paid signups, two refusals and two cooldowns")


def admin(program):
    actors = expedition_fixture()
    leader, account = actors[0]
    sql(f"UPDATE accounts SET role='admin' WHERE id='{account}';")
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s:
        s.tokens[leader] = token(leader, accountId=account, role="admin")

        def post(path, args=None, expected=200):
            status, body, _ = s.ask("POST", "/api/v1/" + path, leader, args or {})
            assert status == expected, (path, status, body)
            return body

        fill = "admin/expedition/fill"
        assert post(fill, expected=404)["error"]["code"] == "NO_EXPEDITION"
        run = post("expedition/launch", {"tier": 1}, 201)["expedition"]["id"]
        before = receipts()
        proxy.plan = "after"
        result = post(fill)
        assert result["botsCreated"] == 5 and result["totalParticipants"] == 5 and proxy.plan is None
        assert receipts() == before + 1
        assert post(fill)["botsCreated"] == 0
        assert sql("""SELECT count(DISTINCT m.player_id),count(s.player_id)
            FROM guild_expedition_members m JOIN players p ON p.id=m.player_id
            JOIN player_skills s ON s.player_id=m.player_id WHERE p.is_bot AND s.level=10;""") == [["5", "75"]]
        assert sql("""SELECT count(*) FROM combat_template_slots s JOIN combat_templates t ON t.id=s.template_id
            JOIN guild_expedition_members m ON t.player_id=m.player_id WHERE t.is_active;""") == [["25"]]
        assert post("admin/expedition/reset-cooldowns")["expeditionsReset"] == 0
        post(f"expedition/{run}/abandon")
        assert sql("SELECT count(*) FROM guild_expedition_members") == [["0"]]
        assert sql("SELECT count(*) FROM players WHERE is_bot AND username LIKE 'ExpBot_%'") == [["0"]]
        assert sql("SELECT jsonb_array_length(expedition_attempt_logs) FROM guild_expeditions") == [["1"]]
        assert post("admin/expedition/reset-cooldowns")["expeditionsReset"] == 1
    print("  admin created five bots once across lost COMMIT, checked skills, slots, abandonment and cleanup")


def round_view(program):
    rows.load(rows.tables())
    actors = sql("SELECT id,account_id FROM players WHERE NOT is_bot ORDER BY id LIMIT 3")
    (admin_id, account), (fighter, _), (visitor, _) = actors
    sql(f"UPDATE accounts SET role='admin' WHERE id='{account}';")
    mob = sql("SELECT id FROM mob_templates WHERE boss_base_hp IS NOT NULL LIMIT 1;")[0][0]
    zone = sql("SELECT id FROM zones WHERE zone_type='wild' LIMIT 1;")[0][0]
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s:
        for who, owner in actors:
            s.tokens[who] = token(who, accountId=owner, role="admin" if who == admin_id else "player")
        status, body, _ = s.ask("POST", "/api/v1/admin/boss/spawn", admin_id, {"mobTemplateId": mob, "zoneId": zone})
        assert status == 200, (status, body)
        encounter = body["encounter"]["id"]
        path = "/api/v1/boss/" + encounter + "/round/1"
        assert s.ask("GET", path, visitor)[0] == 404
        sql(f"""INSERT INTO boss_participants(id, encounter_id, player_id, round_number, turns_committed,
                total_damage, auto_sign_up, current_hp, threat)
            VALUES(gen_random_uuid()::text,'{encounter}','{fighter}',1,200,12,true,91,23),
                (gen_random_uuid()::text,'{encounter}','{admin_id}',1,200,17,true,87,37);""")
        for who in (fighter, visitor):
            status, body, _ = s.ask("GET", path, who)
            assert status == 200 and body["round"] == 1, (status, body)
            first, second = body["participants"]
            assert [first["totalDamage"], second["totalDamage"]] == [17, 12]
            assert "encounterId" not in first and "roundNumber" not in first
            if who == fighter:
                assert first["playerId"] == admin_id and second["playerId"] == fighter
                assert first["currentHp"] == 87 and second["autoSignUp"]
            else:
                for index, row in enumerate((first, second), 1):
                    assert row["id"] == row["playerId"] == f"participant-{index}"
                    assert not row["autoSignUp"]
                    assert all(row[k] == 0 for k in ("turnsCommitted", "currentHp", "currentStamina",
                                                     "currentMana", "threat", "templateRound"))
    print("  empty, private and public boss round views passed")


def before_step(suite, name):
    """Reconstruct the original tables just before the request, including fixture edits."""
    with gzip.open(rows.RECORDINGS / (suite + ".json.gz")) as stream:
        steps = json.load(stream)["steps"]
    changes = []
    for step in steps:
        changes.extend(step.get("setup", ()))
        if step["name"] == name:
            rows.load(rows.tables(), changes)
            return step["requests"][0]["url"]
        changes.extend(step["rows"])
    raise AssertionError(name)


def login(s):
    with gzip.open(rows.RECORDINGS / "players.json.gz") as stream:
        users = json.load(stream)["users"]
    for actor in users.values():
        who = actor["id"]
        s.tokens[who] = token(who, accountId=actor["accountId"], role=actor["role"])
    return tuple(users[key]["id"] for key in "abcd")


def recover(program):
    path = before_step("expedition", "expedition-recover-ko-success")
    sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2099-01-01';")
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s:
        _, _, who, _ = login(s)
        put(who, 1000)
        assert s.ask("GET", "/api/v1/expedition/cooldowns", who)[0] == 200
        before = receipts()
        proxy.plan = "before"

        def revive(_):
            status, answer, _ = s.ask("POST", path, who, {})
            if status == 200:
                member = answer["member"]
                assert member["currentHp"] == 31 and not member["isKnockedOut"]
            else:
                assert status == 400 and answer["error"]["code"] == "NOT_KNOCKED_OUT", (status, answer)
            return status

        with ThreadPoolExecutor(3) as pool:
            assert sorted(pool.map(revive, range(3))) == [200, 400, 400]
        assert proxy.plan is None and receipts() == before + 1
        assert 500 <= turns(who) <= 505
        assert sql(f"""SELECT current_hp,is_knocked_out FROM guild_expedition_members
                      WHERE player_id='{who}'""") == [["31", "f"]]
    print("  recovery survived a dropped COMMIT and two duplicate requests with one debit")


TESTS = {"events": events, "shop": shop, "expedition": expedition, "admin": admin, "round": round_view, "recover": recover}


def main():
    program = sys.argv[1]
    selected = sys.argv[2:] or list(TESTS)
    for name in selected:
        print(f"trial {name}")
        TESTS[name](program)


if __name__ == "__main__":
    main()
