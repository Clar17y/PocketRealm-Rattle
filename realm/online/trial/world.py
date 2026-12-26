"""World transaction trials in the closed lab. Run world.py ground for the shared service."""
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from check import Proxy, player, put, receipts, server, sql, turns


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
        INSERT INTO chest_drop_tables(id,mob_family_id,zone_id,chest_rarity,item_template_id,drop_chance,min_quantity,max_quantity)
        VALUES ('pelts','wolves',NULL,'uncommon','pelt',1,3,3),('helmets','bears','glade','common','helm',1,1,1);
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,is_advanced,mob_family_id,turn_cost,materials,xp_reward)
        VALUES ('smith','smithing',1,'sword',true,'bears',1,'[]',1);
    """)
    subprocess.run(["./bin/ground_trial"], check=True, timeout=70)
    assert sql(f"SELECT id,mobs->'mobs'->0->>'status' FROM encounter_sites WHERE player_id='{who}'") == [["den", "decayed"]]
    assert sql(f"SELECT recipe_id FROM player_recipes WHERE player_id='{who}'") == [["smith"]]
    assert sql(f"SELECT template_id,count(*) FROM items WHERE owner_id='{who}' GROUP BY 1 ORDER BY 1") == [
        ["helm", "2"], ["sword", "1"]]
    print("ground passed, three transactions")



A, B = player(1), player(2)
NOW = "TIMESTAMP '2026-06-17 12:00'"
ZONE = player(210)
NODE = player(211)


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


def nodes():
    meadow()
    with server("./standstill", WORKERS=4) as one:
        pages = together(one, lambda s, p: s.ask("GET", "/api/v1/gathering/nodes?page=1&pageSize=1", p))
        for i, page in enumerate(pages):
            assert page["pagination"]["total"] == 1
            item, = page["nodes"]
            assert item["id"] == player(220 + i // 2) and item["remainingCapacity"] == 87 and item["weathered"]
        assert sql("SELECT count(*),sum(remaining_capacity),sum(decayed_capacity) FROM player_resource_nodes") == [["2", "174", "26"]]
        assert turns(A) == turns(B) == 10000
        maps = together(one, lambda s, p: s.ask("GET", "/api/v1/zones", p))
        assert all(m["currentZoneId"] == ZONE and len(m["zones"]) == 1 for m in maps)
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
        before = receipts()
        results = together(one, lambda s, p: s.ask("POST", "/api/v1/gathering/mine", p,
                           {"playerNodeId": player(220 if p == A else 221), "turns": 60}))
        for who, pair in ((A, results[:2]), (B, results[2:])):
            spent = sum(r["turns"]["spent"] for r in pair)
            quantity = sum(r["results"]["totalYield"] for r in pair)
            assert spent == 120 and turns(who) == 10000 - spent
            assert sql(f"SELECT sum(quantity) FROM items WHERE template_id='copper' AND owner_id='{who}'") == [[str(quantity)]]
            assert sql(f"SELECT sum(remaining_capacity) FROM player_resource_nodes WHERE player_id='{who}'") == [[str(87 - quantity)]]
        assert receipts() == before + 4
    print("Concurrent mining debits, grants and remaining capacity passed")


def lost():
    meadow()
    proxy = Proxy()
    with server("./standstill", proxy.url, WORKERS=2) as one:
        for index, plan in enumerate(("before", "after"), 1):
            before = receipts()
            proxy.plan = plan
            status, data, _ = one.ask("POST", "/api/v1/exploration/start", A, {"zoneId": ZONE, "turns": 2500})
            assert status == 200 and proxy.plan is None, (status, data.get("error", {}).get("code"), proxy.plan)
            assert receipts() == before + 1 and turns(A) == 10000 - 2500 * index
            assert sql(f"SELECT count(*),sum(turns_spent) FROM activity_logs WHERE player_id='{A}' AND activity_type='exploration'") == [
                [str(index), str(index * 2500)]]
            assert sql(f"SELECT turns_explored FROM player_zone_explorations WHERE player_id='{A}' AND zone_id='{ZONE}'") == [
                [str(index * 2500)]]
            assert sql(f"SELECT count(*) FROM activity_logs WHERE id='{data['logId']}'") == [["1"]]
            assert turns(B) == 10000
            print(f"2500 turns, disconnect {plan} COMMIT, one debit, log and receipt")


if __name__ == "__main__":
    trials = {"ground": ground, "nodes": nodes, "mining": mining, "lost": lost}
    if len(sys.argv) != 2 or sys.argv[1] not in trials:
        raise SystemExit("world.py ground|nodes|mining|lost")
    trials[sys.argv[1]]()
