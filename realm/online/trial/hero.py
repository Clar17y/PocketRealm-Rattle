"""Closed database trial for projections, coupled debits and concurrent users.

    hero.py SERVER [NAME...]
"""

from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import sys

from check import Session, player, put, receipts, server, sql, standstill, token, turns

NOW = "TIMESTAMP '2026-06-17 12:00:00'"
THEN = "TIMESTAMP '2000-01-01'"


def read(s, who, path):
    status, body, _ = s.ask("GET", "/api/v1/" + path, who)
    assert status == 200, (path, status, body)
    return body


def absence(s):
    who = player(501)
    put(who, 1, 99, THEN)
    sql(f"""UPDATE players SET current_hp=1,current_stamina=0,current_mana=0,
        last_hp_regen_at={THEN},last_stamina_regen_at={THEN},last_mana_regen_at={THEN} WHERE id='{who}'""")
    assert read(s, who, "turns")["currentTurns"] == 64_800
    assert read(s, who, "hp")["currentHp"] == 100
    pools = read(s, who, "resources")
    assert (pools["stamina"]["current"], pools["mana"]["current"]) == (103, 53)
    assert turns(who) == 1
    put(who, 100_000, 99, NOW)
    sql(f"UPDATE players SET current_hp=1000 WHERE id='{who}'")
    bank = read(s, who, "turns")
    assert bank["currentTurns"] == 64_800 and bank["timeToCapMs"] is None
    status, body, _ = s.ask("POST", "/api/v1/hp/rest", who, {"turns": 10})
    assert status == 400 and body["error"]["code"] == "FULLY_RESTED", body
    assert turns(who) == 100_000
    assert sql(f"SELECT current_hp,current_stamina,current_mana FROM players WHERE id='{who}'") == [["1000", "0", "0"]]
    print("ok long absence and over-cap reads, refusal leaves raw values intact")


def expiry(s):
    who = player(502)
    for offset, current in [(1, 102), (0, 101), (-1, 101)]:
        sql(f"UPDATE accounts SET premium_expires_at={NOW}+({offset})*INTERVAL '1 ms' WHERE id='account-502'")
        put(who, 100, 90, NOW + " - INTERVAL '1 second'")
        assert read(s, who, "turns")["currentTurns"] == current
        status, body, _ = s.spend(who, 1)
        assert status == 200 and body["previousTurns"] == current and turns(who) == current - 1, body
        part = 0 if offset > 0 else 90
        assert sql(f"SELECT regen_progress FROM turn_banks WHERE player_id='{who}'") == [[str(part)]]
    print("ok premium one millisecond before expiry, at expiry and afterwards")


def concurrent(s):
    a, b = player(503), player(505)
    put(a, 1_000, 0, NOW)
    put(b, 1_000, 0, NOW)
    before = receipts()
    jobs = [(a, i % 5 + 1) for i in range(60)]
    for i in range(8):
        jobs.insert(i * 8, (b, 7))
    with ThreadPoolExecutor(24) as pool:
        replies = [pool.submit(s.spend, who, cost) for who, cost in jobs]
        seen = {a: [], b: []}
        for (who, cost), reply in zip(jobs, replies):
            status, body, _ = reply.result()
            assert status == 200 and body["spent"] == cost, body
            seen[who].append((body["previousTurns"], body["currentTurns"], cost))
    # The normal GET below can enqueue its own last-active write on the first authenticated visit.
    saved = receipts() - before
    assert saved == len(jobs), (saved, len(jobs))
    for who, chain in seen.items():
        balance = 1_000
        for old, new, cost in sorted(chain, reverse=True):
            assert old == balance and old - new == cost
            balance = new
        assert balance == turns(who) == read(s, who, "turns")["currentTurns"]
    print("ok 60 and 8 concurrent debits, every receipt and both balances")


def recovery(s):
    who = player(507)
    put(who, 200, 0, NOW)
    sql(f"""UPDATE players SET current_hp=0,is_recovering=true,recovery_cost=75,last_hp_regen_at={THEN},
        current_stamina=0,current_mana=0,last_stamina_regen_at={NOW},last_mana_regen_at={NOW} WHERE id='{who}'""")
    assert read(s, who, "hp")["currentHp"] == 0
    with ThreadPoolExecutor(2) as pool:
        replies = [pool.submit(s.ask, "POST", "/api/v1/hp/recover", who, {}) for _ in range(2)]
        answers = sorted((r.result()[:2] for r in replies), key=lambda r: r[0])
    success, refusal = answers
    assert success[0] == 200 and success[1]["currentHp"] == 25, success
    assert refusal[0] == 400 and refusal[1]["error"]["code"] == "NOT_RECOVERING", refusal
    assert turns(who) == 125
    status, body, _ = s.ask("POST", "/api/v1/hp/rest", who, {"turns": 100})
    assert status == 200 and body["turnsSpent"] == 38 and turns(who) == 87, body
    assert sql(f"SELECT current_hp,current_stamina,current_mana FROM players WHERE id='{who}'") == [["100", "103", "53"]]
    assert sql(f"SELECT sum(turns_spent) FROM activity_logs WHERE player_id='{who}'") == [["113"]]
    print("ok one recovery, one refusal, all pools rested with one debit")


def taxed_rest(s):
    who = player(513)
    put(who, 9, 0, NOW)
    sql(f"""INSERT INTO guilds(id,name,tag,leader_id,tax_rate) VALUES('rest-guild','Rest guild','REST','{who}',10);
        INSERT INTO guild_members(guild_id,player_id,role) VALUES('rest-guild','{who}','leader');
        UPDATE players SET current_hp=0,current_stamina=1000,current_mana=1000,last_hp_regen_at={NOW}
        WHERE id='{who}'""")
    preview = read(s, who, "hp/rest/estimate?turns=10")
    assert (preview["taxRate"], preview["effectiveTurns"], preview["healAmount"]) == (10, 9, 18), preview
    for amount, reason in [(1, "INVALID_TURNS"), (10, "INSUFFICIENT_TURNS")]:
        status, body, _ = s.ask("POST", "/api/v1/hp/rest", who, {"turns": amount})
        assert status == 400 and body["error"]["code"] == reason, body
    assert turns(who) == 9
    assert sql(f"SELECT current_hp,current_stamina,current_mana FROM players WHERE id='{who}'") == [["0", "1000", "1000"]]
    assert sql(f"SELECT count(*) FROM activity_logs WHERE player_id='{who}'") == [["0"]]
    put(who, 10, 0, NOW)
    status, body, _ = s.ask("POST", "/api/v1/hp/rest", who, {"turns": 10})
    assert status == 200 and body["currentHp"] == 18 and body["turnsSpent"] == 10, body
    assert body["tax"] == {"amount": 1, "rate": 10, "guildId": "rest-guild"}, body
    assert turns(who) == 0
    assert sql(f"""SELECT treasury_turns,total_turns_contributed,weekly_turns_contributed,turns_spent
        FROM guilds g JOIN guild_members m ON m.guild_id=g.id JOIN activity_logs a ON a.player_id=m.player_id
        WHERE m.player_id='{who}'""") == [["1", "1", "1", "10"]]
    put(who, 10, 0, NOW)
    sql(f"UPDATE players SET current_stamina=0,last_stamina_regen_at={NOW} WHERE id='{who}'")
    status, body, _ = s.ask("POST", "/api/v1/resources/rest", who, {"type": "stamina", "turns": 10})
    assert status == 200 and (body["turnsUsed"], body["turnsSpent"], body["tax"]["amount"]) == (9, 10, 1), body
    assert turns(who) == 0 and sql("SELECT treasury_turns FROM guilds WHERE id='rest-guild'") == [["2"]]
    print("ok taxed rests, zero effective turns, insufficient gross turns, one debit and one credit each")


def tutorial(s):
    who = player(515)
    sql(f"""INSERT INTO zones(id,name,travel_cost) VALUES('trial-zone','Trial zone',1);
        UPDATE players SET tutorial_step=12,current_zone_id='trial-zone' WHERE id='{who}';
        INSERT INTO chat_activities(id,event_type,actor_player_id,scope,message,created_at)
        VALUES('recent','achievement','{who}','zone','Earlier achievement',{NOW}-INTERVAL '1 second');
        INSERT INTO rattle.cooldowns(subject,until_ms)
        VALUES('chat_activity:{who}:achievement',extract(epoch from {NOW})*1000+59000)""")
    status, body, _ = s.ask("PATCH", "/api/v1/player/tutorial", who, {"step": 13})
    assert status == 200 and body == {"tutorialStep": 13}, body
    status, body, _ = s.ask("PATCH", "/api/v1/player/tutorial", who, {"step": 13})
    assert status == 400 and body["error"]["code"] == "INVALID_STEP", body
    assert sql(f"""SELECT tutorial_completed,achievement_id,activity_type FROM player_stats
        JOIN player_achievements USING(player_id) JOIN activity_logs USING(player_id)
        WHERE player_id='{who}'""") == [["1", "tutorial_complete", "achievement"]]
    assert sql(f"SELECT id FROM chat_activities WHERE actor_player_id='{who}'") == [["recent"]]
    assert sql("SELECT count(*) FROM chat_messages WHERE channel_id='zone:trial-zone'") == [["0"]]
    print("ok tutorial unlock, duplicate refusal and zone announcement cooldown")


def saved_balance(s):
    who = player(523)
    assert read(s, who, "skillpoints")["availablePoints"] == 5
    for extra, code, message in (
        ({}, "INSUFFICIENT_POINTS", "Not enough skill points (need 5, have 1)"),
        ({"melee_power_strike": 5}, "ALREADY_ALLOCATED", "Node 'melee_power_strike' is already unlocked"),
    ):
        saved = {"some_cheap_node": 4, **extra}
        sql(f"""UPDATE skill_point_allocations SET allocations='{json.dumps(saved)}' WHERE player_id='{who}'""")
        status, body, _ = s.ask("POST", "/api/v1/skillpoints/allocate", who, {"nodeId": "melee_power_strike"})
        assert status == 400 and (body["error"]["code"], body["error"]["message"]) == (code, message), (code, status, body)
        assert read(s, who, "skillpoints")["allocations"] == saved
    print("ok unknown talent counts toward the balance, duplicate still comes first")


def old_talents(s):
    """Rows from before the original renamed (13 March 2026) and repriced (6 March) its talents."""
    who = player(541)
    sql(f"""INSERT INTO player_skills(id,player_id,skill_type,level,xp,last_xp_reset_at)
        VALUES('old-talents','{who}','melee',19,0,{NOW})""")
    assert read(s, who, "skillpoints")["availablePoints"] == 23
    saved = {"general_first_aid": 5, "melee_power_strike": 5, "melee_rending_slash": 3, "melee_venomous_strike": 2}
    sql(f"""UPDATE skill_point_allocations SET allocations='{json.dumps(saved)}' WHERE player_id='{who}'""")
    for node, code in (("melee_rending_slash", "ALREADY_ALLOCATED"), ("melee_devastating_blow", "INSUFFICIENT_POINTS"),
                       ("melee_iron_skin", None), ("melee_stamina_surge", "INSUFFICIENT_POINTS")):
        status, body, _ = s.ask("POST", "/api/v1/skillpoints/allocate", who, {"nodeId": node})
        assert (status, body.get("error", {}).get("code")) == (400 if code else 200, code), (node, status, body)
    assert (body := read(s, who, "skillpoints"))["availablePoints"] == 3, body
    assert body["allocations"] == {**saved, "melee_iron_skin": 5}, body
    print("ok talents with old names and prices stay learned and count as stored")


def lowered_level(s):
    who = player(517)
    sql(f"""INSERT INTO player_skills(id,player_id,skill_type,level,xp,last_xp_reset_at)
        VALUES('lowered','{who}','melee',20,0,{NOW})""")
    def buy(node):
        return s.ask("POST", "/api/v1/skillpoints/allocate", who, {"nodeId": node})[:2]

    assert buy("melee_power_strike")[0] == 200
    assert buy("melee_cleave")[0] == 200
    sql("UPDATE player_skills SET level=1 WHERE id='lowered'")
    for node, reason in [("melee_cleave", "ALREADY_ALLOCATED"), ("melee_iron_skin", "INSUFFICIENT_POINTS")]:
        status, body = buy(node)
        assert status == 400 and body["error"]["code"] == reason, body
    sql(f"""INSERT INTO player_skills(id,player_id,skill_type,level,xp,last_xp_reset_at)
        VALUES('other-skill','{who}','magic',16,0,{NOW})""")
    status, body = buy("melee_iron_skin")
    assert status == 200 and body["availablePoints"] == 0, body
    assert body["allocations"] == {"melee_power_strike": 5, "melee_cleave": 10, "melee_iron_skin": 5}
    assert body["unlockedActions"] == ["cleave", "power_strike"], body
    status, body, _ = s.ask("POST", "/api/v1/skillpoints/respec", who, {})
    assert status == 200 and (body["availablePoints"], body["allocations"], body["unlockedActions"]) == (20, {}, []), body
    assert turns(who) == 10_000 and read(s, who, "skillpoints") == body
    print("ok lower level retains purchases, duplicate before insufficient points, old gate does not block a new choice, reset")


def host_limits(s):
    who = player(519)
    s.tokens[who] = token(who, accountId="account-519")
    sql("UPDATE accounts SET role='admin' WHERE id='account-519'")
    path = "/api/v1/admin/player/"
    before = read(s, who, "player/attributes")
    for route, body in [("attributes", {"attributePoints": 200}),
                        ("attributes", {"attributePoints": 1, "attributes": {"luck": 160}}),
                        ("xp", {"amount": 2_000_000_000})]:
        status, error, _ = s.ask("POST", path + route, who, body)
        assert status == 400 and error["error"]["code"] == "VALIDATION_ERROR", error
    assert read(s, who, "player/attributes") == before
    assert sql(f"SELECT count(*) FROM activity_logs WHERE player_id='{who}'") == [["0"]]
    assert s.ask("POST", path + "attributes", who, {"attributePoints": 160})[0] == 200
    assert s.ask("POST", path + "level", who, {"level": 2})[0] == 400
    assert read(s, who, "player/attributes")["attributePoints"] == 160
    # A database of the original can hold more. The hero then keeps its unspent points.
    for points, status in ((60, 200), (61, 500)):
        sql(f"UPDATE players SET attributes=jsonb_build_object('vitality',100),attribute_points={points} WHERE id='{who}'")
        assert s.ask("POST", "/api/v1/player/attributes", who, {"attribute": "luck", "points": 1})[0] == status, points
    assert read(s, who, "player/attributes")["attributePoints"] == 61
    print("ok host XP and attribute limits, combined budget, refusal before changes or audit")


def views(s):
    who = player(521)
    sql(f"""SET session_replication_role=replica;
        UPDATE players SET active_encounter_site_id='nowhere' WHERE id='{who}'""")

    def look(saves):
        before = receipts()
        page, points = read(s, who, "player")["player"], read(s, who, "skillpoints")
        assert page["activeEncounterSiteId"] is None and points["allocations"] == {}, (page, points)
        assert receipts() == before + saves, receipts() - before

    look(2)
    assert sql(f"""SELECT active_encounter_site_id IS NULL,count(a.player_id) FROM players p
        LEFT JOIN skill_point_allocations a ON a.player_id=p.id WHERE p.id='{who}' GROUP BY 1""") == [["t", "1"]]
    look(0)
    holder = Session()
    try:
        holder.ask(f"BEGIN; SELECT 1 FROM players WHERE id='{who}' FOR NO KEY UPDATE;")
        look(0)
    finally:
        holder.close()
    print("ok both views write once, then leave no receipt and do not wait for a held player")


def equipment(s):
    who = player(511)
    sql(f"""INSERT INTO item_templates(id,name,item_type,base_stats,max_durability)
        VALUES('test-gear','Trial gear','armor','{{"health":4}}',10);
        INSERT INTO items(id,owner_id,template_id,current_durability,bonus_stats)
        VALUES('worn','{who}','test-gear',NULL,'{{"health":3}}'),('broken','{who}','test-gear',0,'{{"health":8}}');
        INSERT INTO player_equipment(player_id,slot,item_id)
        VALUES('{who}','body','worn'),('{who}','feet','broken')""")
    assert read(s, who, "hp")["maxHp"] == 107
    sql("UPDATE items SET current_durability=0.5 WHERE id='broken'")
    assert read(s, who, "hp")["maxHp"] == 119
    sql("""UPDATE items SET bonus_stats='{"health":134}' WHERE id='worn'""")
    assert read(s, who, "hp")["maxHp"] == 250
    assert sql("SELECT count(*) FROM items WHERE id='worn' AND current_durability IS NULL") == [["1"]]
    print("ok template and bonus, missing durability, broken gear and a fractional repair")


def shared_rules(s):
    who = player(509)
    sql(f"""UPDATE players SET character_level=20,character_xp=0,attribute_points=5 WHERE id='{who}';
        INSERT INTO player_skills(id,player_id,skill_type,level,xp,daily_xp_gained,last_xp_reset_at)
        VALUES('test-skill','{who}','melee',20,0,7000,{NOW}-INTERVAL '12 hours');
        INSERT INTO shop_items(id,key,name,description,cost,category)
        VALUES('test-shop','test-shop','Trial boost','Trial',1,'buff');
        INSERT INTO player_buffs(id,player_id,buff_type,bonus_value,remaining_uses,shop_item_id)
        VALUES('test-charge','{who}','xp_boost',0.25,1,'test-shop'),
              ('last-scroll','{who}','combat_damage',0.25,1,'test-shop')""")
    subprocess.run(["./bin/hero_trial"], check=True, timeout=60)
    assert read(s, who, "player/buffs") == {"buffs": []}
    skill = read(s, who, "player/skills")["skills"][0]
    assert (skill["level"], skill["xp"], skill["dailyXpGained"]) == (3, 270, 254), skill
    assert skill["lastXpResetAt"] == "2026-06-17T12:00:00.000Z"
    profile = read(s, who, "player/attributes")
    assert (profile["characterXp"], profile["characterLevel"], profile["attributePoints"]) == (81, 2, 6), profile
    assert sql(f"SELECT current_hp,current_stamina,current_mana,recovery_cost,is_recovering FROM players WHERE id='{who}'") == [
        ["0", "12", "0", "100", "t"]]
    print("ok level 20 with zero XP, two low thresholds, one boosted grant, knockout and resource floor")


def first_fight(s):
    """Only a claim at the start of the tutorial prepares a fight, and it leaves alone what the player already has."""
    fresh, later, settled = player(525), player(527), player(529)
    sql(f"""INSERT INTO seasons(id,name,starts_at,ends_at) VALUES('helm-season','Helm season',{NOW},{NOW});
        INSERT INTO item_templates(id,name,season_id,item_type,max_durability)
        VALUES('starter_training_sword','Training Sword',NULL,'weapon',50),('starter_training_bow','Training Bow',NULL,'weapon',40),
              ('season-helm','Copper Helm','helm-season','armor',1),('helm','Copper Helm',NULL,'armor',60);
        INSERT INTO zones(id,name,travel_cost) VALUES('meadow','Meadow',1),('cellar','Cellar',1);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
        VALUES('wolves','Wolf','Den','Den','Den'),('vermin','Vermin','Nest','Nest','Nest');
        INSERT INTO zone_mob_families(zone_id,mob_family_id,discovery_weight,min_size,max_size)
        VALUES('meadow','wolves',10,'small','small'),('meadow','vermin',90,'small','small'),('cellar','vermin',90,'small','small');
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
        VALUES('mouse','Field Mouse','meadow',8,1,1,1,1,1,1),('rat','Forest Rat','meadow',8,1,1,1,1,1,1),
              ('lonely-mouse','Field Mouse','cellar',8,1,1,1,1,1,1);
        UPDATE players SET tutorial_step=1,current_zone_id='meadow' WHERE id='{fresh}';
        UPDATE players SET tutorial_step=3,current_zone_id='meadow' WHERE id='{later}';
        UPDATE players SET tutorial_step=0,current_zone_id='cellar' WHERE id='{settled}';
        INSERT INTO items(id,owner_id,template_id) VALUES('own-helm','{settled}','helm');
        INSERT INTO player_equipment(player_id,slot,item_id)
        VALUES('{fresh}','main_hand',NULL),('{later}','main_hand',NULL),('{settled}','main_hand','own-helm');
        INSERT INTO combat_templates(id,player_id,name,is_active,updated_at) VALUES('own-plan','{settled}','Own plan',false,{NOW})""")

    def claim(who, kind):
        return s.ask("POST", "/api/v1/player/starter-weapon", who, {"weaponType": kind})[:2]

    def state(who):
        """The items with their slots, the plans, the sites and the step of the tutorial."""
        return (sql(f"""SELECT i.template_id,i.current_durability,i.max_durability,e.slot FROM items i
                        LEFT JOIN player_equipment e ON e.item_id=i.id WHERE i.owner_id='{who}' ORDER BY i.template_id,e.slot"""),
                sql(f"""SELECT t.name,t.is_active,string_agg(s.action_id,' ' ORDER BY s.sort_order) FROM combat_templates t
                        LEFT JOIN combat_template_slots s ON s.template_id=t.id WHERE t.player_id='{who}' GROUP BY t.id"""),
                [[name, size, family, zone, [(m["slot"], m["mobTemplateId"], m["room"], m["status"]) for m in json.loads(mobs)["mobs"]]]
                 for name, size, family, zone, mobs in sql(f"""SELECT name,size,mob_family_id,zone_id,mobs FROM encounter_sites
                                                              WHERE player_id='{who}'""")],
                sql(f"SELECT tutorial_step FROM players WHERE id='{who}'")[0][0])

    with ThreadPoolExecutor(2) as pool:
        claims = [pool.submit(claim, fresh, "melee") for _ in range(2)]
        success, refusal = sorted((c.result() for c in claims), key=lambda answer: answer[0])
    weapon = sql(f"SELECT id FROM items WHERE owner_id='{fresh}' AND template_id='starter_training_sword'")[0][0]
    assert success == (200, {"success": True, "itemId": weapon, "weaponType": "melee", "tutorialStep": 2}), success
    assert refusal[0] == 400 and refusal[1]["error"]["code"] == "ALREADY_CLAIMED", refusal
    assert state(fresh) == (
        [["helm", "60", "60", ""], ["starter_training_sword", "50", "50", "main_hand"]],
        [["First Strike", "t", "heavy_attack normal_attack normal_attack light_attack"]],
        [["Small Vermin Nest", "small", "vermin", "meadow",
          [(0, "mouse", 1, "alive"), (1, "mouse", 1, "alive"), (2, "rat", 1, "alive")]]], "2"), state(fresh)
    status, body = claim(later, "ranged")
    assert status == 200 and body.keys() == {"success", "itemId", "weaponType"}, body
    assert state(later) == ([["starter_training_bow", "40", "40", ""]], [], [], "3"), state(later)
    status, body = claim(settled, "melee")
    assert status == 200 and body["tutorialStep"] == 2, body
    assert state(settled) == ([["helm", "", "", "main_hand"], ["helm", "60", "60", ""], ["starter_training_sword", "50", "50", ""]],
                              [["Own plan", "f", ""]], [], "2"), state(settled)
    print("ok first weapon with a plan, headgear and three monsters once, a later claim, and a player with a plan and full hands")


TESTS = (absence, expiry, concurrent, recovery, taxed_rest, tutorial, first_fight, saved_balance, old_talents, lowered_level,
         host_limits, views, equipment, shared_rules)

if __name__ == "__main__":
    program, *names = sys.argv[1:]
    with server(standstill(program)) as service:
        for test in TESTS:
            if not names or test.__name__ in names:
                test(service)
