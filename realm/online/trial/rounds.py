"""Real-database trials for shared/events and parts/rounds.

    rounds.py SERVER [NAME...]
"""
from __future__ import annotations

import json
import subprocess
import tempfile
import time

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager, nullcontext
from check import (Proxy, Session, example, held, ids, port, put, receipts, recording, run_tests, server, soon,
                   sql, standstill, token, turns, until, waits, warm_visit)
import rows


def aside(_program):
    """A rolled back step never reports a success, even with an uncertain outer COMMIT."""
    deliveries = ["saved once", "saved inside", "saved last"]
    for cut in ("before", "after"):
        proxy = Proxy()
        proxy.plan = cut
        lines = example("aside", 1, proxy)
        assert proxy.plan is None and proxy.probes == 1, lines
        assert lines[-5:] == deliveries + ["answer 200 aside", "live aside kept"], lines
        assert lines.count("saved once") == 1 and "wrong delivery" not in lines
        assert lines.count("step undone") == (2 if cut == "before" else 1), lines
        assert lines.count("action undone") == int(cut == "before"), lines
    for name in ("aside-view", "aside-deadlock", "aside-conflict", "aside-lost", "aside-replan"):
        lines = example(name, 1)
        assert sum(line.startswith("run ") for line in lines) == 2, lines
        assert lines[-5:] == deliveries + [f"answer 200 {name}", f"live {name} kept"], lines
        assert all(lines.count(item) == 1 for item in deliveries) and "wrong delivery" not in lines, lines
        assert lines.count("action undone") == int(name != "aside-view"), lines
    for name, error in (("one", "Broken row"), ("row", "Broken row"), ("slow", "Busy 57014"), ("lock", "Busy 55P03")):
        lines = example("aside-" + name, 0)
        assert lines[-1].startswith("error " + error) and "saved once" not in lines, lines


def events(_program):
    names = rows.tables()
    rows.load(names)
    player_id = sql("SELECT id FROM players ORDER BY id LIMIT 1;")[0][0]
    zone_id = sql("SELECT id FROM zones WHERE zone_type = 'wild' ORDER BY id LIMIT 1;")[0][0]
    sql("DELETE FROM rattle.cooldowns WHERE subject IN ('events:scheduler','events:boss')")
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
        VALUES(gen_random_uuid()::text,'Vanguard Cuirass','armor','chest',1,'{"armor":18,"health":50}',1,100,false,'vanguard');""")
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
    setup = recording("conquest")["steps"][0]["setup"]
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
        warm_visit(s, a, fixed=False)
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
        status, body, _ = s.ask("POST", path + "/force-start", a, {})
        assert status == 200, body
        # Check the whole party receives cooldowns in one statement and in roster order.
        sql("""CREATE FUNCTION rattle.check_party() RETURNS trigger LANGUAGE plpgsql AS $$
               BEGIN
                   IF (SELECT count(*) FROM added) <> 2 THEN RAISE EXCEPTION 'partial cooldown batch'; END IF;
                   RETURN NULL;
               END $$;
               CREATE TRIGGER check_party AFTER INSERT ON expedition_cooldowns
               REFERENCING NEW TABLE AS added FOR EACH STATEMENT EXECUTE FUNCTION rattle.check_party()""")
        try:
            status, body, _ = s.ask("POST", path + "/abandon", a, {})
            assert status == 200, body
        finally:
            sql("DROP TRIGGER check_party ON expedition_cooldowns; DROP FUNCTION rattle.check_party()")
        roster = sql('SELECT player_id FROM guild_expedition_members ORDER BY signed_up_at,player_id COLLATE "C"')
        assert len(roster) == 2
        assert sql("SELECT player_id FROM expedition_cooldowns WHERE tier=1 ORDER BY ctid") == roster
        assert sql("SELECT count(DISTINCT id),count(DISTINCT expires_at) FROM expedition_cooldowns") == [["2", "1"]]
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
        # Force a single UUID collision. A sequence survives rollback and counts both full batches.
        sql("""CREATE SEQUENCE rattle.cooldown_ids;
               CREATE FUNCTION rattle.collide() RETURNS trigger LANGUAGE plpgsql AS $$
               BEGIN
                   IF nextval('rattle.cooldown_ids') <= 2 THEN NEW.id := '00000000-0000-4000-8000-000000000001'; END IF;
                   RETURN NEW;
               END $$;
               CREATE TRIGGER collide BEFORE INSERT ON expedition_cooldowns
               FOR EACH ROW EXECUTE FUNCTION rattle.collide()""")
        try:
            before = receipts()
            post(f"expedition/{run}/abandon")
            assert sql("SELECT last_value FROM rattle.cooldown_ids") == [["10"]]
            assert receipts() == before + 1
        finally:
            sql("DROP TRIGGER collide ON expedition_cooldowns; DROP FUNCTION rattle.collide(); DROP SEQUENCE rattle.cooldown_ids")
        assert sql("SELECT count(*) FROM guild_expedition_members") == [["0"]]
        assert sql("SELECT count(*) FROM players WHERE is_bot AND username LIKE 'ExpBot_%'") == [["0"]]
        assert sql("SELECT jsonb_array_length(expedition_attempt_logs) FROM guild_expeditions") == [["1"]]
        assert post("admin/expedition/reset-cooldowns")["expeditionsReset"] == 1
    print("  admin created five bots once across lost COMMIT, checked skills, slots, abandonment and cleanup")


def reset_locks(program):
    """A second run finishes while the reset waits for the first one."""
    before_step("conquest", "clear-room-1")
    leader, account = sql("""SELECT p.id,p.account_id FROM players p JOIN guild_members m ON m.player_id=p.id
                              WHERE m.role='leader'""")[0]
    sql(f"""UPDATE accounts SET role='admin' WHERE id='{account}';
        UPDATE guild_expeditions SET status='completed',completed_at=now();
        INSERT INTO guild_expeditions(id,guild_id,tier,status,total_rooms,room_definitions,launched_by,theme_id)
            SELECT 'late',guild_id,tier,'recruiting',total_rooms,room_definitions,launched_by,theme_id FROM guild_expeditions;""")
    with server(program) as s, ThreadPoolExecutor(1) as pool:
        s.tokens[leader] = token(leader, accountId=account, role="admin")
        warm_visit(s, leader, fixed=False)
        first, second = Session(), Session()
        try:
            first.ask("BEGIN; SELECT id FROM guild_expeditions WHERE status='completed' FOR NO KEY UPDATE;")
            job = pool.submit(s.ask, "POST", "/api/v1/admin/expedition/reset-cooldowns", leader, {})
            waits()
            free = f"""SELECT id FROM players WHERE id='{leader}' FOR NO KEY UPDATE SKIP LOCKED;
                       SELECT id FROM guilds FOR NO KEY UPDATE SKIP LOCKED;"""
            assert len(sql(free)) == 2, "reset took the admin or guild before the completed run"
            assert sql("SELECT id FROM guild_expeditions WHERE id='late' FOR NO KEY UPDATE SKIP LOCKED") == [["late"]]
            second.ask("BEGIN; UPDATE guild_expeditions SET status='failed',completed_at=now() WHERE id='late';")
            second.ask("COMMIT; BEGIN; SELECT id FROM guild_expeditions WHERE id='late' FOR NO KEY UPDATE;")
            first.ask("COMMIT;")
            waits()
            assert len(sql(free)) == 2, "newly finished run was not replanned"
            first.ask(f"BEGIN; SELECT id FROM players WHERE id<>'{leader}' FOR NO KEY UPDATE;")
            second.ask("COMMIT;")
            status, body, _ = job.result(timeout=5)
            assert status == 200 and body["expeditionsReset"] == 2, (status, body)
            assert sql("SELECT count(*) FROM guild_expeditions WHERE completed_at=TIMESTAMP '2000-01-01'") == [["2"]]
        finally:
            first.close()
            second.close()


def active_order(program):
    step = before_step("boss", "boss-active-waiting")
    path = step["requests"][0]["url"]
    expected = step["responses"][0]["json"]["encounters"][0]
    with server(program) as s:
        status, answer, _ = s.ask("GET", path, login(s)[0])
        assert status == 200
        actual = answer["encounters"][0]
        assert list(actual) == list(expected), list(actual)
    print("  active boss field order matches the recording")


def round_view(program):
    rows.load(rows.tables())
    actors = sql("SELECT id,account_id FROM players WHERE NOT is_bot ORDER BY id LIMIT 3")
    (admin_id, account), (fighter, _), (visitor, owner) = actors
    sql(f"UPDATE accounts SET role='player' WHERE id='{owner}';")
    sql(f"UPDATE accounts SET role='admin' WHERE id='{account}';")
    mob = sql("SELECT id FROM mob_templates WHERE boss_base_hp IS NOT NULL LIMIT 1;")[0][0]
    zone = sql("SELECT id FROM zones WHERE zone_type='wild' LIMIT 1;")[0][0]
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s:
        for who, owner in actors:
            s.tokens[who] = token(who, accountId=owner, role="admin" if who == admin_id else "player")
        status, body, _ = s.ask("POST", "/api/v1/admin/boss/spawn", admin_id, {"mobTemplateId": mob, "zoneId": zone})
        assert status == 200, (status, body)
        other = sql("SELECT id FROM mob_templates WHERE NOT is_boss LIMIT 1")[0][0]
        status, error, _ = s.ask("POST", "/api/v1/admin/boss/spawn", admin_id, {"mobTemplateId": other, "zoneId": zone})
        assert status == 400 and error["error"]["code"] == "INVALID_BOSS"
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
        for role, claimed, private in (("player", "admin", False), ("admin", "player", True)):
            sql(f"UPDATE accounts SET role='{role}' WHERE id='{owner}'")
            s.tokens[visitor] = token(visitor, accountId=owner, role=claimed)
            for page in (path, path.removesuffix("/round/1")):
                status, result, _ = s.ask("GET", page, visitor)
                assert status == 200 and result["participants"][0]["currentHp"] == (87 if private else 0)
    print("  boss privacy for participants, bystanders and database administrators passed")


def before_step(suite, name):
    """Reconstruct the original tables just before the request, including fixture edits."""
    changes, step = until(suite, name)
    rows.load(rows.tables(), changes)
    # Replacing the public runs invalidates every cached fight from the previous fixture.
    sql("TRUNCATE rattle.expedition_fights")
    return step


def login(s, users=None):
    if users is None:
        users = recording("players")["users"]
    for actor in users.values():
        who = actor["id"]
        s.tokens[who] = token(who, accountId=actor["accountId"], role=actor["role"])
    return tuple(users[key]["id"] for key in "abcd")


def recover(program):
    path = before_step("expedition", "expedition-recover-ko-success")["requests"][0]["url"]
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


@contextmanager
def refuse_insert(table, condition="true", state="P0001"):
    """Only fixed trial table names and conditions belong here."""
    sql(f"""CREATE FUNCTION rattle.refuse_insert() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'trial refusal' USING ERRCODE='{state}'; END $$;
            CREATE TRIGGER refuse_insert BEFORE INSERT ON {table} FOR EACH ROW
            WHEN ({condition}) EXECUTE FUNCTION rattle.refuse_insert()""")
    try:
        yield
    finally:
        sql(f"DROP TRIGGER refuse_insert ON {table}; DROP FUNCTION rattle.refuse_insert()")


def refused_event(program):
    rows.load(rows.tables())
    sql("""INSERT INTO world_events(id,type,title,description,effect_type,effect_value,started_at,expires_at)
           VALUES ('ended','mob','Ended','Trial','damage_up',0.1,'2001-01-01','2001-01-02')""")
    with refuse_insert("chat_messages", "NEW.message LIKE 'Event ended: %'"):
        for level in ("error", "silent"):
            sql("UPDATE world_events SET status='active' WHERE id='ended'")
            with tempfile.TemporaryFile("w+") as log, server(standstill(program), log=log, PORT=port(), LOG_LEVEL=level) as s:
                assert s.ask("GET", "/api/v1/events", login(s)[0])[0] == 200
                assert sql("SELECT status FROM world_events WHERE id='ended'") == [["expired"]]
                assert sql("SELECT count(*) FROM chat_messages WHERE message LIKE 'Event ended: %'") == [["0"]]
                log.seek(0)
                assert ("optional step refused P0001" in log.read()) == (level == "error"), level


def standalone(program):
    """Only shared spawns have a reason to restart at a stricter isolation level."""
    rows.load(rows.tables())
    sql("""INSERT INTO world_events(id,type,title,description,effect_type,effect_value,started_at,expires_at)
           VALUES ('ended','mob','Ended','Trial','damage_up',0.1,'2001-01-01','2001-01-02')""")
    with refuse_insert("chat_messages", "NEW.message LIKE 'Event ended: %'", "25001"), server(standstill(program)) as s:
        status = s.ask("GET", "/api/v1/events", login(s)[0])[0]
        saved = sql("SELECT status FROM world_events WHERE id='ended'")
        assert status == 200 and saved == [["expired"]], ("chat rolled back expiry", status, saved)


def solo_round(program):
    """See the statement that PostgreSQL is executing while saving a forced round."""
    page = long_room()
    with server(program) as s, ThreadPoolExecutor(1) as pool:
        a = login(s)[0]
        sql("""CREATE FUNCTION rattle.pause_round() RETURNS trigger LANGUAGE plpgsql AS $$
               BEGIN PERFORM pg_advisory_xact_lock(200033); RETURN NEW; END $$;
               CREATE TRIGGER pause_round BEFORE UPDATE OF room_definitions ON guild_expeditions
               FOR EACH ROW EXECUTE FUNCTION rattle.pause_round()""")
        try:
            holder = Session()
            try:
                holder.ask("BEGIN; SELECT pg_advisory_xact_lock(200033);")
                order = pool.submit(s.ask, "POST", page + "/force-round", a, {})
                waits()
                query, = sql("SELECT query LIKE '%$5%' AND query NOT LIKE '%$6%' FROM pg_stat_activity WHERE wait_event_type='Lock'")
            finally:
                holder.close()
            assert order.result()[0] == 200
            assert query == ["t"], "solo round changed its five bindings"
        finally:
            sql("DROP TRIGGER pause_round ON guild_expeditions; DROP FUNCTION rattle.pause_round()")


def boss_fall(program, refuse=False):
    path = before_step("bossfall", "finish-wolf-1-resolve")["requests"][0]["url"]
    # Force a lethal rescale even when both attacks miss. Leave nothing due during warmup.
    sql("UPDATE boss_encounters SET current_hp=1,max_hp=1000000,next_round_at=TIMESTAMP '2099-01-01';")
    proxy = Proxy()
    with ExitStack() as stack:
        if refuse:
            stack.enter_context(refuse_insert("chat_activities", "NEW.event_type='boss_defeat' AND NEW.scope='global'"))
        log = stack.enter_context(tempfile.TemporaryFile("w+"))
        s = stack.enter_context(server(program, proxy.url, WORKERS=4, log=log))
        a, b, visitor, _ = login(s)
        for who in (a, b, visitor):
            assert s.ask("GET", path, who)[0] == 200
        before = receipts()
        proxy.plan = "after"
        sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01';")
        status, answer, _ = s.ask("GET", path, a)
        assert status == 200 and answer["myRewards"], (status, answer)
        assert proxy.plan is None and receipts() == before + 1
        assert sql("""SELECT status,round_number,current_hp,next_round_at IS NULL,
                      jsonb_array_length(round_summaries),(SELECT count(*) FROM jsonb_object_keys(rewards_by_player))
                      FROM boss_encounters""") == [["defeated", "1", "0", "t", "1", "2"]]
        totals = """SELECT p.id,p.character_xp,sum(i.quantity) FROM players p JOIN items i ON i.owner_id=p.id
                    GROUP BY p.id ORDER BY p.id"""
        paid = sql(totals)
        for who in (a, b):
            status, result, _ = s.ask("GET", path, who)
            assert status == 200 and result["myRewards"]["xp"]["rawXp"] > 0
            rewards = result["myRewards"]["loot"]
            trophy = next(item for item in rewards if item["itemName"] == "Alpha Wolf Fang")
            assert 2 <= trophy["quantity"] <= 4
            assert sql(f"""SELECT sum(quantity) FROM items WHERE owner_id='{who}'
                          AND template_id='{trophy["itemTemplateId"]}'""") == [[str(trophy["quantity"])]]
        status, result, _ = s.ask("GET", path, visitor)
        assert status == 200 and result["myRewards"] is None and result["encounter"]["killedBy"] is None
        assert sql(totals) == paid
        assert sql("SELECT scope FROM chat_activities WHERE event_type='boss_defeat' ORDER BY scope") == (
            [["zone"]] if refuse else [["global"], ["zone"]])
        if refuse:
            assert sql("""SELECT count(*) FROM chat_messages WHERE channel_id='world'
                          AND message LIKE '%has been defeated%'""") == [["0"]]
            log.seek(0)
            assert sum("optional step refused P0001" in line and "chat_activities" in line for line in log) == 1
    print("  lost lethal COMMIT, both owners paid once and bystander rewards hidden")


EFFECT = dict(name="Burn", stat="damage", modifier=-0.5, roundsRemaining=2, damagePerRound=3, dotDamageType="magic")
SUMMARY = dict(round=1, bossDamage=4, totalPlayerDamage=12, bossHpPercent=90, playersAlive=2, playersDead=0)
REWARD = dict(loot=[dict(itemTemplateId="fang", quantity=2, itemName="Fang", rarity="common")],
              xp=dict(skillType="magic", rawXp=31, xpAfterEfficiency=20, leveledUp=False, newLevel=1),
              recipeUnlocked=dict(recipeId="glove", recipeName="Glove", soulbound=True))


def boss_columns(program):
    path = before_step("bossfall", "finish-wolf-1-resolve")["requests"][0]["url"]
    sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2099-01-01'")
    with tempfile.TemporaryFile("w+") as log, server(standstill(program), log=log, PORT=port(), LOG_LEVEL="warn") as s:
        a, b, _, _ = login(s)

        def save(effects, summaries, rewards):
            sql(f"""UPDATE boss_encounters SET boss_effects='{json.dumps(effects)}',
                    round_summaries='{json.dumps(summaries)}', rewards_by_player='{json.dumps(rewards)}'""")

        def read(url):
            status, body, _ = s.ask("GET", url, a)
            assert status == 200, status
            return body

        def warnings():
            log.seek(0)
            lines = log.read()
            assert "private-marker" not in lines
            return [lines.count("warning invalid boss JSON " + key) for key in ("bossEffects", "roundSummaries", "rewardsByPlayer")]

        def values(page):
            return page["encounter"]["bossEffects"], page["encounter"]["roundSummaries"], page["myRewards"]

        save([EFFECT, dict(EFFECT, dotDamageType="private-marker")], [SUMMARY, dict(SUMMARY, playersDead="0")],
             {a: REWARD, b: dict(REWARD, recipeUnlocked=dict(recipeId="x", recipeName="x"))})
        bad = values(read(path))
        history = values(read("/api/v1/boss/history")["entries"][0])
        active = read("/api/v1/boss/active")["encounters"][0]
        assert "rewardsByPlayer" not in active
        save(None, None, [])
        empty = values(read(path))
        seen = warnings()
        # Check all three columns, including a bad sibling, and the warning for a non-object reward map.
        assert (bad, history, active["bossEffects"], active["roundSummaries"], empty, seen) == (
            ([], None, None), ([], None, None), [], None, ([], None, None), [3, 3, 4]), (bad, history, empty, seen)
        save([dict(EFFECT, extra=1)], [dict(SUMMARY, extra=1)], {a: dict(REWARD, extra=1)})
        assert values(read(path)) == ([EFFECT], [SUMMARY], REWARD)
        save([], [], None)
        assert values(read(path)) == ([], [], None) and warnings() == seen
        for broken in ({"loot": "bad"}, {"loot": [{"quantity": 2}]}, {"loot": [{"itemTemplateId": "x"}]},
                       dict(REWARD, xp={"newLevel": 2}), dict(REWARD, xp=None)):
            save([], None, {a: broken})
            assert read(path)["myRewards"] is None
        assert warnings() == [3, 3, 9]
    # The last malformed reward is still present. Suppressing the warning must not change the page.
    with tempfile.TemporaryFile("w+") as log, server(standstill(program), log=log, PORT=port(), LOG_LEVEL="error") as s:
        status, body, _ = s.ask("GET", path, login(s)[0])
        assert status == 200 and body["myRewards"] is None
        log.seek(0)
        assert "warning invalid boss JSON" not in log.read(), "boss warning at error"


def boss_carry(program):
    path = before_step("bossfall", "finish-wolf-1-resolve")["requests"][0]["url"]
    sql(f"""UPDATE boss_encounters SET current_hp=max_hp,next_round_at=TIMESTAMP '2001-01-01',
            boss_effects='{json.dumps([EFFECT])}',round_summaries='[{{"round":0}}]';
            UPDATE boss_participants SET current_hp=500""")
    with server(program) as s:
        status, answer, _ = s.ask("GET", path, login(s)[0])
        assert status == 200, status
        encounter = answer["encounter"]
        saved = sql("SELECT boss_effects,round_summaries FROM boss_encounters")[0]
        effects, summaries = map(json.loads, saved)
        assert (effects, [r["round"] for r in summaries]) == ([EFFECT], [1]), (effects, summaries)
        assert encounter["bossEffects"] == effects and encounter["roundSummaries"] == summaries


def excess_wipes(_program):
    runs = batch(False, 4)[:4]
    sql("UPDATE guild_expedition_members SET current_hp=0")
    counts = (2, 3, 999, 2**31 - 1)
    for (run, _), count in zip(runs, counts):
        sql(f"UPDATE guild_expeditions SET wipe_count={count} WHERE id='{run}'")
    tick("raid")
    tick("raid")
    for (run, _), count in zip(runs, counts):
        assert sql(f"""SELECT status,wipe_count,completed_at IS NOT NULL,next_round_at IS NULL,
                       (SELECT count(*) FROM guild_logs WHERE guild_id=e.guild_id AND event_type='expedition_failed'),
                       (SELECT count(*) FROM expedition_cooldowns c JOIN guild_expedition_members m USING(player_id)
                        WHERE m.expedition_id=e.id) FROM guild_expeditions e WHERE id='{run}'""") == [
                            ["failed", str(min(count + 1, 2**31 - 1)), "t", "t", "1", "8"]], count


def broken_run(program):
    path = long_room()
    run = path.rsplit("/", 1)[1]
    with server(program) as s:
        who = login(s)[0]
        for change, expected in (("theme_id=NULL", (500, "NO_THEMES")),
                                 ("theme_id='bandit_camp',room_definitions='[]'", (400, "NO_ROOM"))):
            sql(f"UPDATE guild_expeditions SET {change}")
            status, body, _ = s.ask("POST", path + "/auto-resolve", who, {})
            assert (status, body["error"]["code"]) == expected, (status, body)
            assert sql("""SELECT status,next_round_at=TIMESTAMP '2099-01-01',round_number
                          FROM guild_expeditions""") == [["in_progress", "t", "0"]]
        sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2001-01-01'")
        status, body, _ = s.ask("GET", path, who)
        assert status == 200 and body["expedition"]["status"] == "failed", ("broken run", status, body)

    runs = batch(False, 3)[:3]
    sql(f"""UPDATE guild_expeditions SET theme_id='missing' WHERE id='{runs[0][0]}';
            UPDATE guild_expeditions SET room_definitions='[]' WHERE id='{runs[1][0]}';
            UPDATE guild_expeditions SET room_definitions='[{{}}]' WHERE id='{runs[2][0]}';
            UPDATE players SET is_bot=true WHERE username LIKE 'Ranger%x8';
            INSERT INTO rattle.expedition_fights SELECT expedition_id,player_id,0,4102444800000,'{{}}'
            FROM guild_expedition_members""")
    tick("raid")
    tick("raid")
    for root, _ in runs:
        assert sql(f"""SELECT status,round_number,completed_at IS NOT NULL,next_round_at IS NULL,
                       (SELECT count(*) FROM guild_logs WHERE guild_id=e.guild_id AND event_type='expedition_failed'),
                       (SELECT count(*) FROM rattle.expedition_fights WHERE expedition_id=e.id),
                       (SELECT count(*) FROM guild_expedition_members WHERE expedition_id=e.id)
                       FROM guild_expeditions e WHERE id='{root}'""") == [["failed", "0", "t", "t", "1", "0", "7"]]


def final_room(program):
    path = before_step("conquest", "clear-room-5")["requests"][0]["url"]
    sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2099-01-01';")
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s:
        a, b, _, _ = login(s)
        assert s.ask("GET", "/api/v1/expedition/active", a)[0] == 200
        before = receipts()
        proxy.plan = "after"
        status, result, _ = s.ask("POST", path, a, {})
        assert status == 200 and result["outcome"] == "cleared" and result["tokensAwarded"] == 25, (status, result)
        assert proxy.plan is None and receipts() == before + 1
        status, error, _ = s.ask("POST", path, a, {})
        assert status == 400 and error["error"]["code"] == "NOT_ACTIVE"
        assert sql("SELECT level,xp FROM guilds") == [["1", "225"]]
        assert sql("SELECT count(*) FROM guild_logs WHERE event_type='guild_level_up'") == [["0"]]
        assert sql("SELECT count(*) FROM expedition_cooldowns") == [["2"]]
        assert sql("SELECT count(*) FROM guild_logs WHERE event_type='expedition_completed'") == [["1"]]
        assert sql("""SELECT status,next_round_at IS NULL,jsonb_array_length(expedition_attempt_logs),
                   expedition_attempt_logs->0->>'outcome' FROM guild_expeditions""") == [["completed", "t", "1", "completed"]]
        for who in (a, b):
            assert sql(f"""SELECT m.tokens_earned,p.expedition_tokens FROM guild_expedition_members m
                           JOIN players p ON p.id=m.player_id WHERE p.id='{who}'""") == [["86", "96"]]
    print("  lost completion COMMIT, one terminal log and bonus, exact token, cooldown and guild totals")


def raid_race(program):
    path = before_step("conquest", "clear-room-1")["requests"][0]["url"].removesuffix("/auto-resolve")
    sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2099-01-01';")
    with server(program, WORKERS=5) as s:
        a, b, _, _ = login(s)
        for who in (a, b):
            assert s.ask("GET", path, who)[0] == 200
        # Make a single step nonterminal so a second application is visible in both logs and totals.
        sql("""UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2001-01-01',
               room_definitions=jsonb_set(room_definitions,'{0,mobs,0,hp}','170'::jsonb)""")
        with ThreadPoolExecutor(5) as pool:
            # Start the due read first. Hold the run until both it and a forced action have
            # observed the old room. Either winner must leave exactly one round in the log.
            with held("guild_expeditions"):
                read = pool.submit(s.ask, "GET", path, b)
                waits()
                force = pool.submit(s.ask, "POST", path + "/force-round", a, {})
                waits(2)
            status, result, _ = force.result()
            assert status == 200 and result["roundNumber"] == 1, (status, result)
            views = [read] + [pool.submit(s.ask, "GET", path, who) for who in (a, b, a, b)]
            for view in views:
                status, answer, _ = view.result()
                assert status == 200 and answer["expedition"]["roundNumber"] == 1, (status, answer)
        assert sql("""SELECT current_room,round_number,jsonb_array_length(round_summaries)
                   FROM guild_expeditions""") == [["0", "1", "1"]]
        assert sql("SELECT count(*) FROM guild_expedition_members WHERE template_round=2") == [["2"]]
        status, error, _ = s.ask("POST", path + "/auto-resolve", a, {})
        assert status == 400 and error["error"]["code"] == "ROUND_IN_PROGRESS"
        assert sql("SELECT xp FROM guilds") == [["0"]]
    print("  a force and a competing reader advanced one due round and rejected an auto replay")


def long_room():
    """No two rounds clear this room, so each one leaves its mark."""
    path = before_step("conquest", "clear-room-1")["requests"][0]["url"].removesuffix("/auto-resolve")
    sql("""UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2099-01-01',
           room_definitions=jsonb_set(room_definitions,'{0,mobs,0,hp}','170'::jsonb)""")
    return path


def one_round(order):
    status, result, _ = order.result()
    assert status == 200 and result["roundNumber"] == 1, (status, result)
    assert sql("""SELECT current_room,round_number,jsonb_array_length(round_summaries)
               FROM guild_expeditions""") == [["0", "1", "1"]]


def twice(program):
    """A double click, then two officers. The second order was meant for the room that the first one clears."""
    path = before_step("conquest", "clear-room-1")["requests"][0]["url"]
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s, ThreadPoolExecutor(3) as pool:
        a, b, stranger, _ = login(s)
        warm_visit(s, a, b, stranger, fixed=False)
        sql(f"UPDATE guild_members SET role='officer' WHERE player_id='{b}'")
        for room, second in enumerate((a, b), 1):
            with held("guild_expeditions"):
                orders = [s.arrive(pool, "POST", path, a, {})]
                waits()
                orders += [s.arrive(pool, "POST", path, who, {}) for who in (second, stranger)]
                # The COMMIT of the first order never arrives. Its own repeat is not too late.
                proxy.plan = "before"
            answers = [order.result()[:2] for order in orders]
            assert proxy.plan is None
            codes = [(status, body.get("outcome") or body["error"]["code"]) for status, body in answers]
            assert codes == [(200, "cleared"), (409, "CONCURRENT_MODIFICATION"), (403, "NOT_IN_GUILD")], codes
            assert sql("SELECT current_room,round_number FROM guild_expeditions") == [[str(room), "0"]]
            assert sql("SELECT xp FROM guilds") == [[str(25 * room)]]
        status, result, _ = s.ask("POST", path, b, {})
        assert status == 200 and result["outcome"] == "cleared", (status, result)
    print("  one room for a double click and for two officers despite a lost COMMIT, 409 for the second order, the next one plays")


def behind(program, clock):
    """The clock or the officer's own page plays the due round while his order waits on the board."""
    path = long_room()
    with server(program, WORKERS=4, ONLINE_TRIAL=int(not clock)) as s, ThreadPoolExecutor(2) as pool:
        a, b, _, _ = login(s)
        warm_visit(s, a, fixed=False)
        with held(f"players WHERE id='{b}'"):
            sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2001-01-01'")
            if not clock:
                s.arrive(pool, "GET", path, a)
            waits()
            order = s.arrive(pool, "POST", path + "/force-round", a, {})
        one_round(order)
    print(f"  the round of {'the clock' if clock else 'his own page'} was reported to the order behind it, not repeated")


def during(program):
    """The order arrives while the COMMIT of somebody else's round is on its way."""
    path = long_room()
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s, ThreadPoolExecutor(3) as pool:
        a, b, _, _ = login(s)
        warm_visit(s, a, b, fixed=False)
        sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2001-01-01'")
        proxy.plan = "late"
        page = s.arrive(pool, "GET", path, b)
        waits()
        assert proxy.plan is None
        # Another change of the same officer keeps his order on the board until the COMMIT is there.
        change = s.arrive(pool, "PATCH", path + "/target", a, {"targetMobId": None})
        waits(2)
        order = s.arrive(pool, "POST", path + "/force-round", a, {})
        assert sql("SELECT round_number FROM guild_expeditions") == [["0"]], "the order came too late for this trial"
        one_round(order)
        assert page.result()[0] == change.result()[0] == 200
    print("  a round between its write and its COMMIT counted for the order that came meanwhile")


def beside(program):
    """A change that leaves the round alone overtakes nobody."""
    path = long_room()
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(2) as pool:
        a, _, _, _ = login(s)
        with held("guild_expeditions"):
            change = s.arrive(pool, "PATCH", path + "/target", a, {"targetMobId": None})
            waits()
            order = s.arrive(pool, "POST", path + "/force-round", a, {})
        one_round(order)
        assert change.result()[0] == 200
        status, result, _ = s.ask("POST", path + "/force-round", a, {})
        assert status == 200 and result["roundNumber"] == 2, (status, result)
    print("  an order behind a harmless change and an order after an answer both played")


def refused_first(first):
    """The guild's row stays locked for longer than a statement waits, so nothing of this order is saved."""
    status, body, _ = first.result()
    assert (status, body["error"]["code"]) == (503, "BUSY"), (status, body)


def undone(program, command):
    """The first order clears the room and fails at the reward. For the second one nothing has happened yet."""
    path = before_step("conquest", "clear-room-1")["requests"][0]["url"].removesuffix("/auto-resolve")
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(2) as pool:
        a, b, _, _ = login(s)
        warm_visit(s, a, b, fixed=False)
        sql(f"UPDATE guild_members SET role='officer' WHERE player_id='{b}'")
        with held("guilds"):
            first = s.arrive(pool, "POST", path + "/auto-resolve", a, {})
            waits()
            second = s.arrive(pool, "POST", path + "/" + command, b, {})
            refused_first(first)
        if command == "force-round":
            one_round(second)
        else:
            status, body, _ = second.result()
            assert status == 200 and body["outcome"] == "cleared" and sql("SELECT xp FROM guilds") == [["25"]], (status, body)
    print(f"  {command} played the room that a rolled back order had cleared before it")


def waiting_order(program, command, seen):
    """The officer reads before another transaction publishes the start or the next room."""
    path = before_step("conquest", "clear-room-1")["requests"][0]["url"].removesuffix("/auto-resolve")
    change = "UPDATE guild_expeditions SET status='in_progress'"
    expected = 400, "NOT_ACTIVE"
    if seen == "playing":
        sql("UPDATE guild_expeditions SET round_number=3")
        change = "UPDATE guild_expeditions SET current_room=1,round_number=0"
        expected = (400, "ROUND_IN_PROGRESS") if command == "auto-resolve" else (200, 1)
    elif seen == "missing":
        new = "27000000-0000-4000-8000-000000000001"
        path = "/api/v1/expedition/" + new
        change = f"""INSERT INTO guild_expeditions(id,guild_id,tier,status,total_rooms,room_definitions,launched_by,theme_id)
            SELECT '{new}',guild_id,tier,status,total_rooms,room_definitions,launched_by,theme_id FROM guild_expeditions"""
        expected = 404, "NOT_FOUND"
    else:
        sql("UPDATE guild_expeditions SET status='recruiting'")
    with server(program) as s, ThreadPoolExecutor(1) as pool:
        a, _, _, _ = login(s)
        warm_visit(s, a, fixed=False)
        # Fail the first transaction after the root lock, before checking the officer's order.
        retry = seen == "recruiting" and command == "force-round"
        if retry:
            sql("""CREATE SEQUENCE rattle.attempt_number;
                CREATE FUNCTION rattle.retry_order() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF nextval('rattle.attempt_number')=1 THEN RAISE serialization_failure; END IF;
                    RETURN NEW;
                END $$;
                CREATE TRIGGER retry_order BEFORE INSERT ON rattle.receipts
                    FOR EACH ROW EXECUTE FUNCTION rattle.retry_order()""")
        holder = Session()
        try:
            holder.ask("BEGIN; " + change + ";")
            if seen == "missing":
                # A missing run has no lock. Stop the writer at the next lock instead.
                holder.ask(f"SELECT id FROM players WHERE id='{a}' FOR NO KEY UPDATE;")
            state = "SELECT status,current_room,round_number,wipe_count,next_round_at FROM guild_expeditions ORDER BY id;"
            target = holder.ask(state)
            order = pool.submit(s.ask, "POST", path + "/" + command, a, {})
            waits()
            holder.ask("COMMIT;")
            status, body, _ = order.result()
            if retry:
                assert sql("SELECT last_value FROM rattle.attempt_number") == [["2"]]
            result = body.get("error", {}).get("code") if status != 200 else body.get("currentRoom")
            assert (status, result) == expected, (command, seen, status, result)
            assert holder.ask(state) == target
        finally:
            holder.close()
            if retry:
                sql("""DROP TRIGGER retry_order ON rattle.receipts;
                    DROP FUNCTION rattle.retry_order(); DROP SEQUENCE rattle.attempt_number""")


def snapshot(program):
    path = before_step("conquest", "clear-room-1")["requests"][0]["url"].removesuffix("/auto-resolve")
    sql("""UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2099-01-01',
           room_definitions=jsonb_set(room_definitions,'{0,mobs,0,hp}','170'::jsonb)""")
    with server(program, WORKERS=3) as s:
        a, b, _, _ = login(s)

        def play():
            status, reply, _ = s.ask("POST", path + "/force-round", a, {})
            assert status == 200, (status, reply)
            phases = sql("SELECT (round_summaries->-1->'phases')::text FROM guild_expeditions")
            return json.loads(phases[0][0])

        def score(phases):
            return next(p["attackerHitScore"] for p in phases["playerAttacks"] if p["playerId"] == a)

        initial = score(play())
        assert sql("SELECT count(*) FROM rattle.expedition_fights WHERE room=0") == [["2"]]
        # Equipment changes wait for the next room. The new defensive plan applies immediately.
        sql(f"""UPDATE player_equipment SET item_id=NULL WHERE player_id='{a}';
            UPDATE combat_templates SET is_active=false WHERE player_id='{b}';
            INSERT INTO combat_templates(id,player_id,name,is_active,updated_at) VALUES('trial-plan','{b}','Trial',true,now());
            INSERT INTO combat_template_slots(id,template_id,sort_order,action_id) VALUES('trial-slot','trial-plan',0,'defend');""")
        second = play()
        assert score(second) == initial
        assert any(d["playerId"] == b and d["actionId"] == "defend" for d in second["defences"])
        sql("UPDATE rattle.expedition_fights SET expires_ms=0")
        assert score(play()) < initial
        assert s.ask("POST", path + "/abandon", a, {})[0] == 200
        assert sql("SELECT count(*) FROM rattle.expedition_fights") == [["0"]]
    print("  room stats held across equipment change, plan refreshed, expired snapshot reloaded and abandonment cleaned up")


def periodic(program):
    # No player request drives these two transitions.
    before_step("bossfall", "finish-wolf-1-resolve")
    sql("UPDATE boss_encounters SET current_hp=1,max_hp=1000000,next_round_at=TIMESTAMP '2001-01-01'")
    with server(program, ONLINE_TRIAL=0):
        soon("SELECT count(*) FROM boss_encounters WHERE status='defeated' AND round_number=1", [["1"]])
        assert sql("SELECT count(*) FROM chat_activities WHERE event_type='boss_defeat'") == [["2"]]
    before_step("conquest", "clear-room-1")
    sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2001-01-01'")
    with server(program, ONLINE_TRIAL=0):
        soon("SELECT round_number,jsonb_array_length(round_summaries) FROM guild_expeditions", [["1", "1"]])
    print("  production scheduler resolved boss and raid without player requests")


def tick(kind):
    result = subprocess.run(["./bin/rounds_clock", kind], capture_output=True, text=True, timeout=35)
    assert result.returncode == 0, result.stderr


def refused_renewal(program):
    # The database refuses the renewal of one or the other, or one bank has a value that no bank can have. The other
    # fighter pays once and stays, also after paying in the shared savepoint that was undone.
    for broken, out in ((False, 0), (False, 1), (True, 0)):
        path = before_step("bossfall", "finish-wolf-1-resolve")["requests"][0]["url"]
        sql("""UPDATE boss_encounters SET current_hp=max_hp,next_round_at=TIMESTAMP '2099-01-01';
               UPDATE boss_participants SET current_hp=500,auto_sign_up=true""")
        with tempfile.TemporaryFile("w+") as log, server(program, log=log) as s:
            pair = login(s)[:2]
            a, b = pair[out], pair[1 - out]
            for who in pair:
                put(who, 1000)
                assert s.ask("GET", path, who)[0] == 200
            refusal = nullcontext() if broken else refuse_insert("boss_participants", f"NEW.round_number=2 AND NEW.player_id='{a}'")
            with refusal:
                if broken:
                    sql(f"UPDATE turn_banks SET regen_progress=100 WHERE player_id='{a}'")
                sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01'")
                status, answer, _ = s.ask("GET", path, b)
                assert status == 200 and answer["encounter"]["roundNumber"] == 1, (status, answer)
            assert sql("SELECT player_id FROM boss_participants WHERE round_number=2") == [[b]]
            assert turns(a) == 1000 and 800 <= turns(b) <= 805
            assert sql("SELECT count(*) FROM player_boss_rotations WHERE rounds_revealed=1") == [["2"]]
            log.seek(0)
            assert log.read().count("optional step refused P0001 ") == (0 if broken else 2)


def clocks(program):
    path = before_step("bossfall", "finish-wolf-1-resolve")["requests"][0]["url"]
    sql("""UPDATE boss_encounters SET current_hp=max_hp,next_round_at=TIMESTAMP '2099-01-01';
        UPDATE boss_participants SET current_hp=500,auto_sign_up=true;""")
    with server(program, WORKERS=4) as s:
        a, b, c, _ = login(s)
        sql(f"UPDATE players SET current_zone_id=(SELECT current_zone_id FROM players WHERE id='{a}') WHERE id='{c}'")
        for who in (a, b, c):
            put(who, 0 if who == b else 1000)
            assert s.ask("GET", path, who)[0] == 200
        before = receipts()
        tick("boss")
        assert receipts() == before
        sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01'")
        with ThreadPoolExecutor(2) as pool:
            # Clock owns the encounter and waits at the player. Signup must wait behind it.
            with held(f"players WHERE id='{a}'"):
                clock = pool.submit(tick, "boss")
                waits()
                signup = pool.submit(s.ask, "POST", path + "/signup", c, {})
                waits(2)
            clock.result()
            status, result, _ = signup.result()
            assert status == 200 and result["participant"]["roundNumber"] == 2, (status, result)
        tick("boss")
        assert receipts() == before + 2
        assert sql("SELECT round_number,jsonb_array_length(round_summaries) FROM boss_encounters") == [["1", "1"]]
        assert sql("SELECT player_id FROM boss_participants WHERE round_number=2 ORDER BY player_id") == [[p] for p in sorted([a, c])]
        assert 1600 <= turns(a) + turns(c) <= 1610 and turns(b) < 10
        # A malformed request has no target. The clock must still see the due turn.
        sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01'")
        status, _, _ = s.ask("GET", "/api/v1/boss/bad-id", c)
        assert status == 400 and sql("SELECT round_number FROM boss_encounters") == [["1"]]
        assert receipts() == before + 2
        tick("boss")
        assert sql("SELECT round_number FROM boss_encounters") == [["2"]]
        assert receipts() == before + 3
        sql("""DELETE FROM boss_participants WHERE round_number=3;
               UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01'""")
        tick("boss")
        assert receipts() == before + 3
    before_step("conquest", "clear-room-1")
    sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2001-01-01'")
    tick("raid")
    tick("raid")
    assert sql("SELECT round_number,jsonb_array_length(round_summaries) FROM guild_expeditions") == [["1", "1"]]
    before_step("conquest", "start-expedition")
    sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2001-01-01'")
    tick("raid")
    tick("raid")
    assert sql("SELECT status,next_round_at IS NULL FROM guild_expeditions") == [["failed", "t"]]
    assert sql("SELECT count(*) FROM guild_logs WHERE event_type='expedition_failed'") == [["1"]]
    sql("DELETE FROM rattle.cooldowns WHERE subject IN ('events:scheduler','events:boss')")
    tick("spawn")
    count = sql("SELECT count(*) FROM world_events")
    assert int(count[0][0]) > 0
    tick("spawn")
    assert sql("SELECT count(*) FROM world_events") == count
    print("  clock and signup serialized, insufficient auto skipped, refusal isolated, one raid step, timeout and spawn throttle")


def boss_race(program):
    users = recording("players")["users"]
    spawn = recording("bossfall")["steps"][0]["requests"][0]["body"]
    expedition_fixture()
    a, b, c, admin_id = (users[key]["id"] for key in "abcd")
    second = "76b1facd-01bd-481c-af43-8eee68765ac9"
    sql(f"""INSERT INTO guilds(id,name,tag,leader_id) VALUES('{second}','River Watch','RIV','{c}');
            INSERT INTO guild_members(guild_id,player_id,role) VALUES('{second}','{c}','leader');""")
    for player in (a, b, c, admin_id):
        # No passive regeneration before the first debit, even on a slow server start.
        put(player, 10000, last="TIMESTAMP '2099-01-01'")
        sql(f"UPDATE players SET current_zone_id='{spawn['zoneId']}' WHERE id='{player}';")
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=6) as s:
        login(s, users)
        status, body, _ = s.ask("POST", "/api/v1/admin/boss/spawn", admin_id, spawn)
        assert status == 200, (status, body)
        encounter = body["encounter"]["id"]
        path = "/api/v1/boss/" + encounter

        def join(who, auto=False):
            status, answer, _ = s.ask("POST", path + "/signup", who, {"autoSignUp": auto})
            assert status == 200, (status, answer)
            return answer["participant"]["roundNumber"]

        with ThreadPoolExecutor(5) as pool:
            assert list(pool.map(join, [a, b, a, b])) == [1, 1, 1, 1]
            assert turns(a) == turns(b) == 9800
            assert join(a, True) == join(c) == 1
            assert s.ask("GET", path, admin_id)[0] == 200
            assert sql("SELECT xp FROM guilds") == [["0"], ["0"]]
            sql(f"""UPDATE boss_encounters SET next_round_at=now() AT TIME ZONE 'UTC' - interval '10 seconds'
                WHERE id='{encounter}';""")
            proxy.plan = "after"
            viewers = [pool.submit(s.ask, "GET", path, who) for who in (a, b, c)]
            registration = pool.submit(join, admin_id)
            assert registration.result() == 2
            assert all(result.result()[0] == 200 for result in viewers)
            assert proxy.plan is None
        assert sql("SELECT xp FROM guilds") == [["10"], ["10"]]
        assert sql(f"""SELECT round_number,count(*),sum(turns_committed) FROM boss_participants
            WHERE encounter_id='{encounter}' GROUP BY round_number ORDER BY round_number;""") == [["1","3","600"],["2","2","400"]]
        assert sql(f"SELECT round_number FROM boss_encounters WHERE id='{encounter}';") == [["1"]]
        # Fill the remaining positions directly so the next two signups exercise the boundary.
        sql(f"""INSERT INTO accounts(id,email,password_hash) SELECT 'trial-boss-'||n,'trial-'||n||'@bot.local','bot-no-login'
              FROM generate_series(1,61) n;
            INSERT INTO players(id,account_id,username,is_bot)
              SELECT 'trial-boss-'||n,'trial-boss-'||n,'Raider'||n,true FROM generate_series(1,61) n;
            INSERT INTO turn_banks(player_id,current_turns,last_regen_at)
              SELECT 'trial-boss-'||n,1000,now() AT TIME ZONE 'UTC' FROM generate_series(1,61) n;
            INSERT INTO boss_participants(id,encounter_id,player_id,round_number,turns_committed,current_hp)
              SELECT gen_random_uuid()::text,'{encounter}','trial-boss-'||n,2,200,100 FROM generate_series(1,61) n;""")
        assert join(b) == 2
        before = turns(c)
        status, body, _ = s.ask("POST", path + "/signup", c, {})
        assert status == 409 and body["error"]["code"] == "ROUND_FULL", (status, body)
        assert turns(c) == before
        before = turns(a)
        assert join(a) == 2
        assert turns(a) == before
        assert sql(f"""SELECT auto_sign_up FROM boss_participants WHERE player_id='{a}'
                      AND encounter_id='{encounter}' AND round_number=2""") == [["f"]]
        assert sql(f"SELECT count(*) FROM boss_participants WHERE encounter_id='{encounter}' AND round_number=2;") == [["64"]]
    print("  duplicate signups, competing due requests, 10 XP per guild once, one auto signup, round capacity enforced")


def signup_path():
    """The boss still stands, and one round has been played."""
    return before_step("bossfall", "finish-wolf-1-resolve")["requests"][0]["url"] + "/signup"


def places(who):
    return sql(f"SELECT round_number FROM boss_participants WHERE player_id='{who}' ORDER BY round_number")


def signup_twice(program):
    """The deadline of the round passes between a signup and its double click. A third one comes while the second plays."""
    path = signup_path()
    sql("""UPDATE boss_encounters SET current_hp=max_hp,next_round_at=TIMESTAMP '2099-01-01';
        UPDATE boss_participants SET current_hp=500,auto_sign_up=false;
        CREATE FUNCTION rattle.deadline() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01';
            RETURN NULL;
        END $$;
        CREATE TRIGGER deadline AFTER INSERT OR UPDATE OF auto_sign_up ON boss_participants
            FOR EACH ROW EXECUTE FUNCTION rattle.deadline();
        CREATE TABLE rattle.gate(id integer);
        INSERT INTO rattle.gate VALUES(1);
        CREATE FUNCTION rattle.play() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM 1 FROM rattle.gate FOR UPDATE;
            RETURN NEW;
        END $$;
        CREATE TRIGGER play BEFORE UPDATE OF round_number ON boss_encounters FOR EACH ROW EXECUTE FUNCTION rattle.play()""")
    try:
        with server(program, WORKERS=4) as s, ThreadPoolExecutor(3) as pool:
            a, _, c, _ = login(s)
            sql(f"UPDATE players SET current_zone_id=(SELECT current_zone_id FROM players WHERE id='{a}') WHERE id='{c}'")
            put(c, 1000, last="TIMESTAMP '2099-01-01'")
            with held("rattle.gate"):
                with held("boss_encounters"):
                    orders = [s.arrive(pool, "POST", path, c, {})]
                    waits()
                    orders.append(s.arrive(pool, "POST", path, c, {}))
                orders[0].result()
                # The second one plays the round first.
                waits()
                assert turns(c) == 800 and not orders[1].done(), turns(c)
                orders.append(s.arrive(pool, "POST", path, c, {}))
            answers = [order.result()[:2] for order in orders]
            assert all(status == 200 for status, _ in answers), answers
            assert [body["participant"]["roundNumber"] for _, body in answers] == [1, 1, 2], answers
            assert sql("SELECT round_number,jsonb_array_length(round_summaries) FROM boss_encounters") == [["1", "1"]]
            assert turns(c) == 600, turns(c)
            # The place in the second round is paid for. Another double click only changes its renewal.
            sql("""UPDATE boss_encounters SET current_hp=max_hp,next_round_at=TIMESTAMP '2099-01-01';
                UPDATE boss_participants SET current_hp=500""")
            with held("boss_encounters"):
                orders = [s.arrive(pool, "POST", path, c, {})]
                waits()
                orders.append(s.arrive(pool, "POST", path, c, {}))
            answers = [order.result()[:2] for order in orders]
            assert [(status, body["participant"]["roundNumber"]) for status, body in answers] == [(200, 2)] * 2, answers
            assert sql("SELECT round_number FROM boss_encounters") == [["2"]] and turns(c) == 600, turns(c)
    finally:
        sql("""DROP TRIGGER play ON boss_encounters; DROP TRIGGER deadline ON boss_participants;
            DROP FUNCTION rattle.play(), rattle.deadline(); DROP TABLE rattle.gate""")
    print("  a double click across the deadline paid for one round, or nothing for a paid place, a third one meanwhile for the next one")


def signup_undone(program):
    """Somebody who has fought in the last round signs up twice, and the first order fails at the guild's row."""
    path = signup_path()
    who = sql("SELECT player_id FROM boss_participants ORDER BY player_id")[0][0]
    sql(f"""UPDATE boss_encounters SET current_hp=max_hp,round_number=1,next_round_at=TIMESTAMP '2099-01-01';
        DELETE FROM guild_members WHERE player_id='{who}';
        INSERT INTO guilds(id,name,tag,leader_id) VALUES('signup','Signup','SIGN','{who}');
        INSERT INTO guild_members(guild_id,player_id,role) VALUES('signup','{who}','leader')""")
    put(who, 1000, last="TIMESTAMP '2099-01-01'")
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(2) as pool:
        login(s)
        warm_visit(s, who, fixed=False)
        with held("guilds"):
            first = s.arrive(pool, "POST", path, who, {})
            waits()
            second = s.arrive(pool, "POST", path, who, {})
            refused_first(first)
            assert turns(who) == 1000, turns(who)
        status, body, _ = second.result()
        assert status == 200 and body["participant"]["roundNumber"] == 2, (status, body)
        assert turns(who) == 800 and places(who) == [["1"], ["2"]], (turns(who), places(who))
    print("  a signup behind a rolled back one paid once and got the next round")


def signup_kicked(program):
    """A signup plays the round of two other members, and the guild gets its points through one of them. This one leaves the
    guild while the signup waits, first for its own place and then for the guild. PocketRealm's server takes only the guild
    for that. Our own takes the player too, so it would wait for the signup."""
    path = signup_path()
    fighters = [who for who, in sql("SELECT player_id FROM boss_participants WHERE round_number=1 ORDER BY player_id COLLATE \"C\" LIMIT 2")]
    with (server(program, WORKERS=4) as s, ThreadPoolExecutor(1) as pool,
          closing(Session()) as clock, closing(Session()) as other):
        who = next(one for one in login(s) if one not in fighters)
        everyone = ids([who, *fighters])
        sql(f"""UPDATE players SET current_zone_id=(SELECT current_zone_id FROM players WHERE id='{fighters[0]}') WHERE id='{who}';
            DELETE FROM guild_members WHERE player_id IN ({everyone})""")
        warm_visit(s, who, *fighters, fixed=False)
        pid, = other.ask("SELECT pg_backend_pid();")
        place = json.dumps({"id": "place", "player_id": who, "round_number": 3})
        for wait in (f"""INSERT INTO boss_participants SELECT (jsonb_populate_record(p,'{place}')).* FROM boss_participants p
                         WHERE round_number=1 LIMIT 1""", "SELECT 1 FROM guilds WHERE id='kicked' FOR NO KEY UPDATE"):
            sql(f"""UPDATE boss_encounters SET current_hp=max_hp,round_number=1,next_round_at=TIMESTAMP '2099-01-01';
                DELETE FROM boss_participants WHERE round_number>1; DELETE FROM guilds WHERE id='kicked';
                INSERT INTO guilds(id,name,tag,leader_id) VALUES('kicked','Kicked','KICK','{who}');
                INSERT INTO guild_members(guild_id,player_id,role) SELECT 'kicked',id,'member' FROM players WHERE id IN ({everyone})""")
            for one in (who, *fighters):
                put(one, 1000, last="TIMESTAMP '2099-01-01'")
            for one in fighters:
                status, body, _ = s.ask("POST", path, one, {})
                assert status == 200 and body["participant"]["roundNumber"] == 2, (status, body)
            clock.ask("BEGIN; UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01';")
            order = s.arrive(pool, "POST", path, who, {})
            waits()
            other.ask(f"BEGIN; {wait};")
            clock.ask("COMMIT;")
            soon(f"SELECT count(*) FROM pg_stat_activity WHERE {int(pid)}=ANY(pg_blocking_pids(pid))", [["1"]])
            sql(f"DELETE FROM guild_members WHERE player_id='{fighters[0]}'")
            other.ask("ROLLBACK;")
            status, body, _ = order.result()
            assert status == 200 and body["participant"]["roundNumber"] == 3, (status, body)
            points = sql("SELECT xp FROM guilds WHERE id='kicked'")
            assert points == [["10"]], ("points", points)
    print("  a fighter left the guild while a signup waited for its place or for the guild, and another one earned the points")


def signup_lost(program):
    """Nobody hears how the COMMIT of a signup ended. The second click pays only if the first one has no place."""
    path = signup_path()
    sql("UPDATE boss_encounters SET current_hp=max_hp,round_number=1,next_round_at=TIMESTAMP '2099-01-01'")
    fighters = [who for who, in sql("SELECT player_id FROM boss_participants WHERE round_number=1 ORDER BY player_id LIMIT 2")]
    with ExitStack() as stack:
        pool = stack.enter_context(ThreadPoolExecutor(4))
        servers = []
        for _ in fighters:
            proxy = Proxy()
            s = stack.enter_context(server(program, proxy.url, WORKERS=2))
            others = [who for who in login(s) if who not in fighters][:2]
            warm_visit(s, *fighters, *others, fixed=False)
            # Both workers get a connection now. Later nobody does.
            with held(f"players WHERE id IN ({ids(others)})"):
                spends = [s.arrive(pool, "POST", "/api/v1/turns/spend", who, {"amount": 1}) for who in others]
                waits(2)
            assert all(spend.result()[0] == 200 for spend in spends)
            servers.append((s, proxy))
        for who in fighters:
            put(who, 1000, last="TIMESTAMP '2099-01-01'")
        clicks = []
        for who, plan, (s, proxy) in zip(fighters, ("saved", "unsaved"), servers, strict=True):
            proxy.plan = plan
            clicks.append(s.arrive(pool, "POST", path, who, {}))
        # The first click asks for fifteen seconds, the second one waits for at most eight.
        time.sleep(9)
        saved, unsaved = [(turns(who), places(who)) for who in fighters]
        assert saved == (800, [["1"], ["2"]]) and unsaved == (1000, [["1"]]), (saved, unsaved)
        again = [s.arrive(pool, "POST", path, who, {}) for who, (s, _) in zip(fighters, servers, strict=True)]
        assert not any(first.done() for first in clicks)
        for who, first, second in zip(fighters, clicks, again, strict=True):
            status, body, seconds = first.result()
            assert (status, body["error"]["code"]) == (500, "RESULT_UNKNOWN") and seconds > 14, (status, body, seconds)
            status, body, _ = second.result()
            assert status == 200 and body["participant"]["roundNumber"] == 2, (status, body)
            assert turns(who) == 800 and places(who) == [["1"], ["2"]], (turns(who), places(who))
    print("  a signup behind one with an unknown end, saved or not, left one place for one price")


def expedition_status(program):
    path = long_room()
    with server(program) as s:
        who = login(s)[0]
        for saved in ("", "unknown", "failed", "completed", "recruiting", "in_progress"):
            sql(f"UPDATE guild_expeditions SET status='{saved}'")
            status, body, _ = s.ask("GET", path, who)
            expected = "failed" if saved in ("", "unknown") else saved
            assert status == 200 and body["expedition"]["status"] == expected, ("saved status", status, body)
            assert sql("SELECT status,round_number FROM guild_expeditions") == [[saved, "0"]]


def history(program):
    before_step("conquest", "completed-history")
    # A projection that reads a log fails. The summary never needs that column.
    with server(program) as s:
        sql("""INSERT INTO guild_expeditions(id,guild_id,tier,status,total_rooms,room_definitions,started_at,completed_at,launched_by)
           SELECT gen_random_uuid()::text,guild_id,tier,'failed',total_rooms,room_definitions,started_at,
                  completed_at - n * interval '1 day',launched_by FROM guild_expeditions CROSS JOIN generate_series(1,53) n;
           ALTER TABLE guild_expeditions RENAME TO history_runs;
           CREATE VIEW guild_expeditions AS SELECT id,guild_id,tier,status,current_room,total_rooms,room_definitions,
               room_start_snapshot,round_number,round_summaries,next_round_at,started_at,completed_at,launched_by,
               to_jsonb(1 / (tier-tier)) AS expedition_attempt_logs,wipe_count,theme_id FROM history_runs;""")
        try:
            who = login(s)[0]
            for page in (2, 6, 7, 2**32, 10**15):
                for kind, total, pages in (("boss", 0, 1), ("expedition", 54, 6)):
                    status, answer, _ = s.ask("GET", f"/api/v1/{kind}/history?page={page}&pageSize=10", who)
                    assert status == 200, (status, answer)
                    assert answer["pagination"] == dict(page=page, pageSize=10, total=total, totalPages=pages,
                                                        hasNext=page < pages, hasPrevious=True), (kind, answer)
                expected = sql(f"SELECT id FROM history_runs ORDER BY completed_at DESC LIMIT 10 OFFSET {(page-1)*10}")
                assert [[r["id"]] for r in answer["expeditions"]] == expected
        finally:
            sql("DROP VIEW guild_expeditions; ALTER TABLE history_runs RENAME TO guild_expeditions;")
    print("  history middle, partial and empty pages, exact count, no attempt logs loaded")


def timers(program):
    before_step("conquest", "clear-room-1")
    with server(program) as s:
        who = login(s)[3]
        sql(f"UPDATE accounts SET role='admin' WHERE id=(SELECT account_id FROM players WHERE id='{who}')")
        status, body, _ = s.ask("GET", "/api/v1/admin/scheduler-status", who)
        assert status == 200 and body["pendingGuildExpeditions"] == 1, (status, body)
        assert body["pendingTimers"] == body["pendingEnumeratedFromDb"] == 1 and not body["hasDrift"], body
    print("  real pending expedition reported without timer drift")


def roster(_program):
    """The worker example also needs actual rows for its three game roots."""
    launch = recording("conquest")["steps"][0]
    spawn = recording("bossfall")["steps"][0]
    rows.load(rows.tables(), launch["setup"] + launch["rows"] + spawn["rows"])
    sql("""UPDATE boss_encounters SET id='boss';
           UPDATE guild_expeditions SET id='run';
           INSERT INTO roulette_rounds(id,started_at) VALUES ('wheel',now());""")
    roots = [("boss_encounters", "boss"), ("guild_expeditions", "run"), ("roulette_rounds", "wheel")]
    holder = Session()
    try:
        holder.ask("BEGIN; SELECT pg_advisory_xact_lock(88::bigint);")
        with ThreadPoolExecutor(1) as pool:
            job = pool.submit(example, "roster", 1)
            try:
                waits()
                for table, key in roots:
                    query = f"SELECT id FROM {table} WHERE id='{key}'"
                    assert sql(query) == [[key]], table
                    assert not sql(query + " FOR NO KEY UPDATE SKIP LOCKED"), table
            finally:
                holder.ask("ROLLBACK;")
            assert job.result()[1] == "answer 200 roster"
    finally:
        holder.close()


def batch(boss, count):
    """Independent guilds of eight. Keep one real recorded room or boss as the template."""
    if boss:
        before_step("bossfall", "finish-wolf-1-resolve")
    else:
        before_step("conquest", "clear-room-1")
    common = f"""
        CREATE TEMP TABLE teams AS SELECT n,gen_random_uuid()::text AS guild,gen_random_uuid()::text AS root,
            gen_random_uuid()::text AS event FROM generate_series(1,{count}) n;
        CREATE TEMP TABLE actors AS SELECT teams.*,i,gen_random_uuid()::text AS who FROM teams CROSS JOIN generate_series(1,8) i;
        INSERT INTO accounts(id,email,password_hash) SELECT who,who||'@trial.local','no-login' FROM actors;
        INSERT INTO players(id,account_id,username) SELECT who,who,'Ranger'||n||'x'||i FROM actors;
        INSERT INTO turn_banks(player_id,current_turns,last_regen_at) SELECT who,1000,now() AT TIME ZONE 'UTC' FROM actors;
        INSERT INTO guilds(id,name,tag,leader_id) SELECT guild,'Camp '||n,'C'||lpad(n::text,2,'0'),who FROM actors WHERE i=1;
        INSERT INTO guild_members(guild_id,player_id,role) SELECT guild,who,CASE WHEN i=1 THEN 'leader' ELSE 'member' END FROM actors;
    """
    if boss:
        setup = """
            UPDATE boss_encounters SET next_round_at=TIMESTAMP '2099-01-01';
            INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,created_by)
                SELECT event,type,zone_id,title,description,effect_type,effect_value,created_by FROM teams CROSS JOIN world_events;
            INSERT INTO boss_encounters(id,event_id,mob_template_id,current_hp,max_hp,base_hp,next_round_at,status)
                SELECT root,event,mob_template_id,max_hp,max_hp,base_hp,TIMESTAMP '2001-01-01','in_progress'
                FROM teams CROSS JOIN boss_encounters;
            INSERT INTO boss_participants(id,encounter_id,player_id,round_number,turns_committed,current_hp,current_stamina,current_mana)
                SELECT gen_random_uuid()::text,root,who,1,200,100,100,100 FROM actors;
        """
    else:
        setup = """
            UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2099-01-01';
            INSERT INTO guild_expeditions(id,guild_id,tier,status,total_rooms,room_definitions,launched_by,theme_id,next_round_at)
                SELECT root,guild,tier,'in_progress',total_rooms,jsonb_set(room_definitions,'{0,mobs,0,hp}','170'),
                    who,theme_id,TIMESTAMP '2001-01-01' FROM actors CROSS JOIN guild_expeditions WHERE i=1;
            INSERT INTO guild_expedition_members(id,expedition_id,player_id,current_hp,current_stamina,current_mana,max_hp,max_stamina,max_mana)
                SELECT gen_random_uuid()::text,root,who,100,100,100,100,100,100 FROM actors;
        """
    return sql(common + setup + "SELECT root,who FROM actors ORDER BY i,n")


def page(s, boss, pair, active=False, played=1):
    root, who = pair
    s.tokens[who] = token(who, accountId=who)
    path = "/api/v1/" + ("boss/" if boss else "expedition/") + ("active" if active else root)
    # One address per simulated player, as in the storm trial.
    status, body, elapsed = s.ask("GET", path, who, headers={"x-forwarded-for": "192.0.2." + str(int(who[:8], 16) % 250 + 1)})
    assert status == 200, (status, body)
    view = body["encounter" if boss else "expedition"]
    assert view["id"] == root and view["roundNumber"] == played, (root, view["id"], view["roundNumber"])
    return elapsed


def broken_pair(boss):
    bad, good = batch(boss, 2)[:2]
    if boss:
        sql(f"""UPDATE boss_encounters SET mob_template_id=(SELECT id FROM mob_templates WHERE name NOT IN
                ('Alpha Wolf','Ancient Spirit') LIMIT 1) WHERE id='{bad[0]}'""")
    else:
        # A bad round number remains a worker failure. A missing theme now ends the run.
        sql(f"UPDATE guild_expeditions SET round_number=-1 WHERE id='{bad[0]}'")
    return bad, good


def takeover(_program):
    """The offline check identifies all three kinds of incompatible imported fight."""
    from hosted import PLAIN, command

    bad = batch(True, 9)[0][0]
    sql(f"""UPDATE boss_encounters SET mob_template_id=(SELECT id FROM mob_templates WHERE name NOT IN
                ('Alpha Wolf','Ancient Spirit') LIMIT 1) WHERE id='{bad}';
            UPDATE boss_participants SET encounter_id='{bad}' WHERE player_id IN
                (SELECT id FROM players WHERE username LIKE 'Ranger%');
            INSERT INTO guild_expeditions(id,guild_id,tier,total_rooms,room_definitions,launched_by)
                SELECT 'no-theme',id,1,1,'[{{}}]',leader_id FROM guilds LIMIT 1;""")
    result = command("check", DATABASE_URL=PLAIN, ALLOW_INSECURE_DATABASE="1")
    assert result.returncode == 1, result.returncode
    for issue in (f'boss_encounters.mob_template_id "{bad}"', f'boss_participants.count "{bad}/1"',
                  'guild_expeditions.theme_id "no-theme"'):
        assert issue in result.stdout.splitlines(), issue


def isolated(program, boss):
    bad, good = broken_pair(boss)
    table = "boss_encounters" if boss else "guild_expeditions"
    with server(program) as s:
        page(s, boss, good, not boss)
        assert sql(f"SELECT round_number FROM {table} WHERE id='{bad[0]}'") == [["0" if boss else "-1"]]
        if boss:
            for path in ("/api/v1/events", "/api/v1/boss/active"):
                assert s.ask("GET", path, good[1])[0] == 200
    if boss:
        sql(f"""INSERT INTO boss_participants(id,encounter_id,player_id,round_number,turns_committed,current_hp)
                SELECT gen_random_uuid()::text,encounter_id,player_id,2,200,100 FROM boss_participants
                WHERE encounter_id='{good[0]}' AND round_number=1""")
    sql(f"UPDATE {table} SET next_round_at=TIMESTAMP '2001-01-01' WHERE id='{good[0]}'")
    kind = "boss" if boss else "raid"
    run = subprocess.run(["./bin/rounds_clock", kind, "repeat"], capture_output=True, text=True, timeout=35)
    assert run.returncode == 0, run.stderr
    assert sql(f"SELECT round_number FROM {table} WHERE id='{good[0]}'") == [["2"]]
    assert sum(bad[0] in line for line in run.stderr.splitlines()) == 1, run.stderr
    # The application must also dispatch both IDs without any player request.
    bad, good = broken_pair(boss)
    with tempfile.TemporaryFile(mode="w+") as log:
        with server(program, ONLINE_TRIAL=0, log=log):
            # At least one more scan, and both within the five seconds before the next try.
            soon(f"SELECT round_number FROM {table} WHERE id='{good[0]}'", [["1"]], 3)
            time.sleep(1.2)
        log.seek(0)
        assert sum(bad[0] in line for line in log) == 1
    print(f"  {kind} corrupt peer isolated from page and both clocks, one logged failure across repeated scans")


def locked(program, boss):
    busy, free = batch(boss, 2)[:2]
    table = "boss_encounters" if boss else "guild_expeditions"
    with held(f"{table} WHERE id='{busy[0]}'"):
        tick("boss" if boss else "raid")
        assert sql(f"SELECT round_number FROM {table} WHERE id='{free[0]}'") == [["1"]]
        assert sql(f"SELECT round_number FROM {table} WHERE id='{busy[0]}'") == [["0"]]
    tick("boss" if boss else "raid")
    assert sql(f"SELECT count(*) FROM {table} WHERE round_number=1") == [["2"]]
    print(f"  {table} busy row skipped, free peer played, both complete after release")


def kept(program):
    """Somebody else keeps due rounds for longer than a page waits. It shows what is saved, and catches up later."""
    # The round has already been written when it comes to the guilds.
    for boss, table in ((True, "guilds"), (True, "boss_encounters"), (False, "guild_expeditions")):
        pair, other = batch(boss, 1)[:2]
        with server(program, WORKERS=4) as s, ThreadPoolExecutor(2) as pool:
            with held(table):
                shown = [pool.submit(page, s, boss, pair, not boss, 0)]
                # Pages of one boss wait for each other.
                if not boss:
                    shown.append(pool.submit(page, s, boss, other, False, 0))
                assert all(2.9 < one.result() < 8 for one in shown), [one.result() for one in shown]
            page(s, boss, pair, not boss)
            if table != "boss_encounters":
                continue
            # The list closes the fight of an event that has ended.
            state = f"""SELECT e.status,b.status FROM world_events e JOIN boss_encounters b ON b.event_id=e.id
                WHERE b.id='{pair[0]}'"""
            before = sql(state)
            sql(f"""DELETE FROM rattle.cooldowns WHERE subject='events:scheduler';
                UPDATE world_events SET expires_at=TIMESTAMP '2001-01-01'
                WHERE id=(SELECT event_id FROM boss_encounters WHERE id='{pair[0]}')""")
            with held(table):
                status, body, elapsed = s.ask("GET", "/api/v1/events", pair[1])
                assert status == 200 and "events" in body and 2.9 < elapsed < 8, (status, body, elapsed)
                assert sql(state) == before, before
            assert s.ask("GET", "/api/v1/events", pair[1])[0] == 200
            assert sql(state) == [["expired", "expired"]], sql(state)
    print("  pages of a boss, an expedition and the events answered while somebody else kept their rows, and caught up later")


def backlog(program, boss):
    actors = batch(boss, 25)
    assert len(actors) == 200
    table = "boss_encounters" if boss else "guild_expeditions"
    with server(program, WORKERS=12) as s, ThreadPoolExecutor(96) as pool:
        clock = pool.submit(tick, "boss" if boss else "raid")
        times = list(pool.map(lambda pair: page(s, boss, pair), actors))
        clock.result()
        assert max(times) <= 3, max(times)
    # xmin distinguishes a separate committed transaction for every root.
    commits = sql(f"""SELECT count(*),count(DISTINCT xmin::text) FROM {table} WHERE round_number=1
                      AND jsonb_array_length(round_summaries)=1""")
    assert commits == [["25", "25"]], commits
    if boss:
        assert sql("SELECT count(*) FROM guilds WHERE xp=10") == [["25"]]
    else:
        assert sql("SELECT count(*) FROM guild_expedition_members WHERE template_round=2") == [["200"]]
    print(f"  {table} 25 transactions, 200 players, 200 pages, slowest {max(times):.3f}s")


def champion(program):
    rows.load(rows.tables())
    expired, future, permanent = (r[0] for r in sql("SELECT id FROM accounts ORDER BY id LIMIT 3"))
    sql(f"""UPDATE accounts SET is_premium=true,premium_expires_at=CASE id
            WHEN '{expired}' THEN TIMESTAMP '2001-01-01' WHEN '{future}' THEN TIMESTAMP '2099-01-01' END
            WHERE id IN ('{expired}','{future}','{permanent}')""")
    with server(program, ONLINE_TRIAL=0):
        soon(f"SELECT is_premium FROM accounts WHERE id='{expired}'", [["f"]])
        assert sql(f"SELECT count(*) FROM accounts WHERE id IN ('{future}','{permanent}') AND is_premium") == [["2"]]
        # A fresh process must sweep again even with an existing deadline.
        sql(f"UPDATE accounts SET is_premium=true WHERE id='{expired}'")
    with server(program, ONLINE_TRIAL=0):
        soon(f"SELECT is_premium FROM accounts WHERE id='{expired}'", [["f"]])
        assert sql(f"SELECT count(*) FROM accounts WHERE id IN ('{future}','{permanent}') AND is_premium") == [["2"]]
    sql(f"""UPDATE accounts SET premium_expires_at=now() AT TIME ZONE 'UTC'+interval '30 minutes',is_premium=true
            WHERE id='{expired}'""")
    tick("hour")
    assert sql(f"SELECT is_premium FROM accounts WHERE id='{expired}'") == [["f"]]
    assert sql(f"SELECT count(*) FROM accounts WHERE id IN ('{future}','{permanent}') AND is_premium") == [["2"]]
    sql("DELETE FROM rattle.cooldowns WHERE subject IN ('accounts:premium','events:scheduler','events:boss')")
    print("  boot, restart and the exact hourly boundary cleared only expired Champion time")


def event_failure(program):
    rows.load(rows.tables())
    sql("""DELETE FROM rattle.cooldowns WHERE subject='events:scheduler';
           ALTER TABLE rattle.cooldowns ADD CONSTRAINT reject_tick CHECK (subject <> 'events:scheduler');""")
    try:
        with server(program) as s:
            who = login(s)[0]
            status, body, _ = s.ask("GET", "/api/v1/events", who)
            assert status == 200 and "events" in body, (status, body)
            assert sql("SELECT count(*) FROM rattle.cooldowns WHERE subject='events:scheduler'") == [["0"]]
    finally:
        sql("ALTER TABLE rattle.cooldowns DROP CONSTRAINT reject_tick")
    print("  failed event catch-up rolled back, page answered")


TESTS = {
    "solo_round": solo_round, "standalone": standalone,
    "aside": aside,
    "refused_fall": lambda p: boss_fall(p, True), "refused_event": refused_event,
    "refused_renewal": refused_renewal,
    "boss_columns": boss_columns, "boss_carry": boss_carry,
    "excess_wipes": excess_wipes,
    "broken_run": broken_run,
    "expedition_status": expedition_status,
    "roster": roster,
    "takeover": takeover,
    "reset_locks": reset_locks,
    "twice": twice, "behind_clock": lambda p: behind(p, True), "behind_page": lambda p: behind(p, False),
    "during": during, "beside": beside, "signup_twice": signup_twice, "signup_undone": signup_undone,
    "signup_lost": signup_lost, "signup_kicked": signup_kicked,
    "undone_auto": lambda p: undone(p, "auto-resolve"), "undone_force": lambda p: undone(p, "force-round"),
    "waiting_auto": lambda p: waiting_order(p, "auto-resolve", "playing"),
    "waiting_force": lambda p: waiting_order(p, "force-round", "playing"),
    "starting_auto": lambda p: waiting_order(p, "auto-resolve", "recruiting"),
    "starting_force": lambda p: waiting_order(p, "force-round", "recruiting"),
    "missing_auto": lambda p: waiting_order(p, "auto-resolve", "missing"),
    "active_order": active_order, "event_failure": event_failure, "champion": champion,
    "bad_run": lambda p: isolated(p, False), "bad_boss": lambda p: isolated(p, True),
    "busy_run": lambda p: locked(p, False), "busy_boss": lambda p: locked(p, True), "kept": kept,
    "many_runs": lambda p: backlog(p, False), "many_bosses": lambda p: backlog(p, True),
    "history": history, "timers": timers,
    "events": events, "shop": shop, "expedition": expedition, "admin": admin, "round": round_view, "recover": recover,
    "boss": boss_race, "fall": boss_fall, "raid": raid_race, "final": final_room, "snapshot": snapshot, "clocks": clocks, "periodic": periodic,
}


if __name__ == "__main__":
    run_tests(TESTS)
