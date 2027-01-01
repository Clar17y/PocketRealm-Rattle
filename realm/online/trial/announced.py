"""Announced attacks, and templates that react to them and choose whom to hit: ANNOUNCED.md.

    announced.py SERVER [NAME...]

Only for the closed box. The other trials know the original's 87 tables, so each case makes the two new ones with
template_parts.sql and drops them again. Whole fights of every kind, which the later original has recorded, are in
online/reference/later.
"""
from contextlib import contextmanager
from pathlib import Path

import battle
from check import dice, run_tests, seeded, server, sql, standstill
from faults import fresh_players
from hosted import INDEXES, build, guest

TEMPLATES, ACTIVE = "/api/v1/templates", "/api/v1/templates/active"
REACTIONS, AIMS = "combat_template_reactions", "combat_template_slot_aims"


@contextmanager
def tables():
    sql(Path("template_parts.sql").read_text())
    try:
        yield
    finally:
        sql(f'DROP TABLE {REACTIONS}, {AIMS}; DROP TYPE "ReactionConditionType", "Aim"')


def world(hp=900, damage=20):
    """A zone with a mouse that strikes hard and always alike, and lasts long."""
    fresh_players()
    battle.prepare()
    sql(f"UPDATE mob_templates SET hp={hp},damage_min={damage},damage_max={damage},accuracy=60")


def steps(*moves):
    """`defend`, or a move and its target."""
    return [{"sortOrder": i, "actionId": move, **({"aim": aim[0]} if aim else {})} for i, (move, *aim) in enumerate(moves)]


def when(kind, threshold, move, **more):
    return {"actionId": move, "condition": {"type": kind, "threshold": threshold}, **more}


COUNTER, WARD = when("physical_announced", 1, "counter"), when("magic_announced", 1, "ward")


def ask(s, method, path, who, body=None, seed=1, expected=(200, 201)):
    status, answer, _ = s.ask(method, path, who, body, headers={"x-request-id": seeded(seed)})
    assert status in expected, (status, answer)
    return answer


def save(s, who, key="", **body):
    return ask(s, "PATCH" if key else "POST", TEMPLATES + key, who, body if key else {"name": "Plan", **body})


def parts(template):
    """What the two tables add to a template."""
    return ([slot.get("aim") for slot in template["slots"]],
            [(r["actionId"], r["condition"]["type"], r["condition"].get("threshold"), r.get("aim")) for r in template["reactions"]])


def rows():
    return sql(f"SELECT (SELECT count(*) FROM {AIMS}),(SELECT count(*) FROM {REACTIONS})")[0]


def update(program):
    """The tables can come under a running server. Before, it fights by the original's rules and refuses what it has no place
    for. A room goes on as it began."""
    world()
    (who, old), (other, new) = battle.site(600), battle.site(601)
    sql("""UPDATE encounter_sites SET mobs=jsonb_set(mobs,'{mobs,0,role}','"mini_boss"')""")
    with server(standstill(program)) as s:
        assert set(ask(s, "GET", ACTIVE, who)) == {"slots"}
        plan = save(s, who, slots=steps(["defend"]), reactions=[])
        assert "reactions" not in plan, plan
        for more in {"reactions": [COUNTER]}, {"slots": steps(["defend", "strongest"])}:
            status, answer, _ = s.ask("PATCH", f"{TEMPLATES}/{plan['id']}", who, more)
            assert status == 400 and answer["error"]["code"] == "INVALID_INPUT", ("lost in silence", status, answer)
        assert "telegraphs" not in ask(s, "POST", old + "start-room", who, {})
        with tables():
            assert parts(save(s, who, "/" + plan["id"], reactions=[COUNTER])) == ([None], [("counter", "physical_announced", 1, None)])
            told = [warning for _ in range(4) for warning in ask(s, "POST", old + "round", who, {})["roundLog"]["telegraphs"]]
            assert [(w["actionId"], "expectedDamage" in w) for w in told] == [("mini_boss_execution_strike", False)], ("a room changed its rules", told)
            assert "telegraphs" in ask(s, "POST", new + "start-room", other, {})


def rights(program):
    """A server whose role lacks one of the rights to the tables plays as before, too. Another role owns them."""
    world()
    who = battle.player(602)
    with tables(), guest() as url:
        for name in INDEXES:
            build(name)
        with server(standstill(program), url) as s:
            for right in f"SELECT ON {AIMS}", f"INSERT ON {AIMS}", f"SELECT ON {REACTIONS}", f"INSERT ON {REACTIONS}", f"DELETE ON {REACTIONS}":
                sql(f"REVOKE {right} FROM guest")
                assert "reactions" not in ask(s, "GET", ACTIVE, who), ("reactions without", right)
                sql(f"GRANT {right} TO guest")
            plan = save(s, who, slots=steps(["normal_attack", "strongest"]), reactions=[COUNTER])
            save(s, who, "/" + plan["id"], slots=steps(["defend"]), reactions=[])
            assert rows() == ["0", "0"], rows()


def saved(program):
    """New steps bring their own targets and leave the reactions alone. New reactions leave the steps alone."""
    world()
    who, other = battle.player(603), battle.player(604)
    with server(standstill(program)) as s, tables():
        assert parts(ask(s, "GET", ACTIVE, who)) == ([None], [])
        plan = save(s, who, slots=steps(["normal_attack", "strongest"], ["defend"]), reactions=[WARD, {**COUNTER, "aim": "weakest"}])
        save(s, other, slots=steps(["normal_attack", "announcing"]), reactions=[COUNTER])
        key, both = "/" + plan["id"], [("ward", "magic_announced", 1, None), ("counter", "physical_announced", 1, "weakest")]
        assert parts(plan) == (["strongest", None], both), plan
        renamed = save(s, who, key, name="Other")
        assert parts(renamed) == (["strongest", None], both), ("reactions after a new name", renamed["reactions"])
        kept = save(s, who, key, slots=steps(["defend"], ["light_attack", "announcing"]))
        assert parts(kept) == ([None, "announcing"], both), ("reactions after new steps", kept["reactions"])
        last = save(s, who, key, reactions=[when("target_hp_below", 30, "heavy_attack")])
        assert parts(last) == ([None, "announcing"], [("heavy_attack", "target_hp_below", 30, None)]), last
        assert parts(ask(s, "GET", ACTIVE, who)) == parts(last) and rows() == ["2", "2"], rows()
        # A template that goes takes both with it.
        second = save(s, who, slots=steps(["defend"]))
        ask(s, "POST", f"{TEMPLATES}/{second['id']}/activate", who, {})
        ask(s, "DELETE", TEMPLATES + key, who)
        assert parts(ask(s, "GET", ACTIVE, who)) == ([None], []) and rows() == ["1", "1"], rows()


def refusals(program):
    """A template that breaks a rule is refused as a whole."""
    world()
    who = battle.player(605)
    with server(standstill(program)) as s, tables():
        plan = save(s, who, slots=steps(["normal_attack", "strongest"]), reactions=[WARD])
        for code, more in (("VALIDATION_ERROR", {"slots": steps(["defend", "fattest"])}),
                           ("VALIDATION_ERROR", {"slots": [{**steps(["defend"])[0], "condition": COUNTER["condition"], "thenActionId": "counter"}]}),
                           ("VALIDATION_ERROR", {"reactions": [COUNTER] * 6}),
                           ("VALIDATION_ERROR", {"reactions": [{"actionId": "counter"}]}),
                           ("VALIDATION_ERROR", {"reactions": [{"actionId": "counter", "condition": {"type": "physical_announced"}}]}),
                           ("VALIDATION_ERROR", {"reactions": [{**COUNTER, "aim": "fattest"}]}),
                           *(("VALIDATION_ERROR", {"reactions": [when(kind, n, "defend")]})
                             for kind, n in (("target_hp_below", 101), ("enemies_at_least", -1), ("magic_announced", 1.5), ("bored", 1))),
                           ("UNKNOWN_ACTION", {"reactions": [WARD, when("enemies_at_least", 2, "meteor")]}),
                           ("ACTION_UNAVAILABLE", {"reactions": [WARD, when("enemies_at_least", 2, "power_strike")]})):
            for method, path, body in (("POST", TEMPLATES, {"name": "No", "slots": steps(["defend"]), **more}), ("PATCH", f"{TEMPLATES}/{plan['id']}", more)):
                status, answer, _ = s.ask(method, path, who, body)
                assert (status, answer.get("error", {}).get("code")) == (400, code), (method, more, status, answer)
        assert ask(s, "GET", TEMPLATES, who)["templates"] == [plan] and rows() == ["1", "1"], rows()


def blow(s, who, path):
    """Starts a room in which the first move of the monster is its strong one: 1.6 times 20 damage."""
    seed = next(n for n in range(0, 2**32, 2**28) if next(dice(n)) > 0.67)
    told = ask(s, "POST", path + "start-room", who, {}, seed)["telegraphs"]
    assert [(w["mobId"], w["actionId"], w["damageType"], w["expectedDamage"]) for w in told] == [
        ("encounter-mob-0", "trash_heavy_blow", "physical", 32)], told


def rooms(program):
    """An announcement tells the damage of the blow, and a reaction compares it with its threshold. A counter costs the monster
    its next move. A target chosen by hand goes before the one of the step."""
    world()
    with server(standstill(program)) as s, tables():
        def phases(who, path, seed, **more):
            return ask(s, "POST", path + "round", who, more, seed)["roundLog"]["phases"]

        (who, path), (other, twin) = battle.site(606), battle.site(607)
        assert ask(s, "GET", "/api/v1/hp", who)["maxHp"] == 100
        for player, threshold in (who, 32), (other, 33):
            save(s, player, slots=steps(["normal_attack"]), reactions=[when("physical_announced", threshold, "counter")])
        for seed in range(0, 2**32, 2**27):
            blow(s, other, twin)
            round = phases(other, twin, seed)
            assert round["playerAttacks"] and not round["defences"], ("a reaction below its threshold", round["defences"])
            target, = round["mobActions"][0]["targets"]
            if not target["dodged"]:
                break
            sql(f"DELETE FROM rattle.room_fights WHERE player_id='{other}'")
        assert target["damageTaken"] == 32, ("the blow", target)
        blow(s, who, path)
        round = phases(who, path, 1)
        assert [d["actionId"] for d in round["defences"]] == ["counter"], ("no reaction at its threshold", round["playerAttacks"])
        moves = [phases(who, path, seed)["mobActions"][0]["actionId"] for seed in (2, 3, 4)]
        assert moves == ["staggered", "trash_attack", "trash_heavy_blow"], moves

        # An elite and a mouse that has less health and strikes less hard.
        who, path = battle.site(608, 2)
        sql(f"""UPDATE encounter_sites SET mobs=jsonb_set(mobs,'{{mobs,0,role}}','"elite"') WHERE player_id='{who}';
                UPDATE mob_templates SET damage_min=5,damage_max=5""")
        plan = save(s, who, slots=steps(["normal_attack", "strongest"]))
        ask(s, "POST", path + "start-room", who, {})
        hits = [phases(who, path, 1), phases(who, path, 2, targetMobSlot=1)]
        save(s, who, "/" + plan["id"], slots=steps(["normal_attack"]))
        hits.append(phases(who, path, 3))
        order = [round["playerAttacks"][0]["targetMobId"][-1] for round in hits]
        assert order == ["0", "1", "1"], ("the strongest, the chosen one, the weakest", order)


def single(program):
    """A single enemy announces its blow with the first entry of the round, and a counter costs it the next one."""
    world()
    with server(standstill(program)) as s, tables():
        who, _ = battle.site(609)
        save(s, who, slots=steps(["normal_attack"]), reactions=[COUNTER])
        for seed in range(1, 20):
            log = ask(s, "POST", "/api/v1/combat/start", who, {"zoneId": battle.ZONE, "mobTemplateId": battle.MOUSE}, seed)["combat"]["log"]
            sql(f"UPDATE players SET current_hp=100,is_recovering=false WHERE id='{who}'; UPDATE turn_banks SET current_turns=1000")
            told = [entry for entry in log if entry["action"] == "announce"]
            assert told, "an enemy that announces nothing"
            assert all(entry["announcement"] == {"damageType": "physical", "expectedDamage": 32} for entry in told), told[0]
            lost = [entry["round"] for entry in log if entry.get("actionId") == "staggered"]
            if lost:
                break
        assert all(any(entry["round"] == n - 1 for entry in told) for n in lost), (lost, [entry["round"] for entry in told])


TESTS = update, rights, saved, refusals, rooms, single


if __name__ == "__main__":
    run_tests(TESTS)
