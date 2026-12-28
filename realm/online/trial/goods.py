"""Database trials for the goods shared services (`bag` and `gear`) and goods routes."""

import subprocess
import sys

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from check import DATABASE, Proxy, Session, ids, player, put, put_many, receipts, server, sql, token, turns, turns_many, warm_visit

NOW = "TIMESTAMP '2026-06-17 12:00:00'"


def seed_bag_gear(who: str) -> None:
    sql(f"""
        INSERT INTO item_templates (id, name, item_type, slot, tier, base_stats, required_level, max_durability, stackable)
        VALUES
            ('trial-tpl-sword', 'Trial Sword', 'weapon', 'main_hand', 1, '{{"attack": 10}}'::jsonb, 1, 100, false),
            ('trial-tpl-chest', 'Trial Chest', 'armor', 'chest', 1, '{{"armor": 8}}'::jsonb, 1, 100, false),
            ('trial-tpl-pack', 'Trial Pack', 'armor', 'backpack', 2, '{{}}'::jsonb, 1, 0, false),
            ('trial-tpl-belt', 'Trial Belt', 'armor', 'belt', 1, '{{}}'::jsonb, 1, 100, false),
            ('trial-tpl-ore', 'Trial Ore', 'resource', NULL, 1, '{{}}'::jsonb, 1, 100, true),
            ('trial-tpl-potion', 'Trial Potion', 'consumable', NULL, 1, '{{}}'::jsonb, 1, 100, true)
        ON CONFLICT (id) DO NOTHING;

        INSERT INTO items (id, template_id, owner_id, rarity, current_durability, max_durability, quantity, bonus_stats, created_at, in_stash)
        VALUES
            ('trial-item-sword', 'trial-tpl-sword', '{who}', 'uncommon', 0.40, 100, 1, '{{"attack": 2}}'::jsonb, {NOW}, false),
            ('trial-item-chest', 'trial-tpl-chest', '{who}', 'common', 10.1, NULL, 1, NULL, {NOW}, false),
            ('trial-item-pack', 'trial-tpl-pack', '{who}', 'uncommon', NULL, NULL, 1, NULL, {NOW}, false),
            ('trial-item-belt', 'trial-tpl-belt', '{who}', 'common', 100.0, 100, 1, '{{"inventorySlots": 4}}'::jsonb, {NOW}, false)
        ON CONFLICT (id) DO NOTHING;
    """)


def equipment_view(program):
    who = player(608)
    path = "/api/v1/player/equipment"
    with server(program) as s:
        warm_visit(s, who, fixed=False)
        assert s.ask("POST", "/api/v1/equipment/init", who, {})[0] == 200
        count = receipts()
        status, page, _ = s.ask("GET", path, who)
        assert status == 200 and len(page["equipment"]) == 12, page
        assert receipts() == count, "complete equipment wrote a receipt"
        assert sql(f"DELETE FROM player_equipment WHERE player_id='{who}' AND slot='belt' RETURNING slot") == [["belt"]]
        status, restored, _ = s.ask("GET", path, who)
        assert status == 200 and len(restored["equipment"]) == 12 and receipts() == count + 1
        holder = Session()
        try:
            assert holder.ask(f"BEGIN; SELECT id FROM players WHERE id='{who}' FOR UPDATE;") == [who]
            assert s.ask("GET", path, who, timeout=5)[:2] == (200, restored)
        finally:
            holder.close()
        assert receipts() == count + 1
    print("equipment reads under a player lock, one receipt only for the missing slot")


def test_bag_gear(program) -> None:
    who = player(601)
    seed_bag_gear(who)
    subprocess.run(["bin/goods_trial", who], check=True)
    # Verify persisted durability and consumed/remaining items after COMMIT.
    sword = sql("SELECT current_durability FROM items WHERE id='trial-item-sword'")
    assert sword == [["0"]], sword
    chest = sql("SELECT current_durability, max_durability FROM items WHERE id='trial-item-chest'")
    assert chest == [["9.88", "100"]], chest
    # Read the slots without a join, as the original does before fetching the items.
    slots = sql(f"SELECT slot FROM player_equipment WHERE player_id='{who}' ORDER BY ctid")
    put(who, 1000, last=FUTURE)
    with server(program) as s:
        code, body, _ = s.ask("GET", "/api/v1/player/equipment", who)
        assert code == 200 and [e["slot"] for e in body["equipment"]] == [slot for slot, in slots], body
        code, body, _ = s.ask("POST", "/api/v1/inventory/repair-equipped", who, {})
        damaged = [slot for slot, in slots if slot in ("main_hand", "chest", "belt")]
        assert code == 200 and [e["slot"] for e in body["items"]] == damaged, body
        assert body["totalTurnCost"] == 175 and turns(who) == 825
    print("ok bag and gear shared services, equipment listing and multi-slot repair order")


ORE, BAR, RECIPE = player(7101), player(7102), player(7103)
CRAFT = "/api/v1/crafting/craft"
UPGRADE = "/api/v1/crafting/forge/upgrade"
FUTURE = "now() AT TIME ZONE 'UTC' + INTERVAL '1 hour'"


def seed_workshop(*players):
    sql(f"""
        INSERT INTO zones(id,name,travel_cost,zone_type,max_crafting_level)
        VALUES('goods-town','Trial workshop',1,'town',20);
        INSERT INTO guilds(id,name,tag,leader_id,tax_rate)
        VALUES('goods-guild','The Smiths','TOOL','{players[0]}',10);
        INSERT INTO guild_projects(id,guild_id,project_key,status) VALUES('goods-room','goods-guild','war_room','completed');
        INSERT INTO item_templates(id,name,item_type,stackable)
        VALUES ('{ORE}','Trial raw iron','resource',true), ('{BAR}','Trial iron','resource',true);
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,turn_cost,materials,xp_reward)
        VALUES ('{RECIPE}','refining',1,'{BAR}',90,'[{{"templateId":"{ORE}","quantity":3}}]',50);
    """)
    sql(f"UPDATE players SET current_zone_id='goods-town' WHERE id IN ({ids(players)});" + "".join(f"""
        INSERT INTO guild_members(guild_id,player_id,role) VALUES('goods-guild','{who}','member');
        INSERT INTO player_skills(id,player_id,skill_type,level,xp,last_xp_reset_at)
        VALUES ('skill-{who}','{who}','refining',1,0,now() AT TIME ZONE 'UTC');
        INSERT INTO items (id,template_id,owner_id,quantity,in_stash,created_at)
        VALUES ('a-{who}','{ORE}','{who}',1,true,{NOW}),
               ('b-{who}','{ORE}','{who}',2,false,{NOW}),
               ('c-{who}','{ORE}','{who}',4,true,{NOW});
    """ for who in players))
    put_many(players, 10000, last=FUTURE)


def treasury():
    return int(sql("SELECT treasury_turns FROM guilds WHERE id='goods-guild'")[0][0])


def check_prices(program):
    # The trial has invented names and no starter town. Compare only the price diagnostics.
    expected = {f'crafting_recipes.turn_cost "{RECIPE}"', 'zones.travel_cost "goods-town"'}
    for recipe, travel in ((-10, -1), (0, 0), (90, 1)):
        sql(f"""UPDATE crafting_recipes SET turn_cost={recipe} WHERE id='{RECIPE}';
                UPDATE zones SET travel_cost={travel} WHERE id='goods-town';""")
        run = subprocess.run([program, "check"], env={"DATABASE_URL": DATABASE, "ALLOW_INSECURE_DATABASE": "1"},
                             capture_output=True, text=True, timeout=60)
        assert run.returncode == 1, run.returncode
        prices = {line for line in run.stdout.splitlines() if line.startswith(("crafting_recipes.turn_cost ", "zones.travel_cost "))}
        assert prices == (expected if recipe < 0 else set()), prices
    print("ok database check reports each negative price and accepts free recipes and journeys")


def race_craft(program, players):
    """One carried stack and two stashed stacks fund exactly one double craft per player. The guild adds 5 percent to the
    experience, also for a member whom only the tax of this craft makes active again."""
    sql(f"UPDATE guild_members SET last_active_at={NOW}-INTERVAL '3 days' WHERE player_id='{players[0]}'")
    before = receipts()
    with server(program) as a, server(program) as b, ThreadPoolExecutor(8) as pool:
        gate = Barrier(2 * len(players))

        def craft(s, who):
            gate.wait(timeout=30)
            return s.ask("POST", CRAFT, who, {"recipeId": RECIPE, "quantity": 2})[:2]

        jobs = {who: [pool.submit(craft, s, who) for s in (a, b)] for who in players}
        for who, pair in jobs.items():
            results = sorted((j.result() for j in pair), key=lambda r: r[0])
            assert [code for code, _ in results] == [200, 400], results
            ok, refused = [body for _, body in results]
            assert refused["error"]["code"] == "INSUFFICIENT_ITEMS", refused
            assert ok["turns"]["spent"] == 200 and ok["tax"]["amount"] == 20, ok
            assert ok["turns"]["currentTurns"] == 9800
    assert turns_many(players) == dict.fromkeys(players, 9800)
    assert sql("".join(f"""
        SELECT template_id,quantity,in_stash FROM items WHERE owner_id='{who}' ORDER BY template_id;
        SELECT total_turns_contributed,weekly_turns_contributed FROM guild_members WHERE player_id='{who}';
        SELECT count(*),sum(turns_spent) FROM activity_logs WHERE player_id='{who}' AND activity_type='crafting';
        SELECT xp FROM player_skills WHERE player_id='{who}' AND skill_type='refining';
    """ for who in players)) == [[ORE, "1", "t"], [BAR, "2", "f"], ["20", "20"], ["1", "200"], ["105"]] * len(players)
    assert receipts() - before == len(players)
    assert treasury() == 20 * len(players)
    assert sql("SELECT xp FROM guilds WHERE id='goods-guild'") == [[str(4 * len(players))]]
    print(f"ok {len(players)} players, two servers, one double craft each, bank and treasury balanced")


def blades(who, key, count=2):
    pieces = [player(key + i) for i in range(count)]
    values = ",".join(f"('{uid}','trial-tpl-sword','{who}','epic',100,100,1)" for uid in pieces)
    sql(f"INSERT INTO items(id,template_id,owner_id,rarity,current_durability,max_durability,quantity) VALUES {values}")
    return pieces


def lost_upgrade(program, who):
    """Lose each side of COMMIT for an epic upgrade with a 1,000-turn base price."""
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=2) as s:
        for i, plan in enumerate(("before", "after", "late")):
            target, sacrifice = blades(who, 7200 + 2 * i)
            put(who, 10000, last=FUTURE)
            count, gold = receipts(), treasury()
            proxy.plan = plan
            status, body, _ = s.ask("POST", UPGRADE, who, {"itemId": target, "sacrificialItemId": sacrifice})
            assert proxy.plan is None and status == 200, (plan, status, body)
            assert body["turns"]["spent"] == 1112 and turns(who) == 8888, body
            assert treasury() - gold == body["tax"]["amount"] == 111, body
            assert receipts() == count + 1
            assert sql(f"""SELECT id,rarity FROM items WHERE id IN ('{target}','{sacrifice}')""") == (
                [[target, "legendary"]] if body["forge"]["success"] else [])
            assert sql(f"""SELECT count(*),sum(turns_spent) FROM activity_logs
                WHERE player_id='{who}' AND activity_type='forge_upgrade' AND result->>'itemId'='{target}'""") == [["1", "1112"]]
            print(f"ok {plan} COMMIT on epic upgrade, one sacrifice, debit, credit, log and receipt")


def lost_purchases(program):
    smith, buyer = player(609), player(610)
    fang, stack = player(7500), player(7501)
    sql(f"""
        UPDATE players SET current_zone_id='goods-town', gold=3000 WHERE id IN ('{smith}','{buyer}');
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,turn_cost,materials,xp_reward)
        VALUES ('blade-recipe','blacksmithing',1,'trial-tpl-sword',90,'[{{"templateId":"{ORE}","quantity":5}}]',5);
        INSERT INTO item_templates(id,name,item_type,stackable) VALUES ('{fang}','Alpha Wolf Fang','resource',true);
        INSERT INTO items(id,owner_id,template_id,quantity) VALUES ('{stack}','{buyer}','{fang}',6);
    """)
    proxy = Proxy()
    with server(program, proxy.url) as s:
        warm_visit(s, smith, buyer, fixed=False)

        def interrupted(cut, who, path, body):
            before, probes = receipts(), proxy.probes
            proxy.plan = cut
            status, reply, _ = s.ask("POST", "/api/v1/" + path, who, body)
            assert proxy.plan is None and proxy.probes > probes and status == 200, (cut, status, reply)
            assert receipts() == before + 1
            return reply

        for n, cut in enumerate(("before", "after"), 1):
            # The first spend resets the regeneration clock. Freeze it again for each cut.
            put(smith, 1000, last=FUTURE)
            carried, stored = blades(smith, 7510 + n * 2)
            sql(f"UPDATE items SET in_stash=true WHERE id='{stored}'")
            reply = interrupted(cut, smith, "crafting/salvage/batch", {"itemIds": [carried, stored]})
            assert {i["itemId"] for i in reply["salvaged"]} == {carried, stored}
            assert reply["turns"]["spent"] == 100 and reply["turns"]["currentTurns"] == turns(smith) == 900, reply
            assert reply["returnedMaterials"] == [{"templateId": ORE, "name": "Trial raw iron", "quantity": 6}]
            assert sql(f"""
                SELECT template_id,quantity,in_stash FROM items WHERE owner_id='{smith}' ORDER BY in_stash;
                SELECT count(*),sum(turns_spent) FROM activity_logs WHERE player_id='{smith}' AND activity_type='salvage_batch';
            """) == [[ORE, str(3 * n), "f"], [ORE, str(3 * n), "t"], [str(n), str(100 * n)]]
            print(cut, "COMMIT on batch salvage, two blades, both refund destinations, one debit, log and receipt")

            other, target = blades(buyer, 7520 + n * 2)
            reply = interrupted(cut, buyer, "vex/exchanges/vex_temper_tier_1_3/purchase", {"targetItemId": target})
            balance = 3000 - 1000 * n
            assert reply["stateUpdates"]["gold"] == balance
            assert sql(f"""
                SELECT gold FROM players WHERE id='{buyer}';
                SELECT quantity FROM items WHERE id='{stack}';
                SELECT id,current_durability,max_durability FROM items WHERE id IN ('{other}','{target}') ORDER BY id;
                SELECT item_id,augment_type FROM item_augments WHERE item_id IN ('{other}','{target}');
            """) == [[str(balance)], [str(6 - 2 * n)], [other, "100", "100"], [target, "120", "120"],
                     [target, "durability_reinforcement"]]
            print(cut, "COMMIT on tempering, only the chosen blade, one gold and fang debit, augment and receipt")


def sale_and_stash(program):
    who, carried, extra, bound = map(player, (611, 7530, 7531, 7532))
    sql(f"""
        UPDATE players SET current_zone_id='goods-town',gold=10 WHERE id='{who}';
        UPDATE item_templates SET sell_price=3 WHERE id IN ('{ORE}','{BAR}');
        INSERT INTO items(id,owner_id,template_id,quantity,is_soulbound) VALUES
            ('{carried}','{who}','{ORE}',9,false),('{extra}','{who}','{BAR}',2,false),('{bound}','{who}','{BAR}',1,true);
    """)
    with server(program) as s:
        def post(path, body):
            status, reply, _ = s.ask("POST", "/api/v1/inventory/" + path, who, body)
            assert status == 200, reply
            return reply

        post("stash/deposit", {"itemId": carried, "quantity": 4})
        (stored, qty), = sql(f"SELECT id,quantity FROM items WHERE owner_id='{who}' AND in_stash")
        assert stored != carried and qty == "4"
        assert sql(f"SELECT quantity FROM items WHERE id='{carried}' AND NOT in_stash") == [["5"]]
        post("stash/withdraw", {"itemId": stored})
        assert sql(f"SELECT id,quantity FROM items WHERE owner_id='{who}' ORDER BY id") == [
            [carried, "9"], [extra, "2"], [bound, "1"]]
        print("stash split and merge preserve quantity and carried identity")
        reply = post("sell/bulk", {"itemIds": [extra, carried, extra, bound]})
        assert (reply["soldCount"], reply["totalGoldEarned"], reply["newGold"]) == (2, 33, 43), reply
        assert sql(f"""SELECT gold FROM players WHERE id='{who}';
            SELECT id,quantity FROM items WHERE owner_id='{who}'""") == [["43"], [bound, "1"]]
        print("bulk sale credits eligible stacks once and leaves the soulbound item")


def race_upgrade(program, who):
    first, second, sacrifice = blades(who, 7300, 3)
    put(who, 10000, last=FUTURE)
    count, gold = receipts(), treasury()
    with server(program) as s, ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(s.ask, "POST", UPGRADE, who, {"itemId": target, "sacrificialItemId": sacrifice})
                for target in (first, second)]
        results = sorted((j.result() for j in jobs), key=lambda r: r[0])
        assert [r[0] for r in results] == [200, 404], results
        assert results[1][1]["error"]["code"] == "NOT_FOUND"
        assert turns(who) == 8888 and receipts() == count + 1 and treasury() == gold + 111
        assert sql(f"SELECT count(*) FROM items WHERE id='{sacrifice}'") == [["0"]]
        assert sql(f"SELECT count(*) FROM items WHERE id IN ('{first}','{second}') AND rarity='epic'") == [["1"]]
    print("ok one sacrifice shared by two upgrades")


def repair_dues(program, who):
    """Competing repairs and the last point of an equipped weapon's maximum."""
    sword, = blades(who, 7350, 1)
    sql(f"UPDATE items SET current_durability=50 WHERE id='{sword}'")
    put(who, 125, last=FUTURE)
    start = treasury()
    member = f"SELECT total_turns_contributed,weekly_turns_contributed,last_active_at FROM guild_members WHERE player_id='{who}';"
    before = sql(member)
    assert before[0][:2] == ["20", "20"]
    with server(program) as s, ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(s.ask, "POST", "/api/v1/inventory/repair", who, {"itemId": sword}) for _ in range(2)]
        answers = [job.result() for job in jobs]
        assert all(code == 200 for code, _, _ in answers), answers
        assert sorted(body["repaired"] for _, body, _ in answers) == [False, True], answers
        assert turns(who) == 75 and treasury() == start and sql(member) == before
        sql(f"""
            UPDATE items SET current_durability=0, max_durability=1 WHERE id='{sword}';
            INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{who}','main_hand','{sword}')
            ON CONFLICT (player_id,slot) DO UPDATE SET item_id=excluded.item_id;
        """)
        for paid in (True, False):
            status, body, _ = s.ask("POST", "/api/v1/inventory/repair-equipped", who, {})
            assert status == 200 and body["repaired"] is paid, body
            assert body["totalTurnCost"] == (75 if paid else 0), body
            if paid:
                assert body["items"][0]["destroyed"] and body["stateUpdates"]["inventoryRemoved"] == [sword], body
            assert turns(who) == 0 and treasury() == start and sql(member) == before
        assert sql(f"""
            SELECT count(*) FROM items WHERE id='{sword}';
            SELECT item_id IS NULL FROM player_equipment WHERE player_id='{who}' AND slot='main_hand';
        """) == [["0"], ["t"]]
    print("ok duplicate and equipped repairs, 125 turns debited, no guild credit, broken item and slot cleared")


def accounts_and_loot(program, owner, guest):
    session, uid = player(7400), player(7401)
    sql(f"""
        UPDATE players SET current_zone_id='goods-town' WHERE id IN ('{owner}','{guest}');
        INSERT INTO items (id,template_id,owner_id,quantity,in_stash)
        VALUES ('{uid}','trial-tpl-sword','{owner}',1,true);
        INSERT INTO rattle.pending_loot(player_id,session_id,items,expires_at) VALUES
        ('{owner}', '{session}', '[{{"templateId":"trial-tpl-sword","templateName":"Trial Sword","rarity":"common",
            "quantity":1,"currentDurability":100,"maxDurability":100,
            "bonusStats":{{"critDamage":0.22999999999999998}}}}]', 4102444800000);
    """)
    grant = "/api/v1/admin/items/grant"
    payload = {"templateId": "trial-tpl-chest", "rarity": "rare", "quantity": 2}
    claim = "/api/v1/inventory/loot/claim"
    selection = {"sessionId": session, "selectedIndices": [0, 0]}
    with server(program) as s, ThreadPoolExecutor(2) as pool:
        status, body, _ = s.ask("POST", "/api/v1/inventory/stash/withdraw/batch", guest, {"itemIds": [uid]})
        assert status == 200 and body["withdrawnCount"] == 0 and body["stateUpdates"]["inventoryAdded"] == [], body
        assert s.ask("POST", claim, guest, selection)[0] == 404
        jobs = [pool.submit(s.ask, "POST", claim, owner, selection) for _ in range(2)]
        replies = sorted((job.result() for job in jobs), key=lambda r: r[0])
        assert [r[0] for r in replies] == [200, 404], replies
        # The original's driver writes 16 digits.
        (kept,) = replies[0][1]["stateUpdates"]["inventoryAdded"]
        assert kept["bonusStats"] == {"critDamage": 0.23}, kept
        assert sql(f"SELECT count(*) FROM items WHERE owner_id='{owner}' AND template_id='trial-tpl-sword'") == [["2"]]
        account = sql(f"SELECT account_id FROM players WHERE id='{guest}'")[0][0]
        s.tokens[guest] = token(guest, accountId=account)
        assert s.ask("POST", grant, guest, payload)[0] == 403
        sql(f"UPDATE accounts SET role='admin' WHERE id=(SELECT account_id FROM players WHERE id='{guest}')")
        for query in ("_", "%25"):
            status, body, _ = s.ask("GET", "/api/v1/admin/items/templates?search=" + query, guest)
            assert status == 200 and body["templates"] == [], body
        status, body, _ = s.ask("POST", grant, guest, payload)
        assert status == 200 and len(body["items"]) == 2, body
        assert all(piece["rarity"] == "rare" and piece["bonusStats"] for piece in body["items"])
        for expected in (True, False):
            status, body, _ = s.ask("POST", grant, guest, {"templateId": BAR, "quantity": 1})
            assert status == 200 and body["item"]["created"] is expected, body
        assert sql(f"""SELECT sum(quantity) FROM items WHERE owner_id='{guest}' AND template_id='{BAR}';
            SELECT count(*) FROM activity_logs WHERE player_id='{guest}' AND result->>'action'='grant_item';""") == [["2"], ["3"]]
    print("ok ownership, pending loot claimed once, administrator guard, audited gear and stack grants")


def returning_crafters():
    """The War Room gives 5% XP. Equipment reads it before the tax, a stack after the credit."""
    with server("./standstill") as s:
        for number, output, room, xp in ((621, "trial-tpl-sword", 20, 100), (622, BAR, 1, 105), (623, BAR, 0, 100)):
            who = player(number)
            sql(f"""
                UPDATE players SET current_zone_id='goods-town' WHERE id='{who}';
                UPDATE guilds SET level=1, treasury_turns=215000-{room} WHERE id='goods-guild';
                INSERT INTO guild_members(guild_id,player_id,last_active_at)
                VALUES ('goods-guild','{who}',{NOW}-interval '3 days');
                INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) VALUES ('skill-{who}','{who}','refining',{NOW});
                INSERT INTO items(id,template_id,owner_id,quantity) VALUES ('ore-{who}','{ORE}','{who}',6);
                UPDATE crafting_recipes SET result_template_id='{output}' WHERE id='{RECIPE}';
            """)
            status, reply, _ = s.ask("POST", CRAFT, who, {"recipeId": RECIPE, "quantity": 2})
            assert status == 200 and reply["tax"]["amount"] == 20 and reply["xp"]["xpAfterEfficiency"] == xp, (status, reply)
            assert sql(f"""SELECT total_turns_contributed,last_active_at={NOW},xp FROM guild_members JOIN player_skills USING(player_id)
                           WHERE player_id='{who}' AND skill_type='refining'""") == [[str(room), "t" if room else "f", str(xp)]]
    print("ok returning crafters, equipment and stacks with a full or partial tax credit or none")


if __name__ == "__main__":
    equipment_view(sys.argv[1])
    test_bag_gear(sys.argv[1])
    group = [player(i) for i in (602, 603, 604, 605)]
    seed_workshop(*group)
    check_prices(sys.argv[1])
    race_craft(sys.argv[1], group)
    race_upgrade(sys.argv[1], group[0])
    lost_upgrade(sys.argv[1], group[1])
    repair_dues(sys.argv[1], group[2])
    accounts_and_loot(sys.argv[1], player(606), player(607))
    lost_purchases(sys.argv[1])
    sale_and_stash(sys.argv[1])
    returning_crafters()
