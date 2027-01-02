"""Rooms that the player fights round by round, with moves and targets of their own: "Rooms" in parts/battle/CONTRACT.md.

    by_hand.py SERVER [NAME...]

Only for the closed box. As in announced.py, each case makes the two tables and drops them again. Whole fights by hand, which
the later original has recorded, are in online/reference/later.
"""
import battle
from announced import COUNTER, ask, save, steps, tables, when, world
from beside import beside
from check import run_tests, server, sql, standstill, turns

def start(s, who, path):
    return ask(s, "POST", path + "start-room", who, {})


def play(s, who, path, seed, **choice):
    return ask(s, "POST", path + "round", who, choice, seed)


def finish(s, who, path, seed=50):
    return ask(s, "POST", path + "auto-resolve", who, {}, seed)


def decisions(program):
    """One decision of the player's own makes the fight one by hand, and its chest pays two rolls. That of the template alone pays
    three. All of these fights go alike, because one mouse never sets the reaction off."""
    world(hp=120, damage=1)
    plan = {"slots": steps(["normal_attack"]), "reactions": [when("enemies_at_least", 2, "defend")]}
    other, alone, hand = {"reactions": []}, [False, "auto", "3"], [True, "manual", "2"]
    # What changes before the first round and after it, and what the second round asks for.
    ways = {"only looking": ({}, {}, {}, alone), "the word template": ({}, {}, {"action": "template"}, alone),
            "another template in time": (other, {}, {}, alone), "the same template again": ({}, plan, {}, alone),
            "the move of the template": ({}, {}, {"action": "normal_attack"}, hand), "a target": ({}, {}, {"targetMobSlot": 0}, hand),
            "another template": ({}, other, {}, hand)}
    with server(standstill(program)) as s, tables():
        for number, (way, (early, late, choice, expected)) in enumerate(ways.items(), 610):
            who, path = battle.site(number)
            key = "/" + save(s, who, **plan)["id"]
            start(s, who, path)
            for seed, change, ask_for in (2, early, {}), (3, late, choice):
                if change:
                    save(s, who, key, **change)
                answer = play(s, who, path, seed, **ask_for)
            assert answer["byHand"] == expected[0], (way, answer["byHand"])
            found = [finish(s, who, path)["byHand"], *sql(f"SELECT result->>'mode',result->'chestReward'->>'materialRolls' FROM activity_logs WHERE player_id='{who}'")[0]]
            assert found == expected, (way, found)


def promises(program):
    """The answer names the move that comes next: of a step, of a reaction, and Defend for a hero who is too tired."""
    world(damage=1)
    with server(standstill(program)) as s, tables():
        who, path = battle.site(620)
        save(s, who, slots=steps(["heavy_attack"]), reactions=[COUNTER])
        answer, seen = start(s, who, path), set()
        for seed in range(2, 30):
            promised = answer["nextAction"]
            answer = play(s, who, path, seed)
            phases = answer["roundLog"]["phases"]
            entry = (phases["playerAttacks"] + phases["defences"])[0]
            made = {"actionId": entry.get("fallbackActionId") or entry["actionId"],
                    "intendedActionId": entry.get("intendedActionId") or entry["actionId"]}
            assert promised == made, ("the next move", promised, made)
            seen.add(tuple(made.values()))
        assert seen == {("heavy_attack", "heavy_attack"), ("counter", "counter"), ("defend", "heavy_attack")}, seen


def bottles(program):
    """By hand the player can drink what the template has no step for. The answer counts what is left, and the room takes what
    was drunk."""
    world(hp=60, damage=1)
    sql("""INSERT INTO item_templates(id,name,item_type,stackable,consumable_effect)
               VALUES ('bottle','Minor Health Potion','consumable',true,'{"type":"heal_flat","value":50}')""")
    with server(standstill(program)) as s, tables():
        who, path = battle.site(621)
        sql(f"""INSERT INTO items(id,template_id,owner_id,quantity) VALUES ('bottles','bottle','{who}',3);
                UPDATE players SET current_hp=40 WHERE id='{who}'""")
        assert start(s, who, path)["potions"] == {"hp": 3}, "no potion for the hand"
        answer = play(s, who, path, 2, action="use_hp_potion")
        drunk, = answer["roundLog"]["phases"]["healing"]
        assert (drunk["actionLabel"], drunk["amountHealed"]) == ("Minor Health Potion", 50), drunk
        assert answer["potions"] == {"hp": 2}, ("potions left", answer["potions"])
        finish(s, who, path)
        assert sql("SELECT quantity FROM items WHERE id='bottles'") == [["2"]]


def remainder(program):
    """Auto-Resolve plays the rest of an open fight, and its answer tells all of it. The room is paid for once."""
    world(hp=120, damage=1)
    with server(standstill(program)) as s, tables():
        who, path = battle.site(622, rooms=2)
        start(s, who, path)
        shown = [play(s, who, path, 2, action="heavy_attack"), play(s, who, path, 3)]
        answer = finish(s, who, path)
        numbers = [round["roundNumber"] for round in answer["rounds"]]
        assert len(numbers) > 2 and numbers == list(range(1, len(numbers) + 1)), ("all rounds", numbers)
        assert [round["log"] for round in answer["rounds"][:2]] == [round["roundLog"] for round in shown], "the fight began again"
        assert (answer["outcome"], answer["byHand"]) == ("cleared", True) and turns(who) == 950, (answer["outcome"], turns(who))
        assert finish(s, who, path, 51)["byHand"] is False
        modes = sql(f"SELECT result->>'room',result->>'mode' FROM activity_logs WHERE player_id='{who}' ORDER BY 1")
        assert modes == [["1", "manual"], ["2", "auto"]] and turns(who) == 900, modes


def fallen(program):
    """A monster that has fallen stays down, also if the other one wins."""
    world(hp=8, damage=200)
    with server(standstill(program)) as s, tables():
        for number in range(623, 633):
            who, path = battle.site(number, 2)
            start(s, who, path)
            if play(s, who, path, number, action="normal_attack")["outcome"] == "defeated":
                break
        states = sql(f"SELECT mob->>'status' FROM encounter_sites,jsonb_array_elements(mobs->'mobs') mob WHERE player_id='{who}' ORDER BY 1")
        assert states == [["alive"], ["defeated"]], ("the monsters after a defeat", states)


def refused(program):
    """A move that the player has not learned changes nothing. In a room that began before the tables nobody can pick one."""
    world()
    with server(standstill(program)) as s:
        def no(code, who, path, move):
            before = start(s, who, path)
            status, answer, _ = s.ask("POST", path + "round", who, {"action": move})
            assert (status, answer.get("error", {}).get("code")) == (400, code), ("picked", move, status, answer)
            assert start(s, who, path) == before, ("changed by", move)

        who, path = battle.site(633)
        no("VALIDATION_ERROR", who, path, "normal_attack")
        with tables():
            no("VALIDATION_ERROR", who, path, "normal_attack")
            assert "nextAction" not in play(s, who, path, 2), "moves in an older room"
            who, path = battle.site(634)
            for move in "power_strike", "meteor":
                no("UNKNOWN_ACTION", who, path, move)
            assert play(s, who, path, 2)["byHand"] is False


def elsewhere(program):
    """The player has cleared the room on another website. Auto-Resolve drops the fight here and plays the next room."""
    world(hp=8, damage=1)
    with beside(standstill(program)) as (s, _), tables():
        who, path = battle.site(635, rooms=2)
        start(s, who, path)
        sql(f"""UPDATE encounter_sites SET current_room=2,mobs=jsonb_set(mobs,'{{mobs,0,status}}','"defeated"') WHERE player_id='{who}'""")
        status, answer, _ = s.ask("POST", path + "auto-resolve", who, {})
        assert (status, answer.get("outcome")) == (200, "site_cleared"), ("a room that has ended elsewhere", status)
        battle.settled(who, 1)


TESTS = decisions, promises, bottles, remainder, fallen, refused, elsewhere


if __name__ == "__main__":
    run_tests(TESTS)
