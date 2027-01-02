"""The endless dungeon: a run from the entrance to its end, fights by the plan and by hand, and the ranking.

    dungeon.py SERVER [NAME...]

Only for the closed box. The other trials know the original's 87 tables, so each case makes the three new ones with
dungeon.sql and drops them again.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import time

from announced import COUNTER, save, steps, tables, when
from attributes import DOUBLE, GROWTH, HEALTH, WELLS
from awards import NEXT_DAY, WEEK_END, WEEK_START
from battle import NOW
from check import dice, held, ids, player, put, put_many, run_tests, seeded, server, sql, standstill, token, turns, waits
from faults import fresh_players
from shared_numbers import change, table

BASE, LOGS = "/api/v1/dungeon", "/api/v1/combat/logs"
# The Monday before the day on which the server's clock stands still.
WEEK = "2026-06-15"
# A bank that gains nothing, whatever that clock says.
LATER = "TIMESTAMP '2099-01-01'"
OFFER = ["keen_edge", "stout_heart", "treasure_sense"]
CHANGED = 409, "DUNGEON_CHANGED"
A, B = player(1), player(3)
FIGHT = "COMBAT_CONSTANTS.ENCOUNTER_TURN_COST"
LIGHT = {"actionId": "light_attack", "intendedActionId": "light_attack"}


@contextmanager
def dungeon():
    sql(Path("dungeon.sql").read_text())
    try:
        yield
    finally:
        sql("DROP TABLE dungeon_records, dungeon_runs, dungeon_floors")


def cellar():
    """Two players with 1,000 turns and some old wounds, and a family of rats. Some fall at the first hit and carry four tails, some
    last for a few rounds and carry a tooth, and one kills everybody at once."""
    fresh_players()
    put_many((A, B), 1000, last=LATER)
    sql(f"""
        INSERT INTO zones(id,name,travel_cost,zone_type,is_starter) VALUES ('wood','Forest Edge',1,'wild',false),('town','Haven',1,'town',true);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large) VALUES ('rats','Rats','Nest','Nest','Nest');
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('weak','Field Mouse','wood',1,1000,0,0,1,1,100),('tough','Forest Rat','wood',10,1000,0,0,1,1,100),
                ('deadly','Giant Rat','wood',100000,1000,0,0,5000,5000,100);
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role) VALUES ('rats','weak','trash'),('rats','tough','trash');
        INSERT INTO zone_mob_families(zone_id,mob_family_id,min_size,max_size) VALUES ('wood','rats','small','large');
        INSERT INTO item_templates(id,name,item_type,stackable) VALUES ('tail','Rat Tail','resource',true),('tooth','Rat Tooth','resource',true),
            ('blade','Blade','weapon',false);
        INSERT INTO drop_tables(id,mob_template_id,item_template_id,drop_chance,min_quantity,max_quantity)
            VALUES ('tails','weak','tail',1,4,4),('teeth','tough','tooth',1,1,1),('blades','tough','blade',0,1,1);
        INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at)
            SELECT 'hand-'||id,id,'melee',{NOW} FROM players WHERE id IN ({ids((A, B))});
        UPDATE players SET current_zone_id='wood',current_hp=40,attributes='{{"dexterity":150}}',last_hp_regen_at={NOW},
            last_stamina_regen_at={NOW},last_mana_regen_at={NOW} WHERE id IN ({ids((A, B))});
    """)


def floor(number, *monsters):
    """Decides what waits on a floor, instead of leaving it to the dice. An elite or a mini-boss has that behind its name."""
    mobs = [{"slot": i, "mobTemplateId": name, "role": role or "trash", "prefix": None}
            for i, (name, _, role) in enumerate(monster.partition(" ") for monster in monsters)]
    sql(f"INSERT INTO dungeon_floors VALUES ('{WEEK}',{number},'rats','{json.dumps(mobs)}','{json.dumps(OFFER)}')")


def ask(s, step="", body=None, who=A, seed=1):
    status, answer, _ = s.ask("POST" if step else "GET", f"{BASE}/{step}" if step else BASE, who, body, headers={"x-request-id": seeded(seed)})
    return status, answer if status == 200 else answer["error"]["code"]


def ok(s, step="", body=None, **more):
    status, answer = ask(s, step, body, **more)
    assert status == 200, (step, body, status, answer)
    return answer


def tails(quantity, kind="tail"):
    return [{"itemTemplateId": kind, "name": "Rat Tail", "itemType": "resource", "quantity": quantity}]


def give(quantity):
    """The run has found so many tails."""
    sql(f"""UPDATE dungeon_runs SET loot='[{{"itemTemplateId":"tail","quantity":{quantity}}}]'""")


def bag(who=A):
    return int(sql(f"SELECT COALESCE(sum(quantity),0) FROM items WHERE owner_id='{who}' AND template_id='tail'")[0][0])


def outside(who=A):
    """What a fight in the dungeon leaves alone."""
    return sql(f"SELECT current_hp,is_recovering,current_zone_id FROM players WHERE id='{who}'")[0]


def log(s, outcome="victory"):
    """The newest entry of the history, in the list and in full."""
    entry = s.ask("GET", f"{LOGS}?source=dungeon_floor&outcome={outcome}", A)[1]["logs"][0]
    return entry, s.ask("GET", f"{LOGS}/{entry['logId']}", A)[1]["combat"]


def near(value):
    """The history keeps 16 digits of a fraction, like the original. So these compare fewer."""
    if isinstance(value, dict):
        return {key: near(part) for key, part in value.items()}
    return [near(part) for part in value] if isinstance(value, list) else round(value, 12) if isinstance(value, float) else value


def descends(program):
    """From the entrance over a cleared floor and its bonus to the next floor, with the plan in the fight."""
    cellar()
    with dungeon(), server(standstill(program)) as s:
        floor(1, "weak", "weak", "weak")
        floor(2, "weak")
        assert ok(s) == {"week": WEEK, "weekEndsAt": "2026-06-22T00:00:00.000Z", "run": None, "ranking": [], "ownRank": None}, ok(s)
        for step, body in (("fight", None), ("start", None), ("round", {}), ("bonus", {"bonusId": "mending"}), ("leave", None)):
            assert ask(s, step, body) == (404, "NO_DUNGEON_RUN"), step

        most = s.ask("GET", "/api/v1/hp", A)[1]["maxHp"]
        mice = [{"mobId": f"encounter-mob-{i}", "slot": i, "name": "Field Mouse", "prefix": None, "role": "trash", "hp": 1, "maxHp": 1} for i in range(3)]
        run = ok(s, "enter")["run"]
        own = run.pop("player")
        assert run == {"week": WEEK, "level": 1, "state": "ready", "depth": 0, "bonuses": [], "bonusOffer": [], "loot": [],
                       "nextFloor": {"floor": 1, "mobFamilyName": "Rats", "mobs": mice, "turnCost": 150}, "fight": None}, run
        assert own["hp"] == own["maxHp"] == most and own["stamina"] == own["maxStamina"] > 0 and own["mana"] == own["maxMana"] > 0, own
        assert ask(s, "enter") == (409, "DUNGEON_RUN_EXISTS")

        won = ok(s, "fight")
        # Each of the three mice once, and half as often again for the plan.
        found = won["found"]
        assert found in [tails(4 * drops) for drops in range(3, 7)], found
        assert (won["outcome"], won["floor"], won["initialMobs"], won["byHand"], won["payout"]) == ("cleared", 1, mice, False, None), won
        assert [one["roundNumber"] for one in won["rounds"]] == list(range(1, len(won["rounds"]) + 1)), won["rounds"]
        assert [won["turns"][key] for key in ("previousTurns", "spent", "currentTurns")] == [1000, 150, 850] and turns(A) == 850, won["turns"]
        assert [(grant["skillType"], grant["xpGained"]) for grant in won["skillXpGrants"]] == [("melee", 180)], won["skillXpGrants"]
        assert "questProgress" not in won and bag() == 0 and outside() == ["40", "f", "wood"], outside()
        run = won["run"]
        assert (run["state"], run["depth"], run["bonusOffer"], run["loot"], run["nextFloor"]["floor"], run["fight"]) == (
            "choosing", 1, OFFER, found, 2, None), run

        assert ask(s, "fight") == ask(s, "start") == ask(s, "round", {}) == CHANGED
        assert ask(s, "bonus", {"bonusId": "mending"}) == (400, "BONUS_NOT_OFFERED"), "a bonus that is not on offer"
        for body in ({"bonusId": "toString"}, {"bonusId": 1}, {}, None):
            assert ask(s, "bonus", body) == (400, "VALIDATION_ERROR"), body
        after = ok(s, "bonus", {"bonusId": "stout_heart"})["run"]
        raised = (most * 108 + 50) // 100
        assert after == {**run, "state": "ready", "bonuses": ["stout_heart"], "bonusOffer": [],
                         "player": {**run["player"], "hp": run["player"]["hp"] + raised - most, "maxHp": raised}}, (run, after)
        seen = ok(s)
        level, = sql(f"SELECT character_level FROM players WHERE id='{A}'")[0]
        assert seen["run"] == after and seen["ranking"] == [seen["ownRank"]] == [
            {"rank": 1, "playerId": A, "username": "Trial1", "characterLevel": int(level), "isBot": False, "depth": 1}], seen

        entry, fight = log(s)
        assert [entry[key] for key in ("source", "outcome", "siteName", "zoneName", "mobFamilyName", "siteRoom", "siteMode", "roundCount", "xpGained")] == [
            "dungeon_floor", "cleared", "Endless Dungeon", "Endless Dungeon", "Rats", 1, "auto", len(won["rounds"]), 180], entry
        assert near(fight["rounds"]) == near(won["rounds"]) and (fight["initialMobs"], fight["rewards"]["xp"]) == (mice, 180), fight
        assert [(loot["itemTemplateId"], loot["itemName"], loot["quantity"]) for loot in fight["rewards"]["loot"]] == [
            ("tail", "Rat Tail", found[0]["quantity"])], fight["rewards"]
        assert sql(f"SELECT turns_spent FROM activity_logs WHERE player_id='{A}'") == [["150"]]


def spoils(program):
    """Every monster drops what it carries. An elite does that twice and a mini-boss three times, five floors deeper as often again.
    The plan alone gets half as much again, and a second Treasure Sense adds half of the first one."""
    cellar()
    sql(f"""UPDATE mob_templates SET hp=1; UPDATE players SET attributes='{{"dexterity":50,"vitality":100}}' WHERE id='{A}'""")
    with dungeon(), server(standstill(program)) as s:
        for number, monsters, bonuses, alone, drops in (
            (1, ("tough", "weak elite"), [], False, [("tooth", 1), ("tail", 8)]),
            (6, ("weak", "tough elite"), [], False, [("tail", 8), ("tooth", 4)]),
            (11, ("tough mini_boss", "weak"), [], False, [("tooth", 9), ("tail", 12)]),
            (16, ("weak elite",), ["treasure_sense"] * 2, False, [("tail", 44)]),
            (21, ("weak elite",), [], True, [("tail", 60)]),
        ):
            floor(number, *monsters)
            if number == 1:
                ok(s, "enter")
            sql(f"UPDATE dungeon_runs SET floor={number},state='ready',bonuses='{json.dumps(bonuses)}'")
            if not alone:
                ok(s, "start")
                answer = ok(s, "round", {"action": "light_attack"})
            if alone or answer["outcome"] == "ongoing":
                answer = ok(s, "fight")
            found = [(item["itemTemplateId"], item["quantity"]) for item in answer["found"]]
            assert (answer["byHand"], found) == (not alone, drops), (number, found)


def by_hand(program):
    """A fight over several requests, at two servers of this kind. It costs its turns at the start, takes the player's moves and
    targets, and the plan can end it."""
    cellar()
    program = standstill(program)
    with dungeon(), server(program) as s, server(program) as t:
        floor(1, "weak", "tough")
        ok(s, "enter")
        begun = ok(s, "start")
        assert begun["turns"]["spent"] == 100 and turns(A) == 900 and begun["run"]["state"] == "fighting", begun
        assert begun["run"]["fight"] == {"telegraphs": [], "rounds": [], "byHand": False, "nextAction": LIGHT, "potions": {}}, begun["run"]["fight"]
        assert ask(s, "start") == ask(s, "bonus", {"bonusId": "keen_edge"}) == CHANGED

        before = sql("SELECT * FROM dungeon_runs")
        for action in ("meteor_strike", "toString"):
            assert ask(s, "round", {"action": action}) == (400, "UNKNOWN_ACTION"), action
        for body in ({"action": ""}, {"action": 1}, {"targetMobSlot": -1}, {"targetMobSlot": 0.5}):
            assert ask(s, "round", body) == (400, "VALIDATION_ERROR"), body
        assert sql("SELECT * FROM dungeon_runs") == before, "a refused move has changed the run"

        attacks = lambda answer: answer["rounds"][0]["log"]["phases"]["playerAttacks"]
        first = ok(s, "round", {"action": "defend"}, seed=2)
        assert (first["outcome"], first["byHand"], first["found"], first["payout"], first["skillXpGrants"]) == ("ongoing", True, [], None, []), first
        assert "turns" not in first and [one["roundNumber"] for one in first["rounds"]] == [1] and attacks(first) == [], first
        assert first["run"]["player"]["hp"] < first["run"]["player"]["maxHp"], first["run"]["player"]
        second = ok(t, "round", {"action": "light_attack", "targetMobSlot": 1}, seed=3)
        assert [attack["targetMobId"] for attack in attacks(second)] == ["encounter-mob-1"], attacks(second)
        third = ok(s, "round", {}, seed=4)
        assert [attack["actionId"] for attack in attacks(third)] == ["light_attack"], attacks(third)
        assert third["run"]["fight"]["rounds"] == first["rounds"] + second["rounds"] + third["rounds"], third["run"]["fight"]
        assert ok(t)["run"] == third["run"], "a look at another server changes something"

        rest = ok(t, "fight", seed=5)
        assert (rest["outcome"], rest["byHand"], rest["rounds"][0]["roundNumber"], rest["run"]["depth"]) == ("cleared", True, 4, 1), rest
        assert "turns" not in rest and turns(A) == 900
        entry, fight = log(s)
        assert (entry["siteMode"], entry["roundCount"]) == ("manual", 3 + len(rest["rounds"])), entry
        assert near(fight["rounds"]) == near(third["run"]["fight"]["rounds"] + rest["rounds"]), fight["rounds"]
        assert sql("SELECT state,fight IS NULL FROM dungeon_runs") == [["choosing", "t"]]


def announces(program):
    """The monsters show their strong attacks, also in a world without the two tables of template_parts.sql. With them the template
    answers, and a counter costs a monster its next move. A move by hand takes the place of the whole template. Another template in
    the middle of a fight is one, too, but not before the first round, and not the same one saved again."""
    cellar()
    sql("UPDATE mob_templates SET hp=900,damage_min=20,damage_max=20 WHERE id='tough'")

    def starts(seed):
        first, second, *_ = (int(3 * draw) for draw, _ in zip(dice(seed), range(2)))
        return first, second

    # Three moves, and the last one is strong. The first monster begins with it, the second one with the first.
    seed = next(n for n in range(0, 2**32, 2**24) if starts(n) == (2, 0))
    told = lambda warnings: [(w["mobId"][-1], w["actionId"], w["damageType"]) for w in warnings]
    blows = [(mob, "trash_heavy_blow", "physical") for mob in "01"]
    defences = lambda answer: [defence["actionId"] for defence in answer["rounds"][0]["log"]["phases"]["defences"]]

    with dungeon(), server(standstill(program)) as s:
        def begin():
            if ok(s)["run"]:
                ok(s, "leave")
            ok(s, "enter")
            return ok(s, "start", seed=seed)["run"]["fight"]

        def play(number, **move):
            answer = ok(s, "round", move, seed=number)
            assert told(answer["telegraphs"]) == blows[:1] and answer["run"]["fight"]["telegraphs"] == answer["telegraphs"], answer["telegraphs"]
            return answer

        floor(1, "tough", "tough")
        fight = begin()
        assert (told(fight["telegraphs"]), fight["nextAction"]) == (blows[:1], LIGHT), ("announced before the first round", fight)
        later = [told(play(number)["rounds"][0]["log"]["telegraphs"]) for number in (1, 2, 3)]
        assert later == [[], blows[1:], blows[:1]], ("announced after each round", later)
        ok(s, "leave")
        ok(s, "enter")
        assert told(ok(s, "fight", seed=seed)["telegraphs"]) == blows[:1]

        with tables():
            plan = save(s, A, slots=steps(["normal_attack"]), reactions=[COUNTER])
            begun = begin()["nextAction"]
            assert begun == {"actionId": "counter", "intendedActionId": "counter"}, ("the next move", begun)
            first, second = play(1), play(2)
            moves = [action["actionId"] for action in second["rounds"][0]["log"]["phases"]["mobActions"]]
            assert (defences(first), moves[0], second["byHand"]) == (["counter"], "staggered", False), (defences(first), moves)
            for move, answers in ({"action": "light_attack"}, []), ({"targetMobSlot": 1}, ["counter"]):
                begin()
                assert defences(play(1, **move)) == answers, ("a move by hand", move)

            def react(threshold):
                save(s, A, "/" + plan["id"], reactions=[when("physical_announced", threshold, "counter")])

            begin()
            by_hand = []
            for number, thresholds in enumerate([[2], [2], [3, 2], [3]], 1):
                for threshold in thresholds:
                    react(threshold)
                    shown = ok(s)["run"]["fight"]["byHand"]
                by_hand += [(shown, play(number)["byHand"])]
            assert by_hand == [(False, False)] * 3 + [(True, True)], ("another template", by_hand)


def prices(program):
    """Each monster costs what the shared table asks for a fight at that moment."""
    cellar()
    with table(), dungeon(), server(standstill(program)) as s:
        floor(1, "weak", "weak")
        floor(2, "weak", "weak", "weak")
        change(FIGHT, 70)
        for number, step, price in (1, "fight", 1), (2, "start", 90):
            shown = ok(s, "bonus", {"bonusId": "keen_edge"}) if number == 2 else ok(s, "enter")
            assert shown["run"]["nextFloor"]["turnCost"] == 70 * (number + 1), ("the next floor", shown["run"]["nextFloor"])
            change(FIGHT, price)
            before, spent = turns(A), ok(s, step)["turns"]["spent"]
            assert spent == before - turns(A) == price * (number + 1), (step, price, spent)
            change(FIGHT, 70)


def strengths(program):
    """The numbers for attributes count here too. A fight by hand keeps what they gave at its start, and the way between two floors
    follows the table."""
    cellar()
    sql(f"""UPDATE players SET attributes='{{"vitality":20,"spirit":20,"speed":20}}' WHERE id='{A}'""")
    most = lambda answer: [answer["run"]["player"][name] for name in ("maxHp", "maxStamina", "maxMana")]
    blows = lambda answer: [attack["actionLabel"] for one in answer["rounds"] for attack in one["log"]["phases"]["playerAttacks"]]
    with table(), dungeon(), server(standstill(program)) as s:
        for number in (1, 2):
            floor(number, "tough")
        health, *wells = most(ok(s, "enter"))
        assert health == 200, health
        for key, value in (HEALTH, 3), (GROWTH, 10), (WELLS, 5), (DOUBLE, 0.05):
            change(key, value)
        better = [170, *(well + 100 for well in wells)]
        assert most(ok(s)) == better, ("the table", most(ok(s)))
        ok(s, "leave")
        assert ok(s, "enter")["run"]["player"]["stamina"] == better[1]
        ok(s, "start")
        # Each hit lands twice. Now Speed and Spirit are worth nothing again.
        change(DOUBLE, 0)
        change(WELLS, 0)
        struck = ok(s, "round", {"action": "light_attack"})
        assert (blows(struck), most(struck)) == (["Light Attack", "Light Attack (double hit)"], better), ("a fight that has begun", blows(struck), most(struck))
        rest = ok(s, "fight")
        assert rest["outcome"] == "cleared" and "Light Attack (double hit)" in blows(rest) and most(rest) == [170, *wells], (blows(rest), most(rest))
        ok(s, "bonus", {"bonusId": "keen_edge"})
        fresh = blows(ok(s, "fight"))
        assert set(fresh) == {"Light Attack"}, ("a new fight", fresh)


def potions(program):
    """A potion leaves the backpack in the round that drinks it. Nobody can drink another one right after it.
    One with an amount that the rules don't know stays there, as in a world raid."""
    cellar()
    sql(f"""INSERT INTO item_templates(id,name,item_type,stackable,consumable_effect)
                VALUES ('bottle','Bottle','consumable',true,'{{"type":"heal_flat","value":50}}'),
                       ('odd','Odd Bottle','consumable',true,'{{"type":"heal_flat","value":37}}');
            INSERT INTO items(id,template_id,owner_id,quantity) VALUES ('bottles','bottle','{A}',2),('odd','odd','{A}',1);""")
    with dungeon(), server(standstill(program)) as s:
        floor(1, "tough")
        ok(s, "enter")
        sql("UPDATE dungeon_runs SET hp=20")
        assert ok(s, "start")["run"]["fight"]["potions"] == {"hp": 2}
        health = 20
        for left in (1, 0):
            answer = ok(s, "round", {"action": "use_hp_potion"}, seed=5 + left)
            run, updates = answer["run"], answer["stateUpdates"]
            assert run["fight"]["potions"] == ({"hp": left} if left else {}) and run["player"]["hp"] > health, (left, run)
            health = run["player"]["hp"]
            assert sql("SELECT quantity FROM items WHERE id='bottles'") == ([[str(left)]] if left else []), ("bottles", left)
            assert ([item["id"] for item in updates.get("inventoryUpdated", [])], updates.get("inventoryRemoved", [])) == (
                (["bottles"], []) if left else ([], ["bottles"])), updates
            if left:
                sick = ok(s, "round", {"action": "use_hp_potion"}, seed=8)
                assert sick["run"]["fight"]["potions"] == {"hp": 1} and sick["stateUpdates"] == {}, sick
                health = sick["run"]["player"]["hp"]
                sql("UPDATE dungeon_runs SET fight=jsonb_set(fight,'{room,effects}','[]')")
        assert sql("SELECT quantity FROM items WHERE id='odd'") == [["1"]]


def leaves(program):
    """Whoever leaves takes everything home. Running away from a fight costs half, like a defeat."""
    cellar()
    with dungeon(), server(standstill(program)) as s:
        floor(1, "weak")
        for state, step, kept in (("ready", None, 9), ("choosing", "fight", 9), ("fighting", "start", 5)):
            ok(s, "enter")
            if step:
                assert ok(s, step)["run"]["state"] == state
            give(9)
            before, answer = bag(), ok(s, "leave")
            assert answer["payout"] == {"loot": tails(kept), "pendingLootSessionId": None} and bag() == before + kept, (state, answer)
            stack, = answer["stateUpdates"]["inventoryUpdated" if before else "inventoryAdded"]
            assert stack["quantity"] == before + kept and answer["stateUpdates"]["materialTotals"] == {"tail": before + kept}, (state, answer)
            assert ask(s, "leave") == (404, "NO_DUNGEON_RUN") and ok(s)["run"] is None, state
        ok(s, "enter")
        assert ok(s, "leave") == {"payout": {"loot": [], "pendingLootSessionId": None}, "stateUpdates": {}}, "a run without loot"
        assert turns(A) == 900 and outside() == ["40", "f", "wood"], outside()


def flees(program):
    """Whoever runs away from a fight has worn the gear in it. How much is only known to the kind of server that began it."""
    cellar()
    sql(f"""INSERT INTO item_templates(id,name,item_type,slot) VALUES ('cap','Cap','armor','head');
            INSERT INTO items(id,template_id,owner_id,current_durability,max_durability) VALUES ('old-cap','cap','{A}',50,100);
            INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{A}','head','old-cap');""")
    worn = lambda: float(sql("SELECT current_durability FROM items WHERE id='old-cap'")[0][0])
    with dungeon(), server(standstill(program)) as s:
        floor(1, "tough", "tough", "tough")
        for elsewhere in (False, True):
            ok(s, "enter")
            ok(s, "start")
            hero = ok(s, "round", {"action": "defend"})["run"]["player"]
            assert hero["hp"] < hero["maxHp"], "nobody has hit the player"
            if elsewhere:
                sql("""UPDATE dungeon_runs SET fight='{"server":"typescript"}'""")
            before = worn()
            updates = ok(s, "leave")["stateUpdates"]
            assert (worn() == before) == elsewhere, (elsewhere, before, worn())
            assert [item["id"] for item in updates.get("inventoryUpdated", [])] == ([] if elsewhere else ["old-cap"]), updates


def full(program):
    """What has no room in the backpack waits for the player, who makes room and takes it."""
    cellar()
    with dungeon(), server(standstill(program)) as s:
        floor(1, "weak")
        ok(s, "enter")
        give(9)
        sql(f"INSERT INTO items(id,template_id,owner_id) SELECT 'blade-'||i,'blade','{A}' FROM generate_series(1,500) i")
        answer = ok(s, "leave")
        session = answer["payout"]["pendingLootSessionId"]
        assert session and answer["payout"]["loot"] == tails(9) and answer["stateUpdates"] == {} and bag() == 0, answer
        sql("DELETE FROM items WHERE template_id='blade'")
        status, body, _ = s.ask("POST", "/api/v1/inventory/loot/claim", A, {"sessionId": session, "selectedIndices": [0]})
        assert status == 200 and bag() == 9, (status, body, bag())


def defeats(program):
    """A defeat ends the run and costs half of the loot, or less with a safe bag. Outside nothing happens."""
    cellar()
    with dungeon(), server(standstill(program)) as s:
        floor(1, "deadly")
        for bonuses, kept in ("[]", 5), ('["safe_bag"]', 6), ('["safe_bag","safe_bag"]', 7):
            ok(s, "enter")
            give(9)
            sql(f"UPDATE dungeon_runs SET bonuses='{bonuses}'")
            before, lost = bag(), ok(s, "fight")
            assert (lost["outcome"], lost["run"], lost["found"], lost["skillXpGrants"]) == ("defeated", None, [], []), lost
            assert lost["payout"] == {"loot": tails(kept), "pendingLootSessionId": None} and bag() == before + kept, lost["payout"]
            assert outside() == ["40", "f", "wood"], outside()
        seen = ok(s)
        assert (seen["run"], seen["ranking"], seen["ownRank"]) == (None, [], None), seen
        entry, fight = log(s, "defeat")
        assert (entry["outcome"], entry["xpGained"], fight["rewards"]) == ("defeated", 0, {"xp": 0, "loot": []}), (entry, fight)
        assert turns(A) == 850 and sql("SELECT count(*) FROM player_stats WHERE total_deaths>0") == [["0"]]


def twice(program):
    """Of two requests at the same moment one counts. The other one changes nothing and costs nothing."""
    cellar()

    def at_once(step, body):
        with ThreadPoolExecutor(2) as pool:
            with held(f"players WHERE id='{A}'"):
                both = [pool.submit(ask, s, step, body, seed=seed) for seed in (1, 2)]
                waits()
                time.sleep(0.2)
                assert not any(one.done() for one in both), step
            return sorted((one.result() for one in both), key=lambda answer: answer[0])

    with dungeon(), server(standstill(program)) as s:
        floor(1, "weak")
        floor(2, "tough")
        for step, body in (("enter", None), ("fight", None), ("bonus", {"bonusId": "keen_edge"}), ("start", None), ("round", {}), ("leave", None)):
            if step == "leave":
                give(8)
            (status, answer), late = at_once(step, body)
            assert status == 200 and late == ((409, "DUNGEON_RUN_EXISTS") if step == "enter" else CHANGED), (step, answer, late)
            if step == "round":
                assert len(answer["run"]["fight"]["rounds"]) == 1 and answer["run"]["bonuses"] == ["keen_edge"], answer["run"]
        assert turns(A) == 900 and answer["payout"]["loot"] == tails(4) and bag() == 4, (turns(A), answer)
        assert sql(f"SELECT count(*) FROM activity_logs WHERE player_id='{A}'") == [["1"]]


def elsewhere(program):
    """A fight that another kind of server began goes on there. Here the player sees the run without it, and can leave.
    So it is with a fight that an older version of this server has kept in another form."""
    cellar()
    with dungeon(), server(standstill(program)) as s:
        floor(1, "tough")
        for left, kept in ((950, """'{"server":"typescript","participant":{}}'"""),
                           (900, "jsonb_set(fight,'{room,base,attributes}','[5]')")):
            ok(s, "enter")
            begun = ok(s, "start")["run"]
            assert sql("SELECT fight->>'server' FROM dungeon_runs") == [["rattle"]]
            sql(f"UPDATE dungeon_runs SET fight={kept}")
            before = sql("SELECT * FROM dungeon_runs")
            assert ok(s)["run"] == {**begun, "fight": None}, ok(s)["run"]
            for step, body in (("round", {}), ("round", {"action": "defend"}), ("fight", None)):
                assert ask(s, step, body) == (409, "DUNGEON_FIGHT_ELSEWHERE"), (step, body)
            assert sql("SELECT * FROM dungeon_runs") == before, "a refusal has changed the run"
            give(8)
            assert ok(s, "leave")["payout"]["loot"] == tails(4) and turns(A) == left


def floors(program):
    """Whoever gets to a floor first rolls it for everybody, also if two come at the same moment to two servers. A named leader of the
    family leads it, also one by the older name of the role."""
    cellar()
    sql("""INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
               VALUES ('king','Rat King','wood',20,1000,0,0,1,1,100);
           INSERT INTO mob_family_members(mob_family_id,mob_template_id,role) VALUES ('rats','king','boss')""")
    program, plain, leaders = standstill(program), 0, {5: "elite", 10: "mini_boss", 500: "mini_boss", 9995: "elite"}
    with dungeon(), server(program) as s, server(program) as t, ThreadPoolExecutor(2) as pool:
        floor(3, "tough", "weak")
        for who in (A, B):
            ok(s, "enter", who=who)
        for number in (2, 3, 4, 5, 10, 500, 9995):
            sql(f"UPDATE dungeon_runs SET floor={number}")
            one, two = pool.map(lambda visit: ok(visit[0], who=visit[1], seed=visit[2])["run"]["nextFloor"], ((s, A, number), (t, B, number + 7)))
            (mobs, offer), = sql(f"SELECT mobs,bonus_offer FROM dungeon_floors WHERE week='{WEEK}' AND floor={number}")
            assert one == two and one["floor"] == number and one["turnCost"] == 50 * len(one["mobs"]), (one, two)
            saved = [(mob["slot"], mob["role"], mob["prefix"]) for mob in json.loads(mobs)]
            assert [(mob["slot"], mob["role"], mob["prefix"]) for mob in one["mobs"]] == saved and len(set(json.loads(offer))) == 3, (one, mobs, offer)
            roles = [mob["role"] for mob in one["mobs"]]
            leader = leaders.get(number)
            assert len(roles) in ((2, 3) if leader else (2, 3, 4)) and roles == ["trash"] * (len(roles) - bool(leader)) + [leader] * bool(leader), roles
            kings = [mob["role"] for mob in one["mobs"] if mob["name"].endswith("Rat King")]
            assert kings == ["mini_boss"] * (leader == "mini_boss"), ("the leader", number, kings)
            percent = 80 + 8 * (number - 1) + (number - 1) ** 2 // 3
            for mob in one["mobs"]:
                if mob["role"] == "trash" and not mob["prefix"]:
                    plain += 1
                    assert mob["hp"] == mob["maxHp"] == max({"Field Mouse": 1, "Forest Rat": 10}[mob["name"]] * percent // 100, 1), (number, mob)
        assert [mob["name"] for mob in ok(s)["run"]["nextFloor"]["mobs"]] and plain > 4, plain
        assert sql("SELECT mobs->0->>'mobTemplateId',jsonb_array_length(mobs) FROM dungeon_floors WHERE floor=3") == [["tough", "2"]]
        # Nothing is too strong to be fought.
        lost = ok(s, "fight")
        assert lost["outcome"] == "defeated" and lost["floor"] == 9995, lost["outcome"]
        # The tables hold no deeper floor than this one, so the way down ends there.
        deepest = 2**31 - 1
        sql(f"UPDATE dungeon_runs SET floor={deepest},state='choosing'")
        run = ok(s, who=B)["run"]
        for run in run, ok(s, "bonus", {"bonusId": run["bonusOffer"][0]}, who=B)["run"]:
            assert run["nextFloor"]["floor"] == deepest, run
        assert sql("SELECT 1 FROM dungeon_floors WHERE floor<1") == []


def refused(program):
    """A recovery, too few turns and a full backpack stop a player before anything changes."""
    cellar()
    with dungeon(), server(standstill(program)) as s:
        assert s.ask("GET", BASE)[0] == s.ask("POST", BASE + "/enter")[0] == 401
        floor(1, "weak", "weak")
        weary, healthy = (f"UPDATE players SET current_hp={hp},is_recovering={hp == 0} WHERE id='{A}'" for hp in (0, 40))
        load = f"INSERT INTO items(id,template_id,owner_id) SELECT 'blade-'||i,'blade','{A}' FROM generate_series(1,500) i"
        empty = "DELETE FROM items WHERE template_id='blade'"

        def hinders(code, *steps):
            for step in steps:
                assert ask(s, step) == (400, code), (step, ask(s, step))

        sql(weary)
        hinders("IS_RECOVERING", "enter")
        sql(healthy + ";" + load)
        hinders("OVER_ENCUMBERED", "enter")
        sql(empty)
        ok(s, "enter")
        put(A, 99, last=LATER)
        hinders("INSUFFICIENT_TURNS", "fight", "start")
        put(A, 100, last=LATER)
        sql(weary)
        hinders("IS_RECOVERING", "fight", "start")
        sql(healthy + ";" + load)
        hinders("OVER_ENCUMBERED", "fight", "start")
        sql(empty)
        assert sql("SELECT state,step,fight IS NULL FROM dungeon_runs") == [["ready", "0", "t"]] and turns(A) == 100
        assert ok(s, "fight")["turns"]["currentTurns"] == 0
        # Without ordinary monsters there is no floor.
        sql("DELETE FROM mob_family_members; DELETE FROM dungeon_floors;")
        assert ask(s, "enter", who=B) == (503, "DUNGEON_EMPTY") and sql(f"SELECT 1 FROM dungeon_runs WHERE player_id='{B}'") == []


def earns(program):
    """A cleared floor counts for skills, quests and the guild's contract and wears the gear, like a room."""
    cellar()
    sql(f"""
        INSERT INTO items(id,template_id,owner_id,current_durability,max_durability) VALUES ('sword','blade','{A}',50,100);
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{A}','main_hand','sword');
        INSERT INTO player_quests(id,player_id,quest_key,cadence,target_value,current_value,reward_amount,status,assigned_at,expires_at)
            VALUES ('quest','{A}','kill_mobs','daily',5,0,4,'active',{NOW},{NEXT_DAY});
        INSERT INTO guilds(id,name,tag,leader_id,level,xp,treasury_turns,renown) VALUES ('guild','Guild','GLD','{A}',1,0,0,0);
        INSERT INTO guild_members(guild_id,player_id,role) VALUES ('guild','{A}','leader');
        INSERT INTO guild_contracts(id,guild_id,contract_key,target_value,current_value,status,reward_guild_xp,reward_treasury_turns,reward_renown,
            week_started_at,expires_at) VALUES ('contract','guild','kill_count',50,0,'active',500,5000,50,{WEEK_START},{WEEK_END});
    """)
    with dungeon(), server(standstill(program)) as s:
        floor(1, "weak", "weak", "weak")
        ok(s, "enter")
        won = ok(s, "fight")
        quest, = won["questProgress"]
        assert sql("SELECT current_value,status FROM player_quests") == [["3", "active"]] and quest["current"] == 3, quest
        assert sql("SELECT current_value FROM guild_contracts") == [["3"]], "the guild's contract"
        worn, = sql("SELECT current_durability FROM items WHERE id='sword'")[0]
        assert float(worn) < 50 and "sword" in [item["id"] for item in won["stateUpdates"]["inventoryUpdated"]], (worn, won["stateUpdates"])
        gained = sum(grant["xpGained"] for grant in won["skillXpGrants"])
        assert int(sql(f"SELECT sum(xp) FROM player_skills WHERE player_id='{A}'")[0][0]) == gained > 0, won["skillXpGrants"]


def ranking(program):
    """Computer players fill the ranking. How deep they are and since when follows from their ID and the week."""
    cellar()

    def place(who):
        a, b, c, d, *_ = hashlib.md5(f"{who}:{WEEK}".encode()).digest()
        return -(4 + (a % 7) * (b % 7) // 2), ((c * 256 + d) / 65536) ** 2, who

    bots = [player(i) for i in range(101, 131)]
    with dungeon(), server(standstill(program)) as s:
        sql(f"UPDATE players SET is_bot=true WHERE id IN ({ids(bots)})")
        order = [(i, who, True, -depth) for i, (depth, _, who) in enumerate(sorted(map(place, bots)), 1)]
        shown = lambda: [(row["rank"], row["playerId"], row["isBot"], row["depth"]) for row in ok(s)["ranking"]]
        assert shown() == order[:20] and ok(s)["ownRank"] is None, (shown(), order)
        sql(f"""INSERT INTO dungeon_records(week,player_id,depth,reached_at) VALUES ('{WEEK}','{A}',3,'2026-06-16'),
            ('{WEEK}','{B}',99,'2026-06-17'),('2026-06-08','{A}',500,'2026-06-10')""")
        assert shown() == [(1, B, False, 99)] + [(i + 1, *more) for i, *more in order[:19]], shown()
        assert (ok(s)["ownRank"]["rank"], ok(s)["ownRank"]["depth"]) == (32, 3), ok(s)["ownRank"]
        # Of two at the same depth the first one leads, and only a deeper floor moves a player.
        sql(f"UPDATE dungeon_records SET depth=99,reached_at='2026-06-16' WHERE player_id='{A}' AND week='{WEEK}'")
        floor(1, "weak")
        ok(s, "enter")
        ok(s, "fight")
        assert shown()[:2] == [(1, A, False, 99), (2, B, False, 99)] and ok(s)["ownRank"]["rank"] == 1, shown()[:2]
        assert sql(f"SELECT depth,reached_at FROM dungeon_records WHERE player_id='{A}' AND week='{WEEK}'") == [["99", "2026-06-16 00:00:00"]]


def seasons(program):
    """A player of a season fights the same monsters, finds the season's items of the same names and stands in its ranking. When it
    ends, they can still look."""
    cellar()
    sql(f"""
        INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('winter','Winter','active','2026-06-01','2027-06-01');
        INSERT INTO zones(id,name,season_id,travel_cost,zone_type) VALUES ('snow','Forest Edge','winter',1,'wild');
        INSERT INTO zone_mob_families(zone_id,mob_family_id,min_size,max_size) VALUES ('snow','rats','small','large');
        INSERT INTO item_templates(id,name,season_id,item_type,stackable) VALUES ('white','Rat Tail','winter','resource',true);
        UPDATE players SET season_id='winter',current_zone_id='snow' WHERE id='{A}';
    """)
    with dungeon(), server(standstill(program)) as s:
        s.tokens[A] = token(A, seasonId="winter")
        floor(1, "weak", "weak", "weak")
        for who, kind in (A, "white"), (B, "tail"):
            ok(s, "enter", who=who)
            assert ok(s, "fight", who=who)["found"] in [tails(4 * drops, kind) for drops in range(3, 7)], kind
            assert [row["playerId"] for row in ok(s, who=who)["ranking"]] == [who], who
        sql("UPDATE seasons SET status='ended'")
        assert ok(s)["run"]["state"] == "choosing"
        for step in ("fight", "leave", "enter"):
            assert ask(s, step) == (403, "SEASON_ENDED"), step
        assert ok(s, "leave", who=B)["payout"]["loot"]


def absent(program):
    """A database without the tables. Only the dungeon fails."""
    cellar()
    with server(standstill(program)) as s:
        assert ask(s)[0] == ask(s, "enter")[0] == ask(s, "leave")[0] == 500, (ask(s), ask(s, "enter"))
        assert s.ask("GET", "/api/v1/turns", A)[0] == s.spend(A, 1)[0] == s.ask("GET", LOGS, A)[0] == 200 and turns(A) == 999
        with dungeon():
            assert ok(s, "enter")["run"]["state"] == "ready", "the tables came later"


TESTS = descends, spoils, by_hand, announces, prices, strengths, potions, leaves, flees, full, defeats, twice, elsewhere, floors, refused, earns, ranking, seasons, absent


if __name__ == "__main__":
    run_tests(TESTS)
