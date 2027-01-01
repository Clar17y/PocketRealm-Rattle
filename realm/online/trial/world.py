"""World transaction trials in the closed lab. Run world.py ground for the shared service."""
import subprocess
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import count

from check import Proxy, Session, player, put, receipts, server, sql, token, turns, waits, warm_visit


def ground():
    who = player(1)
    sql(f"""
        INSERT INTO seasons(id,name,starts_at,ends_at) VALUES ('season','Winter','2026-01-01','2027-01-01');
        INSERT INTO zones(id,name,season_id,travel_cost,turns_to_explore)
        VALUES ('glade','Glade',NULL,5,12),('winter','Glade','season',5,NULL);
        INSERT INTO player_zone_explorations(id,player_id,zone_id,turns_explored) VALUES ('visit','{who}','glade',3);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
        VALUES ('wolves','Wolves','Den','Den','Den'), ('bears','Bears','Cave','Cave','Cave');
        INSERT INTO encounter_sites(id,player_id,zone_id,mob_family_id,name,size,mobs,discovered_at)
        VALUES ('empty','{who}','glade','wolves','Empty','small','{{}}','2026-06-17 08:00'),
               ('den','{who}','glade','wolves','Den','small','{{"mobs":[
                {{"slot":0,"mobTemplateId":"a","role":"trash","status":"alive"}},
                {{"slot":1,"mobTemplateId":"b","role":"elite","status":"alive"}},
                {{"slot":2,"mobTemplateId":"c","role":"trash","status":"alive"}}]}}','2026-06-17 08:00');
        INSERT INTO item_templates(id,name,item_type,stackable)
        VALUES ('pelt','Wolf Pelt','resource',true),('helm','Helm','armor',false),('sword','Sword','weapon',false);
        INSERT INTO items(id,template_id,owner_id,quantity,in_stash) VALUES ('stashed','pelt','{who}',11,true);
        INSERT INTO chest_drop_tables(id,mob_family_id,zone_id,chest_rarity,item_template_id,drop_chance,min_quantity,max_quantity)
        VALUES ('pelts','wolves',NULL,'uncommon','pelt',1,3,3),('helmets','bears','glade','common','helm',1,1,1);
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,is_advanced,mob_family_id,turn_cost,materials,xp_reward)
        VALUES ('smith','smithing',1,'sword',true,'bears',1,'[]',1);
    """)
    subprocess.run(["./bin/ground_trial"], check=True, timeout=70)
    assert sql(f"SELECT id,mobs->'mobs'->0->>'status' FROM encounter_sites WHERE player_id='{who}'") == [["den", "decayed"]]
    assert sql(f"SELECT recipe_id FROM player_recipes WHERE player_id='{who}'") == [["smith"]]
    assert sql(f"SELECT template_id,count(*) FROM items WHERE owner_id='{who}' AND NOT in_stash GROUP BY 1 ORDER BY 1") == [
        ["helm", "2"], ["pelt", "1"], ["sword", "1"]]
    assert sql(f"SELECT quantity FROM items WHERE owner_id='{who}' AND template_id='pelt' ORDER BY in_stash") == [["6"], ["11"]]
    print("ground passed, five transactions including an existing stack in a full bag")


A, B = player(1), player(2)
NOW = "TIMESTAMP '2026-06-17 12:00'"
ZONE = player(210)
NODE = player(211)
MOUSE = player(243)


def meadow():
    sql(f"""
        INSERT INTO zones(id,name,zone_type,travel_cost,turns_to_explore)
        VALUES ('{ZONE}','Meadow','wild',10,20000);
        INSERT INTO resource_nodes(id,zone_id,resource_type,skill_required,base_yield,discovery_chance)
        VALUES ('{NODE}','{ZONE}','copper_ore','mining',1,0.1);
        INSERT INTO item_templates(id,name,item_type,stackable) VALUES ('copper','Copper Ore','resource',true);
    """)
    for i, who in enumerate((A, B)):
        put(who, 10000, last=NOW)
        sql(f"""
            UPDATE players SET current_zone_id='{ZONE}', tutorial_step=0, current_hp=50, is_recovering=false WHERE id='{who}';
            INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at)
            VALUES ('miner{i}','{who}','mining',{NOW}) ON CONFLICT (player_id,skill_type) DO NOTHING;
            INSERT INTO player_zone_discoveries(id,player_id,zone_id) VALUES ('seen{i}','{who}','{ZONE}');
            INSERT INTO player_resource_nodes(id,player_id,resource_node_id,remaining_capacity,discovered_at)
            VALUES ('{player(220 + i)}','{who}','{NODE}',100,{NOW} - interval '20 hours'),
                ('{player(230 + i)}','{who}','{NODE}',13,{NOW} - interval '21 hours');
        """)


def tutorial(who, gained=0):
    """The next exploration meets one Field Mouse at turn 50. The fight looks both names up in the game's own list."""
    sql(f"""
        UPDATE zones SET name='Forest Edge' WHERE id='{ZONE}';
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
        VALUES ('{MOUSE}','Field Mouse','{ZONE}',1,1,0,0,1,1,4);
        INSERT INTO player_skills(id,player_id,skill_type,daily_xp_gained,last_xp_reset_at)
        VALUES ('blade','{who}','melee',{gained},{NOW});
        UPDATE players SET tutorial_step=6,last_hp_regen_at={NOW} WHERE id='{who}';
    """)


def trip(one, number, turns, who=A, **choice):
    """The number decides the dice, and the address too, because each address has 30 trips a minute."""
    status, data, _ = one.ask("POST", "/api/v1/exploration/start", who, {"zoneId": ZONE, "turns": turns, **choice},
                              headers={"x-request-id": player(1000 + number), "x-forwarded-for": f"192.0.2.{number % 250}"})
    assert status == 200, (status, data.get("error", {}).get("code"))
    return data


def together(one, request):
    group = (A, A, B, B)
    barrier = threading.Barrier(len(group), timeout=20)

    def run(who):
        barrier.wait()
        status, data, _ = request(one, who)
        assert status == 200, (status, data.get("error", {}).get("code"))
        return data

    with ThreadPoolExecutor(len(group)) as pool:
        return list(pool.map(run, group))


def order():
    """Object order is visible on the wire even when replay compares by key."""
    meadow()
    tutorial(A)
    sql(f"""INSERT INTO player_quests(id,player_id,quest_key,cadence,target_value,current_value,reward_amount,status,assigned_at,expires_at)
        VALUES ('quest','{A}','explore_turns','daily',500,0,4,'active',{NOW},{NOW}+interval '1 day')""")
    with server("./standstill", WORKERS=2) as one:
        zone = one.ask("GET", "/api/v1/zones", A)[1]["zones"][0]
        data = trip(one, 4, 100)
        details = data["events"][0]["details"]
        status, mine, _ = one.ask("POST", "/api/v1/gathering/mine", B, {"playerNodeId": player(221), "turns": 60})
        assert status == 200
    actual = list(zone)[-3:], list(data)[-2:], list(details), list(mine["stateUpdates"])
    expected = (["trackableMobFamilies", "prospectableResourceNodes", "exploration"], ["questProgress", "stateUpdates"],
                ["mobTemplateId", "mobName", "mobPrefix", "mobDisplayName", "outcome", "playerMaxHp", "mobMaxHp",
                 "playerHpRemaining", "xp", "loot", "durabilityLost", "eventModifiers", "combatLogId"],
                ["inventoryAdded", "skills", "characterProgression", "resources", "inventoryUsedSlots", "materialTotals"])
    assert actual == expected, actual
    print("Zone, exploration and mining field order passed")


def crowd():
    """A hundred simultaneous long trips in a zone with monsters, and the events page alongside."""
    meadow()
    sql(f"""
        UPDATE zones SET name='Forest Edge' WHERE id='{ZONE}';
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
        VALUES ('{MOUSE}','Field Mouse','{ZONE}',1,1,0,0,1,1,1);
        UPDATE players SET current_zone_id='{ZONE}', tutorial_step=0, current_hp=100, last_hp_regen_at={NOW},
            attributes='{{"strength":40}}' WHERE id<='{player(100)}';
        UPDATE turn_banks SET current_turns=10000,last_regen_at={NOW} WHERE player_id<='{player(100)}';
        INSERT INTO player_zone_discoveries(id,player_id,zone_id)
            SELECT id,id,'{ZONE}' FROM players WHERE id>'{B}' AND id<='{player(100)}';
        INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at)
            SELECT id,id,'melee',{NOW} FROM players WHERE id<='{player(100)}';
        INSERT INTO rattle.cooldowns(subject,until_ms) VALUES ('events:scheduler',1781697660000);
    """)
    gate = threading.Barrier(102, timeout=30)
    with server("./standstill", WORKERS=24) as one:
        def run(i):
            gate.wait()
            if not i:
                return one.ask("GET", "/api/v1/events", player(101))
            return one.ask("POST", "/api/v1/exploration/start", player(i), {"zoneId": ZONE, "turns": 2500},
                           headers={"x-request-id": player(1000 + i), "x-forwarded-for": f"192.0.2.{i}"})

        with ThreadPoolExecutor(101) as pool:
            page, *trips = [pool.submit(run, i) for i in range(101)]
            start = time.monotonic()
            gate.wait()
            answers = [job.result() for job in trips]
            elapsed = time.monotonic() - start
            status, _, seconds = page.result()
    codes = Counter(r[0] for r in answers)
    print(f"{codes} in {elapsed:.3f}s, {codes[200]/elapsed:.2f} successful trips/s, events {status} in {seconds:.3f}s")
    assert codes == {200: 100} and status == 200
    assert all(data["turns"]["spent"] == 2500 and not data["aborted"] for _, data, _ in answers)
    assert sql("SELECT count(*) FROM turn_banks WHERE current_turns=7500") == [["100"]]
    assert sql("SELECT count(DISTINCT player_id),count(*) FROM activity_logs WHERE activity_type='exploration'") == [["100", "100"]]
    fights = sum(e["type"] == "ambush_victory" for _, data, _ in answers for e in data["events"])
    events = sum(e["type"] == "event_discovery" for _, data, _ in answers for e in data["events"])
    assert fights > 100 and 0 < events <= 2, (fights, events)
    assert sql("SELECT count(*),count(DISTINCT effect_type) FROM world_events WHERE status='active'") == [[str(events)] * 2]
    print(f"{fights} victories and {events} distinct discoveries")


def page():
    """A read of the events page does not queue behind an administrator holding the spawn key."""
    sql("""UPDATE accounts SET role='admin' WHERE id='account-4';
        INSERT INTO rattle.cooldowns(subject,until_ms) VALUES ('events:scheduler',1781697660000)""")
    with server("./standstill", WORKERS=4) as one, ThreadPoolExecutor(1) as pool:
        one.tokens[player(4)] = token(player(4), accountId="account-4", role="admin")
        holder = Session()
        try:
            holder.ask("BEGIN; SELECT pg_advisory_xact_lock(-21::bigint);")
            cancel = pool.submit(one.ask, "POST", f"/api/v1/admin/events/{player(555)}/cancel", player(4), {})
            waits()
            status, data, _ = one.ask("GET", "/api/v1/events", A, timeout=2)
            assert status == 200 and data["events"] == [] and not cancel.done()
        finally:
            holder.close()
        assert cancel.result()[0] == 404
    print("Events page completed while an administrator waited for the spawn slot")


def parallel():
    """Pause a trip after the clock check. A second trip and the events page must both finish first."""
    wolves()
    sql(f"""INSERT INTO rattle.cooldowns(subject,until_ms) VALUES ('events:scheduler',1781697660000);
        INSERT INTO player_zone_explorations(id,player_id,zone_id,turns_explored) VALUES ('progress','{A}','{ZONE}',0)""")
    with server("./standstill", WORKERS=4) as one, ThreadPoolExecutor(3) as pool:
        warm_visit(one, A)
        holder = Session()
        try:
            holder.ask("BEGIN; SELECT id FROM player_zone_explorations WHERE id='progress' FOR UPDATE;")
            first = pool.submit(trip, one, 1, 100)
            waits()
            assert holder.ask("SELECT pg_try_advisory_xact_lock(-21::bigint);") == ["t"]
            other = pool.submit(one.ask, "POST", "/api/v1/exploration/start", B, {"zoneId": ZONE, "turns": 100},
                                headers={"x-request-id": player(1001)})
            page = pool.submit(one.ask, "GET", "/api/v1/events", player(3))
            assert other.result(timeout=2)[0] == page.result(timeout=2)[0] == 200 and not first.done()
        finally:
            holder.close()
        first.result()
        assert turns(A) == turns(B) == 9900
        # Let the clock run, but keep both spawn cooldowns active so expiry has a fixed set of rows.
        sql(f"""DELETE FROM rattle.cooldowns WHERE subject='events:scheduler';
            INSERT INTO rattle.cooldowns(subject,until_ms) VALUES ('events:boss',1781697660000);
            UPDATE world_events SET status='active',started_at={NOW}-interval '5 minutes',expires_at={NOW} WHERE id='ran'""")
        holder = Session()
        try:
            holder.ask("BEGIN; SELECT pg_advisory_xact_lock(-21::bigint);")
            # With a free slot the first of these rolls starts an event and the second one wakes a boss. See below.
            for seed in (35, 37):
                data = trip(one, seed, 2500)
                assert not any(e["type"] == "event_discovery" for e in data["events"])
            assert sql("SELECT status FROM world_events") == [["active"]]
            assert not sql("SELECT 1 FROM boss_encounters")
            assert not sql("SELECT 1 FROM chat_messages")
            assert not sql("SELECT 1 FROM rattle.cooldowns WHERE subject='events:scheduler'")
        finally:
            holder.close()
        trip(one, 2, 100)
        assert sql("SELECT status FROM world_events WHERE id='ran'") == [["expired"]]
        assert sql("SELECT until_ms FROM rattle.cooldowns WHERE subject='events:scheduler'") == [["1781697660000"]]
        # Expire two events while the minute gate is closed, leaving a future event untouched.
        sql(f"""DELETE FROM chat_messages;
            UPDATE world_events SET status='active' WHERE id='ran';
            INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,expires_at,status,created_by)
            VALUES ('past','mob','lair','Second','Second','hp_down',0,{NOW}-interval '1 hour',{NOW},'active','system'),
                   ('later','mob',NULL,'Later','Later','hp_up',0,{NOW},{NOW}+interval '1 minute','active','system')""")
        trip(one, 3, 100)
        events = sql("SELECT id,status FROM world_events ORDER BY id")
        assert events == [["later", "active"], ["past", "expired"], ["ran", "expired"]], events
        assert sql("SELECT count(*) FROM chat_messages") == [["4"]]
        sql("DELETE FROM world_events")
        event, = [e for e in trip(one, 35, 2500, B)["events"] if e["type"] == "event_discovery"]
        assert sql("SELECT id FROM world_events WHERE type<>'boss'") == [[event["details"]["eventId"]]]
        # Pause the winner after discovering a boss. The same roll for another player must not wait or announce it.
        sql(f"""DELETE FROM world_events; DELETE FROM chat_messages;
            UPDATE accounts SET is_premium=false,premium_expires_at=NULL WHERE id=(SELECT account_id FROM players WHERE id='{B}')""")
        holder = Session()
        try:
            holder.ask("BEGIN; SELECT id FROM player_zone_explorations WHERE id='progress' FOR UPDATE;")
            winner = pool.submit(trip, one, 37, 2500)
            waits()
            assert holder.ask("SELECT pg_try_advisory_xact_lock(-21::bigint);") == ["f"]
            status, data, _ = one.ask("POST", "/api/v1/exploration/start", B, {"zoneId": ZONE, "turns": 2500},
                                      headers={"x-request-id": player(1037)}, timeout=2)
            assert status == 200 and not winner.done() and not any(e["type"] == "event_discovery" for e in data["events"])
        finally:
            holder.close()
        boss, = [e for e in winner.result()["events"] if e["type"] == "event_discovery"]
        assert sql("SELECT id FROM boss_encounters") == [[boss["details"]["bossEncounterId"]]]
        chat = sql("SELECT message FROM chat_messages")
        assert len(chat) == 2, chat
        assert turns(A) == 2200 and turns(B) == 4900
    print("Independent trips and events page, busy slot skipped, next trip caught up")


def nodes():
    meadow()
    with server("./standstill", WORKERS=4) as one:
        warm_visit(one, A, B)
        pages = together(one, lambda s, p: s.ask("GET", "/api/v1/gathering/nodes?page=1&pageSize=1", p))
        for i, page in enumerate(pages):
            assert page["pagination"]["total"] == 1
            item, = page["nodes"]
            assert item["id"] == player(220 + i // 2) and item["remainingCapacity"] == 87 and item["weathered"]
        assert sql("SELECT count(*),sum(remaining_capacity),sum(decayed_capacity) FROM player_resource_nodes") == [["2", "174", "26"]]
        assert turns(A) == turns(B) == 10000
        maps = together(one, lambda s, p: s.ask("GET", "/api/v1/zones", p))
        assert all(m["currentZoneId"] == ZONE and len(m["zones"]) == 1 for m in maps)
        before = receipts()
        for path in ("/api/v1/gathering/nodes?page=1&pageSize=1", "/api/v1/zones"):
            together(one, lambda s, p: s.ask("GET", path, p))
        assert receipts() == before, "a page without news has written"
        for suffix, key, expected in (("", "mobs", 0), ("/bosses", "bosses", 0), ("/expeditions", "themes", 4)):
            status, data, _ = one.ask("GET", "/api/v1/bestiary" + suffix, A)
            assert status == 200 and len(data[key]) == expected, (key, status)
        for p, ident in ((A, player(221)), (B, player(220))):
            status, data, _ = one.ask("POST", "/api/v1/gathering/mine", p, {"playerNodeId": ident, "turns": 60})
            assert status == 404 and data["error"]["code"] == "NOT_FOUND", status
    print("Concurrent nodes and zones, isolation, bestiaries and single decay passed")


def mining():
    meadow()
    with server("./standstill", WORKERS=4) as one:
        # The first signed-in visit queues its own last-active write. Drain it before counting action receipts.
        warm_visit(one, A, B)
        before = receipts()
        results = together(one, lambda s, p: s.ask("POST", "/api/v1/gathering/mine", p,
                           {"playerNodeId": player(220 if p == A else 221), "turns": 60}))
        for who, pair in ((A, results[:2]), (B, results[2:])):
            spent = sum(r["turns"]["spent"] for r in pair)
            quantity = sum(r["results"]["totalYield"] for r in pair)
            assert spent == 120 and turns(who) == 10000 - spent
            assert sql(f"SELECT sum(quantity) FROM items WHERE template_id='copper' AND owner_id='{who}'") == [[str(quantity)]]
            # Mining touches only the requested node. Its older sibling is weathered by the list route.
            assert sql(f"""SELECT remaining_capacity,decayed_capacity FROM player_resource_nodes
                           WHERE player_id='{who}' ORDER BY discovered_at DESC""") == [[str(87 - quantity), "13"], ["13", "0"]]
        assert receipts() == before + 4, (before, receipts())
    print("Concurrent mining debits, grants and remaining capacity passed")


def lost():
    meadow()
    proxy = Proxy()
    with server("./standstill", proxy.url, WORKERS=2) as one:
        # Let the first visit commit before arming the proxy for the exploration itself.
        warm_visit(one, A)
        for index, plan in enumerate(("before", "after"), 1):
            before = receipts()
            probes = proxy.probes
            proxy.plan = plan
            status, data, _ = one.ask("POST", "/api/v1/exploration/start", A, {"zoneId": ZONE, "turns": 2500})
            assert status == 200 and proxy.plan is None, (status, data.get("error", {}).get("code"), proxy.plan)
            assert proxy.probes > probes, (plan, proxy.probes)
            saved, balance = receipts() - before, turns(A)
            assert (saved, balance) == (1, 10000 - 2500 * index), (plan, saved, balance, proxy.probes, data.get("turns"))
            assert sql(f"SELECT count(*),sum(turns_spent) FROM activity_logs WHERE player_id='{A}' AND activity_type='exploration'") == [
                [str(index), str(index * 2500)]]
            assert sql(f"SELECT turns_explored FROM player_zone_explorations WHERE player_id='{A}' AND zone_id='{ZONE}'") == [
                [str(index * 2500)]]
            assert sql(f"SELECT count(*) FROM activity_logs WHERE id='{data['logId']}'") == [["1"]]
            assert turns(B) == 10000
            print(f"2500 turns, disconnect {plan} COMMIT, one debit, log and receipt")
        # With a fight the trip also has something to load and to save.
        tutorial(A)
        for packet in count(1):
            sql(f"UPDATE players SET tutorial_step=6 WHERE id='{A}'")
            before = receipts()
            proxy.plan = A, packet
            status, data, _ = one.ask("POST", "/api/v1/exploration/start", A, {"zoneId": ZONE, "turns": 100})
            assert status == 200, (packet, status, data.get("error", {}).get("code"))
            assert (receipts() - before, turns(A)) == (1, 5000 - 100 * packet), packet
            assert sql(f"""SELECT (SELECT kills FROM player_bestiary WHERE player_id='{A}'),
                count(*) FILTER (WHERE activity_type='combat'),count(*) FILTER (WHERE activity_type='exploration')
                FROM activity_logs WHERE player_id='{A}'""") == [[str(packet), str(packet), str(packet + 2)]], packet
            if proxy.plan:
                break
        assert packet > 4, packet
        print("100 turns with a fight, disconnect with each packet, one debit, kill, log and receipt")


def locked():
    """Wrong fields count only outside a site. A site that is gone is left for good, even by a refusal."""
    meadow()
    sql(f"""
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
        VALUES ('mice','Mice','Nest','Nest','Nest');
        INSERT INTO encounter_sites(id,player_id,zone_id,mob_family_id,name,size,mobs)
        VALUES ('nest','{A}','{ZONE}','mice','Nest','small','{{"mobs":[]}}');
        UPDATE players SET active_encounter_site_id='nest' WHERE id='{A}';
    """)
    with server("./standstill", WORKERS=2) as one:
        warm_visit(one, A)
        before = receipts()

        def refusal(amount):
            status, data, _ = one.ask("POST", "/api/v1/exploration/start", A, {"zoneId": ZONE, "turns": amount})
            return status, data["error"]["code"]

        def site():
            return sql(f"SELECT coalesce(active_encounter_site_id,'none') FROM players WHERE id='{A}'")

        assert refusal(1.5) == refusal(100) == (400, "ENCOUNTER_SITE_LOCKED")
        assert site() == [["nest"]] and receipts() == before
        sql("DELETE FROM encounter_sites WHERE id='nest'")
        assert refusal(1.5) == (400, "VALIDATION_ERROR")
        assert site() == [["none"]] and receipts() == before + 1
        assert refusal(1.5) == (400, "VALIDATION_ERROR") and receipts() == before + 1
        assert turns(A) == 10000
    print("A lockout before wrong fields, and a lost site left by a refusal passed")


def beaten():
    """Every end of a lost ambush. Only a knockout costs recovery and leads home. Only a hurt monster is remembered."""
    meadow()
    tutorial(A)
    home = player(242)
    sql(f"""
        INSERT INTO zones(id,name,zone_type,travel_cost,is_starter) VALUES ('{home}','Haven','town',1,true);
        UPDATE mob_templates SET hp=1000,accuracy=100 WHERE id='{MOUSE}';
    """)
    ends, wounds, before = set(), set(), False
    with server("./standstill", WORKERS=2) as one:
        for i in range(90):
            blow = 20 if i % 3 else 100
            sql(f"""UPDATE players SET tutorial_step=6,current_hp=100,last_hp_regen_at={NOW},gold=1000,is_recovering=false,
                    recovery_cost=NULL,current_zone_id='{ZONE}' WHERE id='{A}';
                    UPDATE mob_templates SET damage_min={blow},damage_max={blow} WHERE id='{MOUSE}';
                    DELETE FROM activity_logs WHERE player_id='{A}'""")
            data = trip(one, i, 100)
            event, = data["events"]
            flee = event["details"]["fleeResult"]
            fallen = flee["outcome"] == "knockout"
            assert event["type"] == "ambush_defeat" and data["aborted"] and data["refundedTurns"] == 50
            assert (flee["remainingHp"] == 0) == (flee["recoveryCost"] is not None) == fallen, flee
            assert ("respawnedTo" in data) == fallen and data.get("respawnedTo", {}).get("townId", home) == home
            row, = sql(f"SELECT current_hp,1000-gold,is_recovering,coalesce(recovery_cost,0),current_zone_id FROM players WHERE id='{A}'")
            assert row == [str(flee["remainingHp"]), str(flee["goldLost"]), "t" if fallen else "f", str(flee["recoveryCost"] or 0),
                           home if fallen else ZONE], (row, flee)
            (left,), = sql(f"""SELECT result->'log'->-1->>'combatantBHpAfter' FROM activity_logs
                               WHERE player_id='{A}' AND result->>'source'='exploration_ambush'""")
            mob = sql(f"SELECT current_hp,max_hp,damaged_at={NOW} FROM persisted_mobs WHERE player_id='{A}'")
            hurt = left != "1000"
            assert mob == ([[left, "1000", "t"]] if hurt else []), (mob, left)
            ends.add(flee["outcome"])
            wounds.add((before, hurt))
            before = hurt
            if len(ends) == 3 and wounds >= {(False, True), (True, True), (True, False)}:
                break
        else:
            raise AssertionError((ends, wounds))
    print("Knockout, wounded and clean escape, and a monster that keeps its wounds until the next fight passed")


def wolves():
    meadow()
    sql(f"""
        INSERT INTO zones(id,name,zone_type,travel_cost) VALUES ('lair','Lair','wild',1);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large) VALUES ('wolves','Wolves','Den','Den','Den');
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward,is_boss,boss_base_hp)
        VALUES ('alpha','Alpha Wolf','lair',50,1,1,1,1,1,1,true,900),('wolf','Wolf','lair',5,1,1,1,1,1,1,false,NULL);
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role) VALUES ('wolves','alpha','boss'),('wolves','wolf','trash');
        INSERT INTO zone_mob_families(zone_id,mob_family_id,min_size,max_size) VALUES ('{ZONE}','wolves','small','small');
        INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,status,created_by)
        VALUES ('ran','mob','lair','Past','Past','hp_up',0,{NOW},'expired','system');
        INSERT INTO item_templates(id,name,item_type,slot,base_stats,stackable,max_durability)
        VALUES ('fang','Wolf Fang','weapon','main_hand','{{"attack":10}}',false,40);
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,soulbound,mob_family_id,turn_cost,materials,xp_reward)
        VALUES ('tooth','weaponsmithing',1,'fang',true,'wolves',1,'[]',1);
    """)


def luck():
    """Repeat the same caches with Luck on the character alone, then on equipment alone."""
    wolves()
    sql(f"""
        INSERT INTO item_templates(id,name,item_type,base_stats) VALUES ('ring','Copper Ring','armor','{{"luck":90}}');
        INSERT INTO items(id,template_id,owner_id) VALUES ('lucky','ring','{A}');
    """)
    with server("./standstill", WORKERS=2) as one:
        def awards():
            put(A, 10000, last=NOW)
            sql("DELETE FROM items WHERE template_id='fang'")
            pieces = [cache["soulboundItem"]["rarity"] for number in range(4)
                      for cache in trip(one, number, 2500)["hiddenCaches"]]
            assert sql("SELECT rarity FROM items WHERE template_id='fang' ORDER BY rarity") == [[r] for r in sorted(pieces)]
            return pieces
        plain = awards()
        sql(f"""UPDATE players SET attributes='{{"luck":90}}' WHERE id='{A}'""")
        character = awards()
        sql(f"""UPDATE players SET attributes='{{}}' WHERE id='{A}';
            INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{A}','ring','lucky')""")
        gear = awards()
        assert plain == gear == ["common", "rare", "common", "common", "rare"], (plain, gear)
        # The first trip finds two caches. The bonus of the first one takes dice, so the second one is another draw.
        assert character == ["uncommon", "uncommon", "common", "uncommon", "epic"], character
    print("Rarities without Luck, with character Luck and with gear Luck", plain, character, gear)


def found():
    """A long trip wakes a boss or starts an event of its zone between two fights, with the rows and messages that belong to it.
    Without gems in the zone every hidden cache holds the soulbound weapon of its family."""
    wolves()
    sql(f"""UPDATE zones SET name='Forest Edge' WHERE id='{ZONE}';
            INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('{MOUSE}','Field Mouse','{ZONE}',1,1,0,0,1,1,1);
            INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) VALUES ('blade','{A}','melee',{NOW});
            UPDATE players SET attributes='{{"strength":40}}',last_hp_regen_at={NOW} WHERE id='{A}'""")
    seen, fangs, kept, won = {}, [], [], 0

    def emptied():
        """Takes the unused weapons out of the bag, which has room for 24, and gives their rarities."""
        return sql(f"""WITH gone AS (DELETE FROM items WHERE owner_id='{A}' AND template_id='fang'
                           AND current_durability=40 AND max_durability=40 RETURNING rarity) SELECT rarity FROM gone""")

    with server("./standstill", WORKERS=2) as one:
        for i in range(100, 900):
            if i % 4 == 0:
                put(A, 10000, last=NOW)
                kept += emptied()
            sql(f"UPDATE players SET current_hp=100 WHERE id='{A}'")
            data = trip(one, i, 2500)
            fights = [e["turn"] for e in data["events"] if e["type"] == "ambush_victory"]
            won += len(fights)
            for cache in data["hiddenCaches"]:
                fang = cache["soulboundItem"]
                turn = cache["turnOccurred"]
                said = [e["description"] for e in data["events"] if e["type"] == "hidden_cache" and e["turn"] == turn]
                article = "an" if fang["rarity"] in ("uncommon", "epic") else "a"
                assert said == [f"You found a hidden cache containing {article} {fang['rarity']} Wolf Fang! ()"] and cache["loot"] == [], said
                fangs.append(fang["rarity"])
            events = [e for e in data["events"] if e["type"] == "event_discovery"]
            if not events:
                continue
            event, = events
            details = event["details"]
            row, = sql(f"""SELECT title,description,type,created_by,status,zone_id,extract(epoch FROM expires_at-started_at)::int
                           FROM world_events WHERE id='{details["eventId"]}'""")
            chat = sql("SELECT channel_id,message FROM chat_messages WHERE message_type='system' ORDER BY 1")
            title, about = row[:2]
            assert details["eventTitle"] == title and row[3:6] == ["player_discovery", "active", ZONE], row
            if row[2] == "boss":
                assert title == "Alpha Wolf Awakens" and about == "A powerful Alpha Wolf has appeared in Forest Edge!" and row[6] == "", row
                assert details["bossMobName"] == "Alpha Wolf" and event["description"] == (
                    f"You discovered a boss: **{title}** \u2014 a powerful Alpha Wolf has appeared in Forest Edge!")
                raid = sql("SELECT id,event_id,mob_template_id,current_hp,max_hp,base_hp,status,round_number FROM boss_encounters")
                assert raid == [[details["bossEncounterId"], details["eventId"], "alpha", "900", "900", "900", "waiting", "0"]], raid
                assert chat == [["world", f"A boss has appeared in Forest Edge: {title}!"],
                                [f"zone:{ZONE}", "Alpha Wolf has awakened! Rally adventurers to defeat it."]], chat
            else:
                assert row[6] == "21600" and event["description"] == f"You triggered a world event: **{title}** \u2014 {about}", row
                assert chat == [["world", f"New event in Forest Edge: {title} \u2014 {about}"]], chat
            if fights and fights[0] < event["turn"] < fights[-1]:
                seen[row[2] == "boss"] = i
            sql("DELETE FROM world_events WHERE id<>'ran'; DELETE FROM chat_messages")
            if len(seen) == 2:
                break
    assert len(seen) == 2, seen
    kept += emptied()
    assert fangs and sorted(fangs) == sorted(r for r, in kept), (fangs, kept)
    kills = sql(f"SELECT kills FROM player_bestiary WHERE player_id='{A}' AND mob_template_id='{MOUSE}'")
    assert kills == [[str(won)]], (kills, won)
    print("A boss, an event,", len(fangs), "caches with a soulbound weapon and", won, "fights passed, trips", seen)


def chosen():
    """A chosen tier and a tracked family. Below the highest tier a trip explores nothing and finds no site of a family
    from above, but an ambush can come from the next tier. The trip that reaches the zone's goal opens its last exit."""
    meadow()
    mice, spiders = player(250), player(251)
    sql(f"""
        UPDATE zones SET name='Forest Edge',exploration_tiers='{{"1":0,"2":10}}' WHERE id='{ZONE}';
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward,exploration_tier)
        VALUES ('mouse','Field Mouse','{ZONE}',1,1,0,0,1,1,1,1),('spinner','Web Spinner','{ZONE}',1,1,0,0,1,1,1,2);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
        VALUES ('{mice}','Mice','Nest','Nest','Nest'),('{spiders}','Spiders','Web','Web','Web');
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role)
        VALUES ('{mice}','mouse','trash'),('{spiders}','spinner','trash');
        INSERT INTO zone_mob_families(zone_id,mob_family_id,min_size,max_size)
        VALUES ('{ZONE}','{mice}','small','small'),('{ZONE}','{spiders}','small','small');
        INSERT INTO player_zone_explorations(id,player_id,zone_id,turns_explored) VALUES ('half','{A}','{ZONE}',10000);
        INSERT INTO player_bestiary(player_id,mob_template_id,kills) VALUES ('{A}','mouse',1);
        INSERT INTO zones(id,name,zone_type,travel_cost) VALUES ('lair','Lair','wild',1);
        INSERT INTO zone_connections(id,from_zone_id,to_zone_id) VALUES ('path','{ZONE}','lair');
        INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) VALUES ('blade','{A}','melee',{NOW});
    """)
    paused = {"requestedTier": 2, "effectiveTier": 1,
              "reason": "Tracking Mice uses Outskirts enemies here, so zone exploration progress is paused."}
    choices = (({"tier": 1}, 0, None), ({"tier": 1, "trackingFamilyId": mice}, 0, None),
               ({"tier": 2, "trackingFamilyId": mice}, 0, paused), ({"tier": 2}, 2500, None))
    met, explored = [], 10000
    with server("./standstill", WORKERS=2) as one:
        for number in range(24):
            choice, gained, reason = choices[number // 6]
            put(A, 10000, last=NOW)
            sql(f"UPDATE players SET current_hp=100,last_hp_regen_at={NOW} WHERE id='{A}'")
            data = trip(one, number, 2500, **choice)
            assert not data["aborted"] and data.get("explorationProgressPaused") == reason, data.get("explorationProgressPaused")
            assert data["explorationProgress"]["turnsExplored"] == explored + gained
            full = explored < 20000 <= explored + gained
            exits = [e["description"] for e in data["events"] if e["type"] == "zone_exit"]
            assert exits == ["Zone fully explored! You discovered Lair."] * full and data["zoneExitDiscovered"] == full, exits
            # The row stops at the zone's goal, the answer doesn't.
            explored = min(20000, explored + gained)
            assert sql(f"SELECT turns_explored FROM player_zone_explorations WHERE player_id='{A}'") == [[str(explored)]]
            if number % 6 == 0:
                met.append(set())
            for event in data["events"]:
                if event["type"] in ("ambush_victory", "encounter_site"):
                    details = event["details"]
                    met[-1].add(details.get("mobFamilyName") or details["mobName"].split()[-1])
    assert met == [{"Mice", "Mouse", "Spinner"}] * 3 + [{"Mice", "Mouse", "Spinner", "Spiders"}], met
    assert sql(f"SELECT count(*) FROM player_zone_discoveries WHERE player_id='{A}' AND zone_id='lair'") == [["1"]]
    print("A chosen tier, a tracked family, a paused and a complete exploration passed")


def families():
    """Two families live in one zone. A draw means the family whose row is stored first, whatever the order of the families."""
    meadow()
    sql(f"""
        UPDATE zones SET name='Forest Edge' WHERE id='{ZONE}';
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
        VALUES ('mouse','Field Mouse','{ZONE}',1,1,0,0,1,1,1);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
        VALUES ('mice','Mice','Nest','Nest','Nest'),('rats','Rats','Nest','Nest','Nest');
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role) VALUES ('mice','mouse','trash'),('rats','mouse','trash');
        INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at)
        VALUES ('blade','{A}','melee',{NOW}),('sword','{B}','melee',{NOW});
        UPDATE players SET current_hp=100,last_hp_regen_at={NOW} WHERE id IN ('{A}','{B}');
    """)
    with server("./standstill", WORKERS=2) as one:
        def sites(who, *stored):
            rows = ",".join(f"('{ZONE}','{family}','small','small')" for family in stored)
            sql(f"DELETE FROM zone_mob_families; INSERT INTO zone_mob_families(zone_id,mob_family_id,min_size,max_size) VALUES {rows}")
            return [event["details"]["mobFamilyName"] for number in range(3)
                    for event in trip(one, number, 2500, who)["events"] if event["type"] == "encounter_site"]
        found = sites(A, "mice", "rats"), sites(B, "rats", "mice")
    other = {"Mice": "Rats", "Rats": "Mice"}
    assert set(found[0]) == set(other) and found[1] == [other[name] for name in found[0]], found
    print("The stored order of a zone's families decides", len(found[0]), "sites")


def laden():
    """What finds no place in the backpack on a road waits in one session, however many fights it came from."""
    meadow()
    tutorial(A)
    there = player(243)
    sql(f"""
        UPDATE zones SET travel_cost=200 WHERE id='{ZONE}';
        INSERT INTO zones(id,name,zone_type,travel_cost) VALUES ('{there}','Lair','wild',1);
        INSERT INTO zone_connections(id,from_zone_id,to_zone_id) VALUES ('path','{ZONE}','{there}');
        INSERT INTO player_zone_discoveries(id,player_id,zone_id) VALUES ('known','{A}','{there}');
        INSERT INTO item_templates(id,name,item_type,stackable) VALUES
        ('stone','Stone','resource',false),('tail','Tail','resource',true),('fang','Fang','weapon',false);
        INSERT INTO items(id,owner_id,template_id) SELECT 'stone'||n,'{A}','stone' FROM generate_series(1,24) n;
        INSERT INTO drop_tables(id,mob_template_id,item_template_id,drop_chance) VALUES
        ('d1','{MOUSE}','tail',1),('d2','{MOUSE}','fang',1);
        UPDATE players SET current_hp=100 WHERE id='{A}';
    """)
    # Count statements, including one-row inserts. Keep no query text or player data.
    sql("""
        CREATE TABLE road_batches (fights bigint, sends_rows boolean);
        CREATE FUNCTION count_road_batch() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            INSERT INTO road_batches SELECT count(*),position('RETURNING' in upper(current_query())) > 0
                FROM batch WHERE activity_type='combat' HAVING count(*) > 0;
            RETURN NULL;
        END $$;
        CREATE TRIGGER road_batch AFTER INSERT ON activity_logs REFERENCING NEW TABLE AS batch
            FOR EACH STATEMENT EXECUTE FUNCTION count_road_batch();
    """)
    try:
        with server("./standstill", WORKERS=2) as one:
            status, data, _ = one.ask("POST", "/api/v1/zones/travel", A, {"zoneId": there}, headers={"x-request-id": player(3)})
        batches = sql("SELECT fights,sends_rows FROM road_batches")
    finally:
        sql("DROP TRIGGER road_batch ON activity_logs; DROP FUNCTION count_road_batch(); DROP TABLE road_batches;")
    assert status == 200 and not data["aborted"] and data["zone"]["id"] == there, (status, data.get("error", {}).get("code"))
    fights = len(data["events"])
    assert fights > 1 and {e["type"] for e in data["events"]} == {"ambush_victory"}, data["events"]
    assert batches == [[str(fights), "f"]], batches
    assert sql(f"""SELECT count(DISTINCT id) FROM activity_logs WHERE player_id='{A}' AND activity_type='combat'
                   AND turns_spent=0 AND created_at={NOW} AND result->>'source'='travel_ambush'
                   AND result->>'outcome'='victory' AND jsonb_array_length(result->'log') > 0""") == [[str(fights)]]
    waiting = sql(f"""SELECT i->>'templateId',count(*),sum((i->>'quantity')::integer) FROM rattle.pending_loot,
                      jsonb_array_elements(items) i WHERE session_id='{data["pendingLootSessionId"]}' GROUP BY 1 ORDER BY 1""")
    assert waiting == [["fang", str(fights), str(fights)], ["tail", "1", str(fights)]], (waiting, fights)
    assert sql(f"SELECT count(*) FROM items WHERE owner_id='{A}'") == [["24"]]
    print("The loot of", fights, "fights on a road waits in one session")


def guarded():
    """An exploration counts the defence scroll, rounded down, but not the defence of the guild. A damage scroll is used up
    without any effect on the strikes. A road counts only the guild."""
    meadow()
    tutorial(A)
    there = player(243)
    # Both fights must start at the same draw. Otherwise the first trip alone rolls for ambient events.
    sql(f"""
        INSERT INTO rattle.cooldowns(subject,until_ms)
        VALUES ('events:scheduler', (extract(epoch FROM {NOW} + interval '1 minute') * 1000)::bigint);
        UPDATE mob_templates SET hp=300,accuracy=60,damage_max=2 WHERE id='{MOUSE}';
        INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) VALUES ('other','{B}','melee',{NOW});
        UPDATE player_skills SET level=50 WHERE skill_type='melee';
        UPDATE players SET tutorial_step=6,current_hp=100,last_hp_regen_at={NOW} WHERE id IN ('{A}','{B}');
        INSERT INTO guilds(id,name,tag,leader_id,tax_rate,specialization,level)
        VALUES ('guards','Guards','GRD','{A}',0,'warfare',40);
        INSERT INTO guild_members(guild_id,player_id,last_active_at) VALUES ('guards','{A}',{NOW}),('guards','{B}',{NOW});
        INSERT INTO item_templates(id,name,item_type,slot,tier,required_level,base_stats)
        VALUES ('scales','Naga Scale Armour','armor','chest',5,30,'{{"armor":18,"dodge":5}}');
        INSERT INTO items(id,template_id,owner_id) VALUES ('mail1','scales','{A}'),('mail2','scales','{B}');
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{A}','chest','mail1'),('{B}','chest','mail2')
        ON CONFLICT (player_id,slot) DO UPDATE SET item_id=EXCLUDED.item_id;
        INSERT INTO shop_items(id,key,name,description,cost,category) VALUES ('scroll','scroll','Scroll','',30,'buff');
        INSERT INTO player_buffs(id,player_id,buff_type,remaining_uses,bonus_value,shop_item_id) VALUES
        ('b1','{A}','combat_damage',1,0.5,'scroll'),('b2','{A}','combat_defence',1,0.1,'scroll'),
        ('b3','{A}','durability_shield',1,1,'scroll');
        INSERT INTO zones(id,name,zone_type,travel_cost) VALUES ('{there}','Lair','wild',1),('home','Haven','town',1);
        UPDATE players SET home_town_id='home' WHERE id IN ('{A}','{B}');
        INSERT INTO zone_connections(id,from_zone_id,to_zone_id) VALUES ('path','{ZONE}','{there}');
        INSERT INTO player_zone_discoveries(id,player_id,zone_id) VALUES ('known','{B}','{there}');
    """)
    scrolls = ["Combat Power Scroll", "Iron Skin Scroll", "Durability Shield Scroll"]
    strikes = []
    with server("./standstill", WORKERS=2) as one:
        for who, defence, shown in ((A, 19, scrolls), (B, 18, [])):
            status, data, _ = one.ask("POST", "/api/v1/exploration/start", who, {"zoneId": ZONE, "turns": 100},
                                      headers={"x-request-id": player(1)})
            assert status == 200, (status, data.get("error", {}).get("code"))
            event, = data["events"]
            details = event["details"]
            assert [b["title"] for b in details["eventModifiers"]] == shown and (details["durabilityLost"] == []) == (who == A)
            log = f"""FROM activity_logs,jsonb_array_elements(result->'log') WITH ORDINALITY t(e,n)
                      WHERE player_id='{who}' AND activity_type='combat' AND e ? 'rawDamage' AND e->>'actor'="""
            assert sql(f"SELECT DISTINCT e->>'targetDefence' {log}'combatantB'") == [[str(defence)]]
            strikes.append(sql(f"SELECT e->>'rawDamage' {log}'combatantA' ORDER BY n"))
        assert strikes[0] == strikes[1] and len(strikes[0]) > 3, strikes
        assert sql("SELECT count(*) FROM player_buffs") == [["0"]]
        # The road takes 200 turns, so that several monsters come.
        sql(f"UPDATE zones SET travel_cost=200 WHERE id='{ZONE}'")
        status, data, _ = one.ask("POST", "/api/v1/zones/travel", B, {"zoneId": there}, headers={"x-request-id": player(3)})
        assert status == 200 and data["events"], (status, data.get("error", {}).get("code"))
        hits = {e["targetDefence"] for event in data["events"] for e in event["details"]["log"]
                if e["actor"] == "combatantB" and "rawDamage" in e}
        assert hits == {19}, hits
        # A shield for one fight stays on show for the whole trip of somebody who wears nothing.
        sql(f"""
            DELETE FROM player_equipment WHERE player_id='{A}';
            UPDATE players SET tutorial_step=0 WHERE id='{A}';
            UPDATE mob_templates SET hp=1,accuracy=1,damage_max=1 WHERE id='{MOUSE}';
            INSERT INTO player_buffs(id,player_id,buff_type,remaining_uses,bonus_value,shop_item_id)
            VALUES ('b4','{A}','durability_shield',1,1,'scroll');
        """)
        fights = [e["details"] for e in trip(one, 1, 2500)["events"] if e["type"].startswith("ambush")]
        assert len(fights) > 1 and all([b["title"] for b in d["eventModifiers"]] == scrolls[2:] for d in fights), len(fights)
    print("Scrolls and the guild count where the original counts them:", len(strikes[0]), "equal strikes")


def negative_xp(program="./standstill"):
    """An invalid reward must not prevent the guided ambush or grant experience."""
    meadow()
    tutorial(A)
    sql(f"UPDATE mob_templates SET xp_reward=-10 WHERE id='{MOUSE}'")
    with server(program, WORKERS=2) as one:
        event, = trip(one, 4, 100)["events"]
    assert event["type"] == "ambush_victory", event
    assert event["details"]["xp"] == 0, "ambush XP"
    assert sql(f"""SELECT result->'rewards'->>'xp' FROM activity_logs
                   WHERE id='{event["details"]["combatLogId"]}' AND result->>'source'='exploration_ambush'""") == [["0"]]
    assert sql(f"SELECT sum(xp) FROM player_skills WHERE player_id='{A}'") == [["0"]]
    print("Negative ambush reward gave zero XP")


def journey():
    """Check guided combat at the daily cap, then a paid road knockout and its recovery guard."""
    meadow()
    tutorial(A, gained=7000)
    home = player(242)
    sql(f"""
        INSERT INTO zones(id,name,zone_type,travel_cost,is_starter) VALUES ('{home}','Haven','town',1,true);
        INSERT INTO zone_connections(id,from_zone_id,to_zone_id) VALUES ('road','{ZONE}','{home}');
        INSERT INTO player_zone_discoveries(id,player_id,zone_id) VALUES ('home','{A}','{home}');
        UPDATE players SET home_town_id='{home}',gold=100 WHERE id='{A}';
    """)
    with server("./standstill", WORKERS=2) as one:
        status, data, _ = one.ask("POST", "/api/v1/exploration/start", A, {"zoneId": ZONE, "turns": 2500},
                                  headers={"x-request-id": player(4)})
        assert status == 200, (status, data.get("error", {}).get("code"))
        event, = data["events"]
        assert (event["turn"], event["type"], event["details"]["mobName"]) == (50, "ambush_victory", "Field Mouse")
        assert sql(f"""SELECT id FROM activity_logs WHERE player_id='{A}' AND activity_type='combat'
                       AND result->>'source'='exploration_ambush'""") == [[event["details"]["combatLogId"]]]
        assert turns(A) == 9900 and data["turns"]["spent"] == 100
        assert sql(f"SELECT xp,daily_xp_gained FROM player_skills WHERE player_id='{A}' AND skill_type='melee'") == [["0", "7000"]]
        assert sql(f"SELECT turns_explored FROM player_zone_explorations WHERE player_id='{A}'") == [["100"]]
        sql(f"""
            UPDATE players SET tutorial_step=0,current_hp=1,last_hp_regen_at={NOW} WHERE id='{A}';
            UPDATE mob_templates SET hp=1000,accuracy=100,level=30,damage_min=100,damage_max=100 WHERE id='{MOUSE}';
        """)
        # Seed 3 hits only the ninth turn of the ten-turn trip.
        status, data, _ = one.ask("POST", "/api/v1/zones/travel", A, {"zoneId": home}, headers={"x-request-id": player(3)})
        assert status == 200, (status, data.get("error", {}).get("code"))
        event, = data["events"]
        assert (event["turn"], event["type"], event["details"]["fleeResult"]["outcome"]) == (9, "ambush_defeat", "knockout")
        assert sql(f"""SELECT turns_spent,result->>'outcome' FROM activity_logs WHERE player_id='{A}'
                       AND activity_type='combat' AND result->>'source'='travel_ambush'""") == [["0", "defeat"]]
        assert data["aborted"] and data["refundedTurns"] == 1 and data["respawnedTo"]["townId"] == home
        assert turns(A) == 9891
        assert sql(f"""SELECT current_zone_id,current_hp,is_recovering,last_travelled_from_zone_id IS NULL
                       FROM players WHERE id='{A}'""") == [[home, "0", "t", "t"]]
        assert sql(f"SELECT total_turns_spent,total_deaths FROM player_stats WHERE player_id='{A}'") == [["109", "1"]]
        status, data, _ = one.ask("POST", "/api/v1/zones/travel", A, {"zoneId": ZONE})
        assert status == 400 and data["error"]["code"] == "IS_RECOVERING" and turns(A) == 9891
    print("Guided exploration, daily limit, knockout, refund, respawn and recovery passed")


def tax():
    """Two guildmates mine concurrently. Gross debits, net exploration and a victory each contribute once."""
    meadow()
    sql(f"""
        INSERT INTO guilds(id,name,tag,leader_id,tax_rate) VALUES ('miners','Miners','MINE','{A}',10);
        INSERT INTO guild_members(guild_id,player_id) VALUES ('miners','{A}'),('miners','{B}');
        INSERT INTO guild_contracts(id,guild_id,contract_key,target_value,week_started_at,expires_at)
        VALUES ('g','miners','gather_actions',9,'2026-06-15','2026-06-22'),
               ('e','miners','exploration_turns',225,'2026-06-15','2026-06-22'),
               ('k','miners','kill_count',2,'2026-06-15','2026-06-22'),
               ('f','miners','kill_family',2,'2026-06-15','2026-06-22');
    """)
    with server("./standstill", WORKERS=4) as one:
        results = together(one, lambda s, p: s.ask("POST", "/api/v1/gathering/mine", p,
                           {"playerNodeId": player(220 if p == A else 221), "turns": 70}))
        for data in results:
            assert data["turns"]["spent"] == 67 and data["results"]["actions"] == 2
            assert data["tax"] == {"guildId": "miners", "rate": 10, "amount": 6}
        assert turns(A) == turns(B) == 9866
        status, data, _ = one.ask("POST", "/api/v1/exploration/start", A, {"zoneId": ZONE, "turns": 137})
        assert status == 200 and data["turns"]["spent"] == 137 and data["tax"]["amount"] == 13, status
        assert data["explorationProgress"]["turnsExplored"] == 124 and turns(A) == 9729
        assert sql("SELECT treasury_turns FROM guilds WHERE id='miners'") == [["37"]]
        assert sql("""SELECT total_turns_contributed,weekly_turns_contributed FROM guild_members
                      WHERE guild_id='miners' ORDER BY player_id""") == [["25", "25"], ["12", "12"]]
        contracts = sql("SELECT id,current_value FROM guild_contracts ORDER BY id")
        assert contracts == [["e", "124"], ["f", "0"], ["g", "8"], ["k", "0"]], contracts
        assert sql(f"SELECT total_turns_spent,total_gathering_actions FROM player_stats WHERE player_id='{A}'") == [["258", "4"]]
        tutorial(B)
        status, data, _ = one.ask("POST", "/api/v1/exploration/start", B, {"zoneId": ZONE, "turns": 100})
        assert status == 200 and [e["type"] for e in data["events"]] == ["ambush_victory"], status
        assert data["tax"]["amount"] == 10 and turns(B) == 9766
        assert sql("SELECT treasury_turns,xp FROM guilds WHERE id='miners'") == [["47", "1"]]
        assert sql(f"SELECT total_turns_contributed FROM guild_members WHERE player_id='{B}'") == [["22"]]
        contracts = sql("SELECT id,current_value FROM guild_contracts ORDER BY id")
        assert contracts == [["e", "224"], ["f", "1"], ["g", "8"], ["k", "1"]], contracts
    print("Shared treasury, contributions, contract counts, a victory, odd-turn exploration and mining tax passed")


if __name__ == "__main__":
    trials = {"ground": ground, "nodes": nodes, "mining": mining, "lost": lost, "locked": locked,
              "beaten": beaten, "found": found, "chosen": chosen, "families": families, "laden": laden, "guarded": guarded,
              "negative_xp": negative_xp, "journey": journey, "tax": tax, "crowd": crowd, "parallel": parallel,
              "page": page, "luck": luck, "order": order}
    if len(sys.argv) != 2 or sys.argv[1] not in trials:
        raise SystemExit("world.py " + "|".join(trials))
    trials[sys.argv[1]]()
