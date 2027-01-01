"""Disposable database exercises for the battle service and routes."""
from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys
import time

from check import Proxy, Session, player, put, receipts, server, sql, token, turns, waits, warm_visit
from settle import contracts, guild, numbers

NOW = "TIMESTAMP '2026-06-17 12:00:00'"
MOUSE = "49b2bb4e-feef-4000-8000-000000000100"
ZONE = "49b2bb4e-feef-4000-8000-000000000101"


def prepare():
    # Exercise the server's first-write installation on a fresh database. Whoever loses a fight wakes up in the starter town.
    sql(f"""
        INSERT INTO zones(id,name,travel_cost,zone_type,is_starter)
            VALUES ('{ZONE}','Forest Edge',1,'wilderness',false),('town','Millbrook',1,'town',true);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
            VALUES ('rodents','Rodents','Nest','Nest','Nest');
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('{MOUSE}','Field Mouse','{ZONE}',8,8,1,2,1,3,4);
    """)


def site(i, size=1, power=40, rooms=1):
    who, key = player(i), f"49b2bb4e-face-4000-8000-{i:012}"
    put(who, 1000, 0, NOW)
    mobs = [{"slot": j, "room": j // size + 1, "mobTemplateId": MOUSE, "role": "trash", "status": "alive", "prefix": None}
            for j in range(size * rooms)]
    sql(f"""
        INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at)
            VALUES ('skill-{i}','{who}','melee',{NOW});
        UPDATE players SET current_zone_id='{ZONE}',current_hp=100,current_stamina=100,current_mana=50,
            attributes='{{"strength":{power}}}',last_hp_regen_at={NOW},last_stamina_regen_at={NOW},last_mana_regen_at={NOW}
            WHERE id='{who}';
        INSERT INTO encounter_sites(id,player_id,zone_id,mob_family_id,name,size,mobs,discovered_at,total_rooms)
            VALUES ('{key}','{who}','{ZONE}','rodents','Nest','small','{json.dumps({"mobs": mobs})}',{NOW},{rooms});
    """)
    return who, "/api/v1/combat/sites/" + key + "/"


def settled(who, n, logs=1):
    assert turns(who) == 1000 - n * 50, turns(who)
    assert sql(f"SELECT count(*),sum(turns_spent) FROM activity_logs WHERE player_id='{who}'") == [[str(logs), str(n * 50)]]
    assert sql(f"SELECT count(*) FROM encounter_sites WHERE player_id='{who}'") == [["0"]]
    assert sql(f"SELECT count(*) FROM rattle.room_fights WHERE player_id='{who}'") == [["0"]]
    assert sql(f"SELECT active_encounter_site_id IS NULL FROM players WHERE id='{who}'") == [["t"]]
    assert sql(f"SELECT sum(xp) FROM player_skills WHERE player_id='{who}'") == [[str(n * 4)]]


def contest(s):
    a, b = site(521), site(522)
    with ThreadPoolExecutor(4) as pool:
        futures = [pool.submit(s.ask, "POST", path + "auto-resolve", who, {}) for who, path in (a, b, a, b)]
        answers = [r.result()[:2] for r in futures]
    for i, (who, _) in enumerate((a, b)):
        success, failure = sorted(answers[i::2], key=lambda result: result[0])
        assert success[0] == 200 and success[1]["outcome"] == "site_cleared", success
        assert failure[0] == 404 and failure[1]["error"]["code"] == "NOT_FOUND", failure
        settled(who, 1)
    print("two competing orders on each of two sites, two payments, two grants")


def adjacent(s):
    who, path = site(527, rooms=2)
    holder = Session()
    with ThreadPoolExecutor(2) as pool:
        try:
            holder.ask(f"BEGIN; SELECT id FROM encounter_sites WHERE player_id='{who}' FOR UPDATE;")
            orders = [pool.submit(s.ask, "POST", path + "auto-resolve", who, {}) for _ in range(2)]
            waits()
            time.sleep(0.2)
            assert not any(order.done() for order in orders)
        finally:
            holder.close()
        success, refusal = sorted((order.result() for order in orders), key=lambda answer: answer[0])
    assert success[0] == 200 and success[1]["outcome"] == "cleared", success
    assert refusal[0] == 409 and refusal[1]["error"]["code"] == "ENCOUNTER_SITE_UNAVAILABLE", refusal
    assert turns(who) == 950
    assert sql(f"SELECT current_room FROM encounter_sites WHERE player_id='{who}'") == [["2"]]
    assert sql(f"SELECT sum(xp) FROM player_skills WHERE player_id='{who}'") == [["4"]]
    assert s.ask("POST", path + "auto-resolve", who, {})[1]["outcome"] == "site_cleared"
    settled(who, 2, logs=2)
    print("simultaneous orders settled only room one, a later order settled room two")


def pending_round(s):
    who, path = site(544, 2)
    assert s.ask("POST", path + "start-room", who, {})[0] == 200
    holder = Session()
    with ThreadPoolExecutor(2) as pool:
        try:
            assert holder.ask(f"BEGIN; SELECT player_id FROM rattle.room_fights WHERE player_id='{who}' FOR UPDATE;") == [who]
            manual = pool.submit(s.ask, "POST", path + "round", who, {})
            waits()
            auto = pool.submit(s.ask, "POST", path + "auto-resolve", who, {})
            time.sleep(0.2)
            assert not manual.done() and not auto.done()
        finally:
            holder.close()
        assert manual.result()[1]["outcome"] == "ongoing"
        status, reply, _ = auto.result()
        assert status == 409 and reply["error"]["code"] == "ENCOUNTER_SITE_UNAVAILABLE", reply
    assert turns(who) == 1000
    assert s.ask("POST", path + "auto-resolve", who, {})[1]["outcome"] == "site_cleared"
    settled(who, 2)
    print("auto during an ongoing manual round refused without payment, retry settled once")


def manual(s):
    who, path = site(523, 2)
    def post(action):
        status, body, _ = s.ask("POST", path + action, who, {})
        assert status == 200, (action, status, body)
        return body
    assert post("start-room")["roundNumber"] == 0
    first = post("round")
    assert first["outcome"] == "ongoing"
    resumed = post("start-room")
    assert resumed["roundLogs"] == [first["roundLog"]] and resumed["playerState"] == first["playerState"]
    assert turns(who) == 1000
    for _ in range(99):
        result = post("round")
        if result["outcome"] != "ongoing":
            break
    assert result["siteCleared"], result
    status, body, _ = s.ask("POST", path + "round", who, {})
    assert status == 400 and body["error"]["code"] == "NO_COMBAT_SESSION"
    settled(who, 2)
    print("manual resume, one terminal payment, retry refused")


def lost(s, proxy):
    for i, cut in enumerate(("before", "after", "late"), 524):
        who, path = site(i, 5)
        warm_visit(s, who)
        before = receipts()
        proxy.plan = cut
        status, body, _ = s.ask("POST", path + "auto-resolve", who, {})
        assert proxy.plan is None and status == 200 and body["outcome"] == "site_cleared", (cut, status, body)
        assert receipts() == before + 1
        settled(who, 5)
        print(cut, "COMMIT, one receipt, 250 turns spent, 20 XP granted")


def plans(s):
    who = player(528)
    def ask(method, path, data=None, expected=200):
        status, body, _ = s.ask(method, "/api/v1/" + path, who, data)
        assert status == expected, (path, status, body)
        return body
    assert ask("GET", "templates/active")["slots"][0]["actionId"] == "light_attack"
    slots = [{"actionId": "light_attack", "sortOrder": 0}]
    first, second = [ask("POST", "templates", {"name": name, "slots": slots}, 201) for name in ("one", "two")]
    assert first["isActive"] and not second["isActive"]
    key = "templates/" + second["id"]
    ask("DELETE", "templates/" + first["id"], expected=400)
    ask("POST", key + "/activate", {})
    ask("DELETE", "templates/" + first["id"])
    assert ask("PATCH", key, {"slots": slots, "name": "new"})["name"] == "new"
    assert len(ask("GET", "templates")["templates"]) == 1
    sql(f"""UPDATE players SET current_zone_id='town',current_hp=100 WHERE id='{who}';
        INSERT INTO player_bestiary(player_id,mob_template_id,kills,first_encountered_at) VALUES ('{who}','{MOUSE}',1,{NOW});""")
    before = turns(who)
    assert ask("GET", "training/cooldown")["cooldownSeconds"] == 0
    assert ask("POST", "training/fight", {"mobTemplateId": MOUSE})["cooldownSeconds"] == 60
    assert ask("GET", "training/cooldown")["cooldownSeconds"] == 60
    assert ask("POST", "training/fight", {"mobTemplateId": MOUSE}, 429)["error"]["code"] == "TRAINING_COOLDOWN"
    assert turns(who) == before
    assert sql(f"SELECT current_hp FROM players WHERE id='{who}'") == [["100"]]
    print("templates and practice including cooldown, no payment or persistent damage")


def slow_training(s):
    """Hold the bestiary read after the worker samples the clock."""
    who = player(551)
    sql(f"""UPDATE players SET current_zone_id='town',current_hp=100 WHERE id='{who}';
        INSERT INTO player_bestiary(player_id,mob_template_id,kills,first_encountered_at) VALUES ('{who}','{MOUSE}',1,{NOW});""")
    warm_visit(s, who)
    holder = Session()
    with ThreadPoolExecutor(1) as pool:
        try:
            holder.ask("BEGIN; LOCK TABLE player_bestiary IN ACCESS EXCLUSIVE MODE;")
            fight = pool.submit(s.ask, "POST", "/api/v1/training/fight", who, {"mobTemplateId": MOUSE})
            waits()
            time.sleep(0.15)
            assert not fight.done()
        finally:
            holder.close()
        status, body, _ = fight.result()
    assert status == 200 and body["cooldownSeconds"] == 60, status
    # The comparison clock is fixed. The stored deadline must also include the preparation delay.
    wait = sql(f"""SELECT until_ms-(extract(epoch FROM {NOW})*1000)::bigint FROM rattle.cooldowns
        WHERE subject='training:cooldown:{who}'""")
    assert int(wait[0][0]) >= 60150, wait
    assert s.ask("POST", "/api/v1/training/fight", who, {"mobTemplateId": MOUSE})[0] == 429


def training_prefix(s):
    for i, (prefix, name, hp) in enumerate((("Fierce", "Field Mouse", 8), ("tough", "Tough Field Mouse", 12)), 552):
        who = player(i)
        sql(f"""UPDATE players SET current_zone_id='town',current_hp=100 WHERE id='{who}';
            INSERT INTO player_bestiary(player_id,mob_template_id,kills,first_encountered_at) VALUES ('{who}','{MOUSE}',1,{NOW});
            INSERT INTO player_bestiary_prefixes(player_id,mob_template_id,prefix,kills,first_seen_at)
                VALUES ('{who}','{MOUSE}','{prefix}',1,{NOW});""")
        path = "/api/v1/training/fight"
        status, error, _ = s.ask("POST", path, who, {"mobTemplateId": MOUSE, "prefix": "swift"})
        assert status == 400 and error["error"]["code"] == "PREFIX_NOT_IN_BESTIARY"
        status, body, _ = s.ask("POST", path, who, {"mobTemplateId": MOUSE, "prefix": prefix})
        assert status == 200 and body["combat"]["combatantBMaxHp"] == hp, status
        enemies = [e["actorName"] for e in body["combat"]["log"] if e["actor"] == "combatantB"]
        assert set(enemies) == {name}, (prefix, enemies)


def active_plan(who, *actions):
    sql(f"INSERT INTO combat_templates(id,player_id,name,is_active,updated_at) VALUES ('{who}','{who}','Plan',true,{NOW})")
    for order, action in enumerate(actions):
        sql(f"""INSERT INTO combat_template_slots(id,template_id,sort_order,action_id)
            VALUES ('{who}-{order}','{who}',{order},'{action}')""")


def room_stats(s):
    """The saved party keeps its stats. Only the player's plan changes between rounds."""
    who, manual = site(554)
    other, auto = site(555)
    headers = {"x-request-id": player(1200)}
    sql(f"""
        UPDATE encounter_sites SET mobs=jsonb_set(jsonb_set(mobs,'{{mobs,0,role}}','"mini_boss"'),
            '{{mobs,0,prefix}}','"tough"') WHERE player_id IN ('{who}','{other}');
        UPDATE mob_templates SET hp=100,damage_min=10,damage_max=10,accuracy=100,evasion=20,
            defence=5000,magic_defence=5000,damage_type='magic' WHERE id='{MOUSE}';
        INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,status,created_by)
            VALUES ('room-damage','mob','{ZONE}','Extra damage','Trial','damage_up',0.5,{NOW},'active','system');
    """)
    try:
        assert s.ask("POST", manual + "start-room", who, {})[0] == 200
        status, result, _ = s.ask("POST", auto + "auto-resolve", other, {}, headers=headers)
        assert status == 200, (status, result.get("error"))
    finally:
        sql(f"""DELETE FROM world_events WHERE id='room-damage';
            UPDATE mob_templates SET hp=8,damage_min=1,damage_max=3,accuracy=8,evasion=2,
                defence=1,magic_defence=0,damage_type='physical' WHERE id='{MOUSE}';""")
    active_plan(who, "fire_bolt")
    resumed = s.ask("POST", manual + "start-room", who, {})[1]
    assert resumed["mobs"][0]["maxHp"] == 360
    status, reply, _ = s.ask("POST", manual + "round", who, {}, headers=headers)
    assert status == 200 and reply["outcome"] == "ongoing", status
    for log, action in ((reply["roundLog"], "fire_bolt"), (result["rounds"][0]["log"], "light_attack")):
        phases = log["phases"]
        attack, move = phases["playerAttacks"][0], phases["mobActions"][0]
        assert (attack["actionId"], attack["defenderAvoidScore"], attack.get("totalDamage")) == (action, 21, 1), attack
        assert move["actionId"] == "boss_magic_attack", move
        target = move["targets"][0]
        # Tough raises 10 to 11, the event rounds 16.5 to 17, the role rounds 22.1 to 22.
        assert (target["mobHitScore"], target["damageRoll"]) == (112, 22), target


def negative_xp(s):
    who, _ = site(556)
    sql(f"UPDATE mob_templates SET xp_reward=-10 WHERE id='{MOUSE}'")
    try:
        status, data, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE},
                                headers={"x-request-id": player(2001)})
        assert status == 200 and data["combat"]["outcome"] == "victory", (status, data.get("error"))
        assert data["combat"]["mobPrefix"] is None and data["rewards"]["xp"] == 0
        assert turns(who) == 950 and sql(f"SELECT sum(xp) FROM player_skills WHERE player_id='{who}'") == [["0"]]
        assert sql(f"""SELECT result->'rewards'->>'baseXp',result->'rewards'->>'xp' FROM activity_logs
            WHERE id='{data["logId"]}'""") == [["-10", "0"]]
    finally:
        sql(f"UPDATE mob_templates SET xp_reward=4 WHERE id='{MOUSE}'")


def long_room(s):
    """Resume an old session with a two-tick burn and a three-slot plan just before round 1,000."""
    who, path = site(557)
    active_plan(who, "defend", "counter", "defend")
    sql(f"""UPDATE encounter_sites SET mobs=jsonb_set(mobs,'{{mobs,0,role}}','"mini_boss"') WHERE player_id='{who}'""")

    def post(action):
        status, body, _ = s.ask("POST", path + action, who, {}, headers={"x-request-id": player(1200)})
        assert status == 200, (status, body.get("error"))
        return body

    assert post("start-room")["roundNumber"] == 0
    burn = dict(name="Burn", stat="attack", gain=0, loss=0, left=2, damage=1, physical=False, skill=0)
    sql(f"""UPDATE rattle.room_fights SET state=jsonb_set(state #- '{{base,party,0,stats}}',
            '{{foes,0,effects}}','{json.dumps([burn])}') || jsonb_build_object('round',999,'logs',
            (SELECT jsonb_agg(jsonb_build_object('round',n) ORDER BY n) FROM generate_series(1,999) n))
        WHERE player_id='{who}';""")
    for n in range(1000, 1005):
        reply = post("round")
        log = reply["roundLog"]
        assert (reply["outcome"], reply["roundNumber"], log["round"]) == ("ongoing", n, n), (n, reply["outcome"])
        assert log["phases"]["defences"][0]["actionId"] == ("counter" if n % 3 == 2 else "defend")
        assert len(log["phases"]["effectTicks"]) == int(n <= 1001)
        assert turns(who) == (1000 if n == 1000 else 0)
        if n == 1000:
            assert log["phases"]["mobActions"][0]["actionId"] == "mini_boss_execution_strike"
            resumed = post("start-room")
            assert resumed["roundNumber"] == len(resumed["roundLogs"]) == n and resumed["roundLogs"][-1] == log
            put(who, 0, 0, NOW)
    assert log["telegraphs"][0]["actionId"] == "mini_boss_execution_strike"
    put(who, 1000, 0, NOW)
    sql(f"""UPDATE combat_template_slots SET action_id='light_attack' WHERE template_id='{who}';
        UPDATE rattle.room_fights SET state=jsonb_set(state,'{{foes,0,hp}}','1') WHERE player_id='{who}';""")
    last = post("round")
    assert last["siteCleared"] and last["roundNumber"] == 1005 and turns(who) == 950
    assert sql(f"""SELECT result->>'roundsResolved',jsonb_array_length(result->'rounds') FROM activity_logs
        WHERE player_id='{who}' AND activity_type='combat'""") == [["1005", "1005"]]
    assert s.ask("POST", path + "round", who, {})[0] == 400 and turns(who) == 950

    # The round limit must never hide an actual knockout, even when the final tick also clears the room.
    who, path = site(564)
    active_plan(who, "defend")
    post("start-room")
    sql(f"""UPDATE rattle.room_fights SET state=jsonb_set(jsonb_set(state,'{{foes,0,effects}}',
            '{json.dumps([burn])}'),'{{foes,0,hp}}','1') || jsonb_build_object('round',1000,'hp',1,'logs',
            (SELECT jsonb_agg(n) FROM generate_series(1,1000) n)) WHERE player_id='{who}';""")
    last = post("round")
    outcome = last["roundLog"]["phases"]["outcome"]
    assert outcome["wipe"] and outcome["roomCleared"] and last["siteCleared"]
    assert turns(who) == 950 and last["roundNumber"] == 1001
    assert sql(f"SELECT count(*) FROM rattle.room_fights WHERE player_id='{who}'") == [["0"]]

    # Automatic resolution still stops at 100 with both sides alive.
    other, auto = site(563)
    active_plan(other, "defend")
    sql(f"UPDATE mob_templates SET damage_max=1 WHERE id='{MOUSE}'")
    try:
        status, result, _ = s.ask("POST", auto + "auto-resolve", other, {}, headers={"x-request-id": player(3004)})
        assert status == 200 and result["outcome"] == "defeated" and len(result["rounds"]) == 100
        assert result["rounds"][-1]["playerState"]["hp"] > 0 and turns(other) == 950
    finally:
        sql(f"UPDATE mob_templates SET damage_max=3 WHERE id='{MOUSE}'")


def tick_sources(s):
    """Two burns of different skills overlap. The last blow is a tick."""
    who, path = site(558, power=1)
    other, auto = site(559, power=1)
    headers = {"x-request-id": player(1200)}
    for pid in (who, other):
        active_plan(pid, "flame_sword", "flame_arrow", "defend")
        sql(f"INSERT INTO player_skills(id,player_id,skill_type) VALUES ('ranged-{pid}','{pid}','ranged')")
    sql(f"UPDATE mob_templates SET hp=100 WHERE id='{MOUSE}'")
    try:
        assert s.ask("POST", path + "start-room", who, {})[0] == 200
        status, result, _ = s.ask("POST", auto + "auto-resolve", other, {}, headers=headers)
        assert status == 200, (status, result.get("error"))
    finally:
        sql(f"UPDATE mob_templates SET hp=8 WHERE id='{MOUSE}'")

    def ticks(log):
        return log["phases"]["effectTicks"]

    def play():
        status, body, _ = s.ask("POST", path + "round", who, {}, headers=headers)
        assert status == 200, (status, body.get("error"))
        return ticks(body["roundLog"])

    first, second = play(), play()
    poison = dict(name="Venom-Touched", stat="poison", gain=0, loss=0, left=1, damage=2, physical=False, skill=3)
    sql(f"""UPDATE rattle.room_fights SET state=jsonb_set(jsonb_set(state,'{{foes,0,hp}}','1'),
        '{{effects}}','{json.dumps([poison])}') WHERE player_id='{who}'""")
    last = play()
    assert [t.get("sourceScalingStat") for t in first] == ["melee"], ("first tick skill", first)
    assert [t.get("sourceScalingStat") for t in second] == ["melee", "ranged"], second
    assert last[0]["hpAfter"] == 0 and last[0]["sourceScalingStat"] == "melee"
    assert last[1]["targetType"] == "player" and "sourceScalingStat" not in last[1]
    assert ticks(result["rounds"][0]["log"])[0]["sourceScalingStat"] == "melee"
    for pid, expected in ((who, last), (other, first)):
        rounds = sql(f"SELECT (result->'rounds')::text FROM activity_logs WHERE player_id='{pid}' AND activity_type='combat'")
        saved = json.loads(rounds[0][0])
        assert ticks(saved[-1] if pid == who else saved[0]["log"]) == expected


def duplicate_wounds(s):
    """Miss the re-encounter and defend until defeat. Only wounds of this player, template and zone disappear."""
    who, _ = site(560)
    active_plan(who, "defend")
    sql(f"""
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('spare-mob','Spare','{ZONE}',8,8,1,2,1,3,4);
        INSERT INTO persisted_mobs(id,player_id,mob_template_id,zone_id,current_hp,max_hp,damaged_at) VALUES
            ('scar-1','{who}','{MOUSE}','{ZONE}',4,8,{NOW}),('scar-2','{who}','{MOUSE}','{ZONE}',5,8,{NOW}),
            ('scar-3','{player(561)}','{MOUSE}','{ZONE}',4,8,{NOW}),('scar-4','{who}','{MOUSE}','town',4,8,{NOW}),
            ('scar-5','{who}','spare-mob','{ZONE}',4,8,{NOW});
        UPDATE mob_templates SET damage_min=40,damage_max=40 WHERE id='{MOUSE}';
    """)
    try:
        status, data, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE},
                                headers={"x-request-id": player(2001)})
        assert status == 200 and data["combat"]["outcome"] == "defeat", (status, data.get("error"))
        assert data["combat"]["log"][-1]["combatantBHpAfter"] == data["combat"]["mobMaxHp"] == 8
        left = sql("SELECT id FROM persisted_mobs WHERE id LIKE 'scar-%' ORDER BY id")
        assert left == [["scar-3"], ["scar-4"], ["scar-5"]], left
    finally:
        sql(f"UPDATE mob_templates SET damage_min=1,damage_max=3 WHERE id='{MOUSE}'")


def empty_targets(s):
    """The first enemy knocks the player out before a magic attack and two finishers."""
    who, path = site(562, size=4)
    active_plan(who, "defend")
    sql(f"""
        UPDATE encounter_sites SET mobs=jsonb_set(jsonb_set(jsonb_set(jsonb_set(mobs,
            '{{mobs,1,prefix}}','"shaman"'),'{{mobs,2,prefix}}','"shaman"'),
            '{{mobs,2,role}}','"mini_boss"'),'{{mobs,3,role}}','"mini_boss"') WHERE player_id='{who}';
    """)
    assert s.ask("POST", path + "start-room", who, {})[0] == 200
    sql(f"""UPDATE rattle.room_fights SET state=state || jsonb_build_object('round',4,'hp',1,'logs','[1,2,3,4]'::jsonb)
        WHERE player_id='{who}'""")
    status, body, _ = s.ask("POST", path + "round", who, {}, headers={"x-request-id": player(1200)})
    assert status == 200 and body["defeated"], (status, body.get("error"))
    moves = body["roundLog"]["phases"]["mobActions"]
    assert moves[0]["targets"][0]["knockedOut"]
    assert [(m["actionId"], m["actionLabel"], m["targets"]) for m in moves[1:]] == [
        ("boss_magic_attack", "Magic Attack", []), ("mini_boss_arcane_spike", "Arcane Spike", []),
        ("mini_boss_execution_strike", "Execution Strike", [])], moves


def wounded(s):
    """A returning mouse has regenerated two HP. Only a win against that mouse removes the wound."""
    who, _ = site(533)
    sql(f"""
        UPDATE mob_templates SET hp=100 WHERE id='{MOUSE}';
        INSERT INTO item_templates(id,name,item_type,stackable) VALUES ('tail','Mouse Tail','resource',true);
        INSERT INTO drop_tables(id,mob_template_id,item_template_id,drop_chance) VALUES ('tail-drop','{MOUSE}','tail',1);
        INSERT INTO persisted_mobs(id,player_id,mob_template_id,zone_id,current_hp,max_hp,damaged_at)
            VALUES ('wound','{who}','{MOUSE}','{ZONE}',60,100,{NOW}-interval '2 minutes');
    """)
    # The first seed misses the re-encounter, the second meets the wounded mouse.
    for n, seed in enumerate((2001, 2008), 1):
        status, data, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE},
                                headers={"x-request-id": player(seed)})
        assert status == 200 and data["combat"]["outcome"] == "victory", (n, status, data.get("error"))
        assert data["rewards"]["loot"][0]["itemTemplateId"] == "tail"
        assert turns(who) == 1000 - 50 * n
        wound = sql("SELECT current_hp,max_hp FROM persisted_mobs WHERE id='wound'")
        if n == 1:
            assert wound == [["60", "100"]]
        else:
            first = data["combat"]["log"][0]
            dealt = first.get("damage", 0) if first["actor"] == "combatantA" else 0
            assert first["combatantBHpAfter"] + dealt == 62 and data["combat"]["mobMaxHp"] == 100
            assert not wound
    assert sql(f"SELECT quantity FROM items WHERE owner_id='{who}' AND template_id='tail'") == [["2"]]
    assert sql(f"SELECT kills FROM player_bestiary WHERE player_id='{who}' AND mob_template_id='{MOUSE}'") == [["2"]]
    sql(f"DELETE FROM drop_tables WHERE id='tail-drop'; UPDATE mob_templates SET hp=8 WHERE id='{MOUSE}'")
    print("Wound retained on a miss, healed from 60 to 62 on return and cleared on victory, two payments")


def returning(s):
    """A wounded Dryad mends itself up to the health it had when it was hurt, not up to that of its new form."""
    who, _ = site(538)
    sql(f"""UPDATE zones SET name='Ancient Grove' WHERE id='{ZONE}'; UPDATE players SET home_town_id='town' WHERE id='{who}';
        UPDATE mob_templates SET name='Dryad',hp=45,evasion=1000 WHERE id='{MOUSE}';""")
    for seed in range(2100, 2119):
        sql(f"""
            DELETE FROM persisted_mobs WHERE player_id='{who}';
            INSERT INTO persisted_mobs(id,player_id,mob_template_id,zone_id,current_hp,max_hp,damaged_at)
                VALUES ('scar','{who}','{MOUSE}','{ZONE}',35,36,{NOW});
            UPDATE players SET current_zone_id='{ZONE}',current_hp=100,is_recovering=false WHERE id='{who}';
        """)
        status, data, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE},
                                headers={"x-request-id": player(seed)})
        assert status == 200, (seed, data)
        if data["combat"]["mobMaxHp"] == 36:
            break
    health = [entry["combatantBHpAfter"] for entry in data["combat"]["log"]]
    assert data["combat"]["mobMaxHp"] == 36 and max(health) == 36, health
    sql(f"UPDATE zones SET name='Forest Edge' WHERE id='{ZONE}'; UPDATE mob_templates SET name='Field Mouse',hp=8,evasion=2 WHERE id='{MOUSE}'")
    print("A Dryad that returns with 35 of 36 HP mends itself to 36, although a new one has 45")


def giant(s):
    """Wounds of a creature with more health than the kernel takes for a wounded one."""
    who, _ = site(545)
    for hp, outcome in ((900, "defeat"), (5, "victory")):
        for seed in range(2200, 2219):
            sql(f"""
                DELETE FROM persisted_mobs WHERE player_id='{who}';
                INSERT INTO persisted_mobs(id,player_id,mob_template_id,zone_id,current_hp,max_hp,damaged_at)
                    VALUES ('giant','{who}','{MOUSE}','{ZONE}',{hp},1000,{NOW});
                UPDATE players SET current_zone_id='{ZONE}',home_town_id='town',current_hp=100,is_recovering=false WHERE id='{who}';
            """)
            status, data, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE},
                                    headers={"x-request-id": player(seed)})
            assert status == 200, (hp, seed, status, data)
            fight = data["combat"]
            if fight["mobMaxHp"] > 100:
                break
        health = [entry["combatantBHpAfter"] for entry in fight["log"]]
        assert (fight["outcome"], fight["mobMaxHp"]) == (outcome, 787) and max(health) <= 787, (fight["outcome"], fight["mobMaxHp"], health)
        assert sql(f"SELECT count(*) FROM persisted_mobs WHERE player_id='{who}'") == [["0"]]
    print("Wounds with 900 and 5 of 1000 HP fight with a maximum of 787")


def exhausted(s):
    who = player(532)
    sql(f"""UPDATE players SET current_zone_id='town',current_hp=0,last_hp_regen_at={NOW},is_recovering=true WHERE id='{who}';
        INSERT INTO player_bestiary(player_id,mob_template_id,kills,first_encountered_at) VALUES ('{who}','{MOUSE}',1,{NOW});""")
    before = turns(who)
    status, data, _ = s.ask("POST", "/api/v1/training/fight", who, {"mobTemplateId": MOUSE})
    assert (status, data["error"]["code"]) == (400, "NO_HP"), (status, data.get("error"))
    assert s.ask("GET", "/api/v1/training/cooldown", who)[1]["cooldownSeconds"] == 0
    assert sql(f"SELECT current_hp,is_recovering FROM players WHERE id='{who}'") == [["0", "t"]]
    sql(f"UPDATE players SET current_hp=50,is_recovering=false WHERE id='{who}'")
    assert s.ask("POST", "/api/v1/training/fight", who, {"mobTemplateId": MOUSE})[0] == 200
    assert turns(who) == before
    print("Zero HP refused without a cooldown, practice succeeds after recovery")


def wilds(s):
    """A guild member wins one fight. Then the mouse grows until it knocks him out, and keeps its wounds. With these seeds it returns."""
    who, _ = site(529)
    key = guild("wilds", who, contracts=[("kill_count", 0, 1000), ("kill_family", 4, 5)])
    sql(f"UPDATE players SET home_town_id='town',gold=1000 WHERE id='{who}'")
    def fight(seed):
        return s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE},
                     headers={"x-request-id": player(2300 + seed)})[:2]
    status, body = fight(1)
    assert status == 200 and body["combat"]["outcome"] == "victory", (status, body)
    paid = {"kill_count": (1, "active"), "kill_family": (5, "completed")}, [1, 51, 125, 7]
    assert (contracts(key), numbers(key)) == paid, (contracts(key), numbers(key))
    sql(f"UPDATE mob_templates SET level=100,hp=100000,accuracy=1000,damage_min=10,damage_max=10 WHERE id='{MOUSE}'")
    gold, wounds, back = 1000, 0, 0
    for fights in range(2, 20):
        status, body = fight(fights)
        assert status == 200 and body["combat"]["outcome"] == "defeat", (status, body)
        end, full = body["combat"]["fleeResult"], body["combat"]["mobMaxHp"]
        gold -= end["goldLost"]
        left = body["combat"]["log"][-1]["combatantBHpAfter"]
        wounds += left < full
        saved = sql(f"SELECT current_hp,max_hp,damaged_at={NOW} FROM persisted_mobs WHERE player_id='{who}'")
        # A mouse that returns shows its old maximum, at most 787. Its row gets the maximum of its new form.
        if full == 787:
            back += 1
            assert saved[0][::2] == [str(left), "t"] and int(saved[0][1]) > full, (left, saved)
        else:
            assert saved == ([[str(left), str(full), "t"]] if left < full else []), (left, full, saved)
        if end["outcome"] == "knockout":
            break
    assert end["isRecovering"] and end["recoveryCost"] == body["combat"]["playerMaxHp"] and end["remainingHp"] == 0, end
    assert body["combat"]["respawnedTo"] == {"townId": "town", "townName": "Millbrook"}, body
    assert sql(f"SELECT gold,current_zone_id,is_recovering FROM players WHERE id='{who}'") == [[str(gold), "town", "t"]]
    assert sql(f"SELECT total_turns_spent,total_deaths FROM player_stats WHERE player_id='{who}'") == [[str(50 * fights), "1"]]
    assert wounds and back, "nobody hurt the mouse, or it never returned"
    assert (contracts(key), numbers(key)) == paid, "a lost fight owes nothing"
    status, body = fight(20)
    assert status == 400 and body["error"]["code"] == "IS_RECOVERING", (status, body)
    print("a victory pays guild and contracts once, a knockout costs gold and ends at home")


def season_tiers(s):
    """A season copies a zone without tiers with the JSON value null. It counts like a missing value."""
    who, _ = site(535)
    town = player(9002)
    sql(f"""INSERT INTO zones(id,name,travel_cost,zone_type,is_starter) VALUES ('{town}','Northwatch',1,'town',false);
        UPDATE zones SET exploration_tiers='null'""")
    status, body, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE})
    assert status == 200 and body["combat"]["mobName"] == "Field Mouse", (status, body)
    sql(f"UPDATE players SET current_zone_id='{town}' WHERE id='{who}'")
    status, body, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": town})
    assert (status, body["error"]["code"]) == (400, "NO_MOBS"), (status, body)
    sql("UPDATE zones SET exploration_tiers=NULL")
    print("a fight without a chosen monster in a zone and in a town of a season")


def old_bottles(s):
    """Stamina potions of a world from before 21 June 2026. The fight pays each back in its stored amount."""
    who, _ = site(536)
    active_plan(who, "use_stamina_potion", "light_attack")
    for value in (30, 60, 100):
        sql(f"""INSERT INTO item_templates(id,name,item_type,stackable,consumable_effect)
                VALUES ('stamina-{value}','Stamina {value}','consumable',true,'{{"type":"restore_stamina","value":{value}}}');
            INSERT INTO items(id,template_id,owner_id,quantity) VALUES ('bottle-{value}','stamina-{value}','{who}',1);
            UPDATE players SET current_stamina=5 WHERE id='{who}'""")
        status, body, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE})
        assert status == 200, (status, body)
        drunk = [(p["templateId"], p["name"], p["healAmount"]) for p in body["combat"]["potionsConsumed"]]
        assert drunk == [(f"stamina-{value}", f"Stamina {value}", value)], drunk
        assert sql(f"SELECT count(*) FROM items WHERE id='bottle-{value}'") == [["0"]]
    # No rule knows this amount. The preflight check names it.
    sql(f"""UPDATE item_templates SET consumable_effect='{{"type":"restore_stamina","value":45}}' WHERE id='stamina-30';
        INSERT INTO items(id,template_id,owner_id,quantity) VALUES ('odd-bottle','stamina-30','{who}',1)""")
    before = turns(who)
    assert s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE})[0] == 500
    assert turns(who) == before and sql("SELECT quantity FROM items WHERE id='odd-bottle'") == [["1"]]
    print("old stamina potions give 30, 60 and 100, an unknown amount costs nothing")


def refusals(s):
    """A site counts before wrong fields. The lock on a site in another zone falls with the refusal."""
    who, path = site(530)
    def expect(code):
        for place in ("combat/start", "training/fight"):
            status, body, _ = s.ask("POST", "/api/v1/" + place, who, {})
            assert (status, body["error"]["code"]) == (400, code), (place, status, body)
    expect("VALIDATION_ERROR")
    assert s.ask("POST", path + "start-room", who, {})[0] == 200
    expect("ENCOUNTER_SITE_LOCKED")
    sql(f"UPDATE players SET current_zone_id='town' WHERE id='{who}'")
    expect("VALIDATION_ERROR")
    assert sql(f"SELECT active_encounter_site_id IS NULL FROM players WHERE id='{who}'") == [["t"]]
    assert turns(who) == 1000
    print("activity before wrong fields, a stale lock cleared")


def spawned(s):
    """The desk fills a site with the whole family, also with its members from another zone."""
    who, _ = site(547)
    cave, vermin = ZONE[:-1] + "2", ZONE[:-1] + "3"
    s.tokens[who] = token(who, accountId="account-547", role="admin")
    sql(f"""
        UPDATE accounts SET role='admin' WHERE id='account-547'; DELETE FROM encounter_sites WHERE player_id='{who}';
        INSERT INTO zones(id,name,travel_cost,zone_type) VALUES ('{cave}','Cave Entrance',1,'wilderness');
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large) VALUES ('{vermin}','Vermin','Nest','Warren','Burrow');
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('cave rat','Cave Rat','{cave}',16,8,4,4,1,4,10);
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role) VALUES ('{vermin}','{MOUSE}','trash'),('{vermin}','cave rat','trash');
    """)
    fought = {"start-room": 0, "auto-resolve": 0}
    for call in fought:
        while fought[call] < 2:
            status, body, _ = s.ask("POST", "/api/v1/admin/encounter/spawn", who, {"mobFamilyId": vermin, "zoneId": ZONE, "size": "large"})
            assert status == 200, (status, body)
            here = [m["mobTemplateId"] for m in body["site"]["mobs"]["mobs"] if m["room"] == 1]
            put(who, 1000, 0, NOW)
            sql(f"UPDATE players SET current_hp=100,is_recovering=false,current_zone_id='{ZONE}' WHERE id='{who}'")
            path = f"/api/v1/combat/sites/{body['site']['id']}/"
            status, body, _ = s.ask("POST", path + call, who, {})
            assert status == 200, (call, here, status, body)
            names = [m["name"].split(" ", len(m["name"].split()) - 2)[-1] for m in body.get("mobs", body.get("initialMobs"))]
            assert sorted(names) == sorted("Cave Rat" if one == "cave rat" else "Field Mouse" for one in here), (here, names)
            while call == "start-room" and s.ask("POST", path + "round", who, {})[1]["outcome"] == "ongoing":
                pass
            fought[call] += len(set(here)) == 2
    print("sites of the desk with monsters of two zones are fought by hand and at once")


def spiderling(s):
    """The table keeps the enemies of the expeditions in one zone. Whoever knows the ID of one can fight it there, and may lose."""
    who, _ = site(546)
    key = ZONE[:-1] + "4"
    sql(f"""INSERT INTO mob_templates(id,name,zone_id,level,hp,accuracy,defence,magic_defence,evasion,damage_min,damage_max,xp_reward,
               encounter_weight,is_expedition_mob) VALUES ('{key}','Spiderling','{ZONE}',10,100,14,8,4,4,6,10,0,0,true)""")
    enemy = {"zoneId": ZONE, "mobTemplateId": key}
    status, body, _ = s.ask("POST", "/api/v1/combat/start", who, enemy)
    assert status == 200 and any("Spiderling" in entry["actorName"] for entry in body["combat"]["log"]), (status, body)
    assert sql(f"SELECT count(*) FROM player_bestiary WHERE player_id='{who}' AND mob_template_id='{key}'") == [["1"]]
    assert turns(who) == 950
    sql(f"UPDATE players SET current_zone_id='town',current_hp=100,is_recovering=false WHERE id='{who}'")
    status, body, _ = s.ask("POST", "/api/v1/training/fight", who, {"mobTemplateId": key})
    assert status == 200 and body["combat"]["combatantBMaxHp"] == 100, (status, body)
    put(who, 0, 0, NOW)
    sql(f"UPDATE players SET current_zone_id='{ZONE}' WHERE id='{who}'")
    status, body, _ = s.ask("POST", "/api/v1/combat/start", who, enemy)
    assert (status, body["error"]["code"]) == (400, "INSUFFICIENT_TURNS"), (status, body)
    print("an enemy of the expeditions fights in its zone and in practice")


def gone(s):
    """A session can outlive its player. Every answer is that of the original, also the failure of the journey."""
    who = "49b2bb4e-dead-4000-8000-000000000000"
    s.tokens[who] = token(who)
    missing = 404, "NOT_FOUND"
    for path, body, wanted in (("combat/start", {"zoneId": ZONE}, missing), ("exploration/start", {"zoneId": ZONE, "turns": 100}, missing),
                               ("gathering/mine", {"playerNodeId": ZONE, "turns": 30}, missing),
                               ("training/fight", {"mobTemplateId": MOUSE}, (400, "NO_ZONE")),
                               ("zones/travel", {"zoneId": ZONE}, (500, "INTERNAL_ERROR"))):
        status, answer, _ = s.ask("POST", "/api/v1/" + path, who, body)
        assert (status, answer["error"]["code"]) == wanted, (path, answer)
        assert wanted != missing or answer["error"]["message"] == "Player not found", answer
    print("a fight, an exploration, mining, practice and a journey of a missing player")


def views(s):
    """The list of sites writes only when a monster has left meanwhile."""
    who, _ = site(531, 2)
    def alive():
        status, body, _ = s.ask("GET", "/api/v1/combat/sites", who)
        assert status == 200, (status, body)
        return [one["aliveMobs"] for one in body["encounterSites"]]
    before = receipts()
    assert alive() == [2] and receipts() == before
    for hours, left, writes in ((4, [1], 1), (4, [1], 1), (400, [], 2), (400, [], 2)):
        sql(f"UPDATE encounter_sites SET discovered_at={NOW}-INTERVAL '{hours} hours' WHERE player_id='{who}'")
        assert (alive(), receipts()) == (left, before + writes), hours
    assert sql(f"SELECT count(*) FROM encounter_sites WHERE player_id='{who}'") == [["0"]]
    print("sites are read without a write until one decays")


def ranks(s):
    """Slot zero goes last in combat and in the list of its room, but remains first for decay."""
    for i, role in enumerate(("elite", "mini_boss"), 541):
        who, path = site(i, 3, power=1)
        sql(f"""UPDATE encounter_sites SET mobs=jsonb_set(jsonb_set(mobs,'{{mobs,0,role}}','"{role}"'),
            '{{mobs,2,prefix}}','"tough"') WHERE player_id='{who}'""")
        preview = s.ask("GET", "/api/v1/combat/sites", who)[1]["encounterSites"][0]
        listed = [m["slot"] for m in preview["currentRoomMobs"]]
        assert preview["nextMobRole"] == "trash" and listed == [1, 2, 0], ("the list", listed)
        status, start, _ = s.ask("POST", path + "start-room", who, {})
        assert status == 200, start
        status, reply, _ = s.ask("POST", path + "round", who, {"action": "template", "targetMobSlot": 1},
                                 headers={"x-request-id": player(3004)})
        assert status == 200 and reply["outcome"] == "ongoing", reply
        phases = reply["roundLog"]["phases"]
        attack = phases["playerAttacks"][0]
        assert attack["targetMobId"] == "encounter-mob-1" and attack["hitRollValue"] > attack["hitChance"], attack
        assert turns(who) == 1000
        kept = sql(f"SELECT state#>>'{{logs,0,phases,playerAttacks,0,splashCascade}}' FROM rattle.room_fights WHERE player_id='{who}'")
        status, auto, _ = s.ask("POST", path + "auto-resolve", who, {}, headers={"x-request-id": player(3004)})
        assert status == 200, auto
        expected = ["encounter-mob-1", "encounter-mob-2", "encounter-mob-0"]
        for entries in (start["mobs"], phases["mobActions"], auto["initialMobs"]):
            assert [m["mobId"] for m in entries] == expected, (role, entries)
        # All of them are mice, so the log names each target by its id, also in the saved fight.
        splash = attack["splashCascade"]
        assert list(splash[0])[:2] == ["targetMobId", "targetMobName"] and splash[0]["targetMobName"] == "Tough Field Mouse", splash
        assert splash[0]["targetMobId"] == "encounter-mob-2", ("the jump", splash[0]["targetMobId"])
        assert json.loads(kept[0][0]) == splash, kept
        kept = sql(f"SELECT result#>>'{{rounds,0,log,phases,playerAttacks,0,splashCascade,0,targetMobId}}' FROM activity_logs WHERE player_id='{who}'")
        assert kept == [["encounter-mob-2"]], kept
        assert turns(who) == 850
        print(role, "slot order in preview, ranked start, targeted miss, jump, reply and automatic party")


def expired_room(s):
    """Decay changes the row while a survivor behind the cursor keeps the site alive."""
    who, path = site(543, 2, rooms=2)
    sql(f"""UPDATE encounter_sites SET discovered_at={NOW}-interval '4 hours',current_room=2,
        mobs=jsonb_set(jsonb_set(mobs,'{{mobs,2,status}}','"defeated"'),'{{mobs,3,status}}','"defeated"')
        WHERE player_id='{who}'""")
    status, reply, _ = s.ask("POST", path + "start-room", who, {})
    assert status == 200 and reply["siteAutoCleared"], (status, reply)
    assert sql(f"SELECT id FROM encounter_sites WHERE player_id='{who}'") == []
    assert s.ask("POST", path + "start-room", who, {})[0] == 404
    assert turns(who) == 1000
    print("chest settled once after decay rewrote the site")


def order(s):
    """Compare the ordered keys of the site, manual response and JSONB history."""
    who, path = site(534)
    site_row = s.ask("GET", "/api/v1/combat/sites", who)[1]["encounterSites"][0]
    assert s.ask("POST", path + "start-room", who, {})[0] == 200
    for _ in range(100):
        status, reply, _ = s.ask("POST", path + "round", who, {})
        assert status == 200
        if reply["outcome"] != "ongoing":
            break
    assert reply["siteCleared"]
    attack = reply["roundLog"]["phases"]["playerAttacks"][0]
    log_id = player(9001)
    loot = [{"itemTemplateId": "unknown", "quantity": 1, "rarity": "common", "itemName": "Tail"}]
    result = {"source": "zone_combat", "outcome": "victory", "log": [{"actor": "combatantA", "round": 1,
              "combatantAAction": "light_attack", "actionId": "light_attack", "combatantAStaminaAfter": 12,
              "staminaAfter": 12, "manaCost": 0, "staminaCost": 0, "actionName": "Light Attack"}],
              "rewards": {"loot": loot}, "chestReward": {"loot": loot}}
    sql(f"""INSERT INTO activity_logs(id,player_id,activity_type,turns_spent,result)
        VALUES ('{log_id}','{who}','combat',50,'{json.dumps(result)}')""")
    summary = s.ask("GET", "/api/v1/combat/logs", who)[1]["logs"][0]
    combat = s.ask("GET", "/api/v1/combat/logs/" + log_id, who)[1]["combat"]
    entry = list(combat["log"][0])
    assert combat["log"][0]["staminaCost"] == 10 and combat["log"][0]["staminaAfter"] == 12
    actual = (list(site_row["currentRoomMobs"][0]), list(reply), list(attack)[7:11], list(summary)[9:11],
              list(combat["rewards"]["loot"][0]), list(combat["chestReward"]["loot"][0]), entry)
    expected = (["slot", "name", "prefix", "role", "hp", "maxHp"],
                ["roundNumber", "roundLog", "mobStates", "playerState", "outcome", "defeated", "roomCleared",
                 "siteCleared", "chestReward", "skillXpGrants", "fleeResult", "respawnedTo", "stateUpdates"],
                ["hitChance", "hitRollValue", "attackerHitScore", "defenderAvoidScore"], ["roundCount", "xpGained"],
                list(loot[0]), list(loot[0]), sorted(result["log"][0], key=lambda k: (len(k), k)))
    assert actual == expected, actual
    print("Site, manual round, log list and log detail field order passed")


def routes(names):
    prepare()
    proxy = Proxy()
    with server("./standstill", proxy.url, WORKERS=4) as s:
        # One address per player, as in the storm trial. One address alone may send 120 requests and begin 30 fights in a minute.
        send = s.send
        s.send = lambda method, path, who=None, *more, headers=(), **options: send(method, path, who, *more, **options,
            headers={"x-forwarded-for": f"192.0.2.{int((who or '0')[-12:], 16) % 250 + 1}", **dict(headers)})
        for test in (contest, adjacent, pending_round, manual, lost, plans, refusals, season_tiers, old_bottles, spawned, spiderling, gone, views, wounded,
                     returning, giant, exhausted, order, ranks, expired_room, slow_training, training_prefix, room_stats, negative_xp, long_room,
                     tick_sources, duplicate_wounds, empty_targets, wilds):
            if not names or test.__name__ in names:
                test(s, proxy) if test is lost else test(s)
                print("ok", test.__name__, flush=True)


def fighters(settle):
    who = player(1)
    sql(f"""
        INSERT INTO zones(id,name,travel_cost,is_starter) VALUES ('field','Field',1,false),('town','Town',1,false),('start','Start',1,true);
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('mouse','Mouse','field',8,8,0,0,1,2,12);
        INSERT INTO player_skills(id,player_id,skill_type,level,xp) VALUES ('s','{who}','magic',2,80);
        INSERT INTO combat_templates(id,player_id,name,is_active,updated_at) VALUES ('plan','{who}','Plan',false,now());
        INSERT INTO combat_template_slots(id,template_id,sort_order,action_id)
            VALUES ('second','plan',2,'use_hp_potion'),('first','plan',1,'defend');
        INSERT INTO item_templates(id,name,item_type,required_skill,base_stats)
            VALUES ('wand','Wand','weapon','magic','{{"magicPower":5}}');
        INSERT INTO item_templates(id,name,item_type,stackable,consumable_effect)
            VALUES ('bottle','Bottle','consumable',true,'{{"type":"heal_percent","value":0.25}}');
        INSERT INTO items(id,template_id,owner_id,quantity,in_stash)
            VALUES ('weapon','wand','{who}',1,false),('potion','bottle','{who}',2,false),('spare','bottle','{who}',4,true);
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{who}','main_hand','weapon');
        INSERT INTO drop_tables(id,mob_template_id,item_template_id,drop_chance)
            VALUES ('one','mouse','wand',1),('two','mouse','bottle',1);
    """)
    subprocess.run(["bin/fighter_trial", "settle" if settle else "read"], check=True, timeout=60)
    assert sql(f"SELECT kills FROM player_bestiary WHERE player_id='{who}'") == [[str(2 + settle)]]
    assert sql(f"SELECT kills FROM player_bestiary_prefixes WHERE player_id='{who}'") == [[str(1 + settle)]]
    assert sql("SELECT quantity FROM items WHERE id='potion'") == [[str(2 + 3 * settle)]]
    assert sql("SELECT quantity FROM items WHERE id='spare'") == [["4"]]
    assert sql(f"SELECT count(*) FROM items WHERE owner_id='{who}'") == [[str(3 + 2 * settle)]]
    if settle:
        assert sql("SELECT xp FROM player_skills WHERE id='s'") == [["92"]]
        assert sql("SELECT count(*) FROM player_stats WHERE total_deaths>0") == [["0"]]
    print("fighters passed", "with settlement, a full bag and lost fights" if settle else "reads and bestiary")


if __name__ == "__main__":
    assert sql("SELECT current_database()") == [["pocketrealm_parity"]]
    if "routes" in sys.argv:
        routes(sys.argv[2:])
    else:
        fighters("settle" in sys.argv)
