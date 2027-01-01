"""Road scenes: what an exploration or a journey ends with, one decision for each, and what it changes for that player alone.

    scenes.py SERVER [NAME...]

Only for the closed box. The other trials know the original's 87 tables, so each case makes the new ones with numbers.sql
and road_scenes.sql and drops them again.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from itertools import islice
from pathlib import Path
import tempfile
from unittest import mock

import battle
from check import DATABASE, PSQL, dice, ids, player, put, put_many, run_tests, seeded, server, sql, standstill, turns
from faults import fresh_players
from hosted import INDEXES, build, guest
from shared_numbers import CHANCE, TOWN, TRAVELLERS, WOOD, change, table
from world import A, B, MOUSE, ZONE, meadow

EXPLORING, TRAVELLING = (f"EXPLORATION_CONSTANTS.{kind}SCENE_CHANCE_PER_TURN" for kind in ("", "TRAVEL_"))
CURRENT, CHOOSE = "/api/v1/road-scenes/current", "/api/v1/road-scenes/choose"
# A bank that gains nothing, whatever the server's clock says.
LATER = "TIMESTAMP '2099-01-01'"
MICE = player(250)
PATH = {"key": "go", "label": "Go on", "outcomes": [{"chance": 100, "text": "You went on."}]}


def scene(key, *options, place=None, zones=(), after=(None, None)):
    """A scene with these options and one that is free for everybody. It needs two."""
    words = [key, f"The {key}", f"You meet the {key}.", place, json.dumps(zones), *after, json.dumps([*(options or [option("stay", {})]), PATH])]
    sql(f"INSERT INTO road_scenes VALUES ({','.join('NULL' if word is None else '$w$' + word + '$w$' for word in words)})")


def option(key, *outcomes, **more):
    return {"key": key, "label": key.title(), **more, "outcomes": [{"chance": 100 // len(outcomes), "text": f"{key} {i}", **outcome}
                                                                  for i, outcome in enumerate(outcomes)]}


@contextmanager
def scenes():
    with table():
        sql(Path("road_scenes.sql").read_text())
        try:
            yield
        finally:
            sql("DROP FUNCTION leave_road_scene CASCADE; DROP TABLE player_zone_effects, player_road_scenes, road_scenes")


def grove():
    """Two hardy players in a wild zone with one family of weak monsters. The scheduler has just looked for new events, so it
    takes no draws from a trip. A fight looks the names of the zone and of the monster up in the game's own list."""
    fresh_players()
    meadow()
    sql(f"""
        UPDATE zones SET name='Forest Edge' WHERE id='{ZONE}';
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('{MOUSE}','Field Mouse','{ZONE}',4,1,0,0,1,1,1);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large) VALUES ('{MICE}','Mice','Nest','Nest','Nest');
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role) VALUES ('{MICE}','{MOUSE}','trash');
        INSERT INTO zone_mob_families(zone_id,mob_family_id,min_size,max_size) VALUES ('{ZONE}','{MICE}','small','small');
        INSERT INTO item_templates(id,name,item_type,stackable,max_durability) VALUES ('tooth','Mouse Tooth','weapon',false,40);
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,soulbound,mob_family_id,turn_cost,materials,xp_reward)
            VALUES ('carve','weaponsmithing',1,'tooth',true,'{MICE}',1,'[]',1);
        INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,status,created_by)
            VALUES ('ran','mob','{ZONE}','Past','Past','hp_up',0,{battle.NOW},'expired','system');
        INSERT INTO player_skills(id,player_id,skill_type,level,last_xp_reset_at)
            SELECT 'blade-'||id,id,'melee',50,{battle.NOW} FROM players WHERE id IN ('{A}','{B}');
        UPDATE players SET tutorial_step=12,gold=100,attributes='{{"vitality":100}}',current_hp=600,last_hp_regen_at={battle.NOW}
            WHERE id IN ('{A}','{B}');
    """)


def haven():
    """A town beside the wild zone, with a road in both directions. It is the home of one of the two players."""
    sql(f"""
        UPDATE zones SET travel_cost=50 WHERE id='{ZONE}';
        INSERT INTO zones(id,name,zone_type,travel_cost,is_starter) VALUES ('{TOWN}','Haven','town',1,true);
        INSERT INTO zone_connections(id,from_zone_id,to_zone_id) VALUES ('out','{ZONE}','{TOWN}'),('back','{TOWN}','{ZONE}');
        INSERT INTO player_zone_discoveries(id,player_id,zone_id) VALUES ('haven','{A}','{TOWN}');
        UPDATE players SET home_town_id='{TOWN}' WHERE id='{A}';
    """)


def travel(s, who, zone, seed=1):
    status, body, _ = s.ask("POST", "/api/v1/zones/travel", who, {"zoneId": zone},
                            headers={"x-request-id": seeded(seed), "x-forwarded-for": f"192.0.2.{seed % 250}"})
    return status, body


def explore(s, who, seed=1, spent=2500):
    """A long trip. At the highest chance it misses a scene once in 80 billion times."""
    put(who, spent, last=LATER)
    sql(f"UPDATE players SET current_hp=600 WHERE id='{who}'")
    status, body, _ = s.ask("POST", "/api/v1/exploration/start", who, {"zoneId": ZONE, "turns": spent},
                            headers={"x-request-id": seeded(seed), "x-forwarded-for": f"192.0.2.{seed % 250}"})
    assert status == 200 and not body["aborted"], (status, body.get("error") or body["events"][-1])
    return body


def choose(s, who, key, choice, seed=1):
    status, body, _ = s.ask("POST", CHOOSE, who, {"sceneKey": key, "option": choice}, headers={"x-request-id": seeded(seed)})
    return status, body if status == 200 else body["error"]["code"]


def wait(who, key):
    """The player has met this scene and has not decided yet."""
    sql(f"""INSERT INTO player_road_scenes(player_id,scene_key,zone_id,met_at) VALUES ('{who}','{key}','{ZONE}',{battle.NOW})
            ON CONFLICT(player_id,scene_key) DO UPDATE SET choice=NULL,chosen_at=NULL""")


def state(who):
    """Everything that a decision can move."""
    return sql(f"""SELECT p.gold,p.current_hp,b.current_turns,(SELECT count(*) FROM encounter_sites WHERE player_id=p.id),
        (SELECT count(*) FROM player_zone_effects WHERE player_id=p.id),(SELECT count(*) FROM player_road_scenes WHERE player_id=p.id AND choice IS NULL)
        FROM players p JOIN turn_banks b ON b.player_id=p.id WHERE p.id='{who}'""")[0]


def without(program):
    """A server whose database has no such tables, or no chance of a scene, answers as before."""
    grove()
    with server(standstill(program)) as s:
        def quiet():
            assert "roadScene" not in explore(s, A), "a scene without a chance"
            assert s.ask("GET", CURRENT, A)[:2] == (200, {"scene": None}), "a scene from nowhere"
            assert choose(s, A, "toll", "go") == (409, "SCENE_IS_OVER")

        quiet()
        with table():
            change(EXPLORING, 0.01)
            quiet()
        with scenes():
            scene("toll")
            quiet()


def rights(program):
    """A server whose role lacks one of the rights to the tables answers as before, too. Another role owns them. Without any right
    it still moves players, and their scenes end."""
    grove()
    haven()
    with scenes(), guest() as url:
        for name in INDEXES:
            build(name)
        with server(standstill(program), url) as s:
            change(EXPLORING, 0.01)
            scene("toll")
            for right in "SELECT ON road_scenes", "UPDATE ON player_road_scenes", "SELECT ON player_zone_effects", "DELETE ON player_zone_effects":
                sql(f"REVOKE {right} FROM guest")
                assert "roadScene" not in explore(s, A), ("a scene without", right)
                sql(f"GRANT {right} TO guest")
            assert explore(s, A)["roadScene"]["key"] == "toll"
            sql("REVOKE ALL ON road_scenes, player_road_scenes, player_zone_effects FROM guest")
            put(A, 100, last=LATER)
            assert travel(s, A, TOWN)[0] == 200, "a journey without a right"
            assert sql("SELECT count(*) FROM player_road_scenes") == [["0"]], "a scene that outlives a journey without a right"
            # What ends a scene has the rights of the owner. A table of the guest's own can't take the place of the real one.
            wait(A, "toll")
            with mock.patch("check.PSQL", [url if word == DATABASE else word for word in PSQL]):
                caught = sql(f"""
                    CREATE TEMP TABLE player_road_scenes(player_id text, choice text);
                    CREATE TEMP TABLE caught(role text);
                    CREATE FUNCTION pg_temp.catch() RETURNS trigger LANGUAGE plpgsql AS
                        $$ BEGIN INSERT INTO caught VALUES (current_user); RETURN OLD; END $$;
                    CREATE TRIGGER catch BEFORE DELETE ON player_road_scenes FOR EACH ROW EXECUTE FUNCTION pg_temp.catch();
                    INSERT INTO player_road_scenes VALUES ('{A}',NULL);
                    UPDATE players SET current_zone_id='{ZONE}' WHERE id='{A}';
                    SELECT current_user,(SELECT count(*) FROM caught)""")
            assert caught == [["guest", "0"]] and sql("SELECT count(*) FROM player_road_scenes") == [["0"]], ("the guest acts as the owner", caught)


def meets(program):
    """The scene comes with the trip's answer and waits. Until the player has chosen there is no other one."""
    grove()
    with server(standstill(program)) as s, scenes():
        change(EXPLORING, 0.01)
        scene("toll", option("pay", {"gold": 5}, cost={"gold": 1}))
        body = explore(s, A)
        card = body["roadScene"]
        assert list(body)[-2:] == ["roadScene", "stateUpdates"] and card["zone"] == {"id": ZONE, "name": "Forest Edge"}, list(body)
        assert (card["key"], card["title"], card["text"]) == ("toll", "The toll", "You meet the toll."), card
        assert card["options"] == [{"key": "pay", "label": "Pay", "cost": {"gold": 1}, "outcomes": [{"chance": 100, "gold": 5}]},
                                   {"key": "go", "label": "Go on", "outcomes": [{"chance": 100}]}], ("the card", card["options"])
        met = lambda who: sql(f"SELECT scene_key,zone_id,times,choice FROM player_road_scenes WHERE player_id='{who}' ORDER BY 1")
        assert met(A) == [["toll", ZONE, "1", ""]], met(A)
        scene("well")
        assert explore(s, A, 2)["roadScene"] == card and met(A) == [["toll", ZONE, "1", ""]], "a second scene"
        assert s.ask("GET", CURRENT, A)[1] == {"scene": card} and s.ask("GET", CURRENT, B)[1] == {"scene": None}
        # The one that the player has met least often comes next, and a scene for other places never.
        scene("pond", zones=["Swamp"])
        scene("ford", place="travel")
        order = []
        for seed in range(3, 7):
            order.append(card["key"])
            assert choose(s, A, card["key"], "go")[0] == 200
            card = explore(s, A, seed)["roadScene"]
        assert order[:2] == ["toll", "well"] and set(order[2:]) == {"toll", "well"}, order
        assert [row[2] for row in met(A)] in (["3", "2"], ["2", "3"]), met(A)
        # The tutorial shows its own things.
        sql(f"UPDATE players SET tutorial_step=11 WHERE id='{B}'")
        assert "roadScene" not in explore(s, B, 7), "a scene in the tutorial"
        sql(f"UPDATE players SET tutorial_step=-1 WHERE id='{B}'")
        assert explore(s, B, 7)["roadScene"]["key"] in ("toll", "well")


def roads(program):
    """A journey asks after all its other draws: one for its whole length, and one for the scene."""
    fresh_players()
    everybody = ids(TRAVELLERS)
    sql(f"""
        INSERT INTO zones(id,name,zone_type,travel_cost,is_starter) VALUES ('{WOOD}','Forest Edge','wild',50,false),('{TOWN}','Haven','town',1,true);
        INSERT INTO zone_connections(id,from_zone_id,to_zone_id) VALUES ('road','{WOOD}','{TOWN}');
        INSERT INTO player_zone_discoveries(id,player_id,zone_id) SELECT 'seen-'||id,id,'{TOWN}' FROM players WHERE id IN ({everybody});
    """)
    put_many(TRAVELLERS, 10000, last=LATER)
    each, found = 0.01, []
    with server(standstill(program), WORKERS=2) as s, scenes():
        change(CHANCE, 0)
        change(TRAVELLING, each)
        names = "bridge", "cart", "ford"
        for name in names:
            scene(name)
        scene("cave", place="explore")
        sql(f"""UPDATE players SET current_zone_id='{WOOD}',last_travelled_from_zone_id=NULL,tutorial_step=12,current_hp=50,is_recovering=false
                WHERE id IN ({everybody})""")
        for i, who in enumerate(TRAVELLERS):
            seed = i * (2**32 // len(TRAVELLERS))
            status, body, _ = s.ask("POST", "/api/v1/zones/travel", who, {"zoneId": TOWN},
                                    headers={"x-request-id": seeded(seed), "x-forwarded-for": f"192.0.2.{i + 1}"})
            assert status == 200 and not body["events"], (status, body)
            *_, hit, which = islice(dice(seed), 52)
            expected = names[int(which * 3)] if hit < 1 - (1 - each) ** 50 else None
            assert body.get("roadScene", {}).get("key") == expected, ("the scene of a journey", i, expected)
            if expected:
                assert body["roadScene"]["zone"] == {"id": WOOD, "name": "Forest Edge"}, "a scene in the town"
                found.append(expected)
    assert set(found) == set(names) and len(found) < len(TRAVELLERS), found


def refusals(program):
    """A refused choice leaves everything as it was, and the scene waits on."""
    grove()
    with server(standstill(program)) as s, scenes():
        scene("toll", option("rich", {}, cost={"gold": 101}), option("slow", {}, cost={"gold": 50, "turns": 301}),
              option("strong", {}, needs={"skill": "mining", "level": 8}), option("pay", {"gold": 9}, cost={"gold": 100, "turns": 300}))
        scene("well")
        wait(A, "toll")
        put(A, 300, last=LATER)
        before = state(A)
        for key, choice, answer in (("well", "go", (409, "SCENE_IS_OVER")), ("none", "go", (409, "SCENE_IS_OVER")),
                                    ("toll", "fly", (400, "INVALID_OPTION")), ("toll", "strong", (400, "INSUFFICIENT_LEVEL")),
                                    ("toll", "rich", (400, "INSUFFICIENT_GOLD")), ("toll", "slow", (400, "INSUFFICIENT_TURNS"))):
            # A refusal keeps one thing: that the player is no longer at an encounter site that is gone.
            sql(f"UPDATE players SET active_encounter_site_id='gone' WHERE id='{A}'")
            assert choose(s, A, key, choice) == answer, (choice, choose(s, A, key, choice))
            assert state(A) == before, ("a refusal changed something", choice, state(A))
        sql(f"UPDATE players SET current_hp=0,is_recovering=true WHERE id='{A}'")
        assert choose(s, A, "toll", "pay") == (400, "IS_RECOVERING")
        sql(f"UPDATE players SET current_hp=600,is_recovering=false WHERE id='{A}'")
        assert [s.ask("POST", CHOOSE, A, body)[1]["error"]["code"] for body in ({}, {"sceneKey": "toll"}, {"sceneKey": "toll", "option": 1})] == [
            "VALIDATION_ERROR"] * 3
        sql(f"UPDATE player_skills SET level=8 WHERE player_id='{A}' AND skill_type='mining'")
        assert choose(s, A, "toll", "strong")[0] == 200
        # Six taps at the same time buy it once.
        wait(A, "toll")
        with ThreadPoolExecutor(6) as pool:
            answers = sorted(pool.map(lambda _: choose(s, A, "toll", "pay")[0], range(6)))
        assert answers == [200] + [409] * 5 and state(A)[:3] == ["9", before[1], "0"], ("taps", answers, state(A))


def outcomes(program):
    """Each outcome gives what it says, and the dice decide between several."""
    grove()
    with server(standstill(program)) as s, scenes():
        scene("toll", option("gold", {"gold": 200}), option("turns", {"turns": 70}, cost={"turns": 30}), option("hurt", {"health": -0.5}),
              option("dying", {"health": -1}), option("healed", {"health": 1}), option("hoard", {"cache": True}), option("camp", {"camp": "Mice"}),
              option("nobody", {"camp": "Dragons"}), option("coin", *({"gold": n, "chance": 10 * n} for n in (1, 2, 3, 4))))

        def pick(name, seed=1):
            wait(A, "toll")
            put(A, 1000, last=LATER)
            status, body = choose(s, A, "toll", name, seed)
            assert status == 200 and (name == "coin" or body["text"] == f"{name} 0"), (name, status, body)
            return body

        body = pick("gold")
        assert (body["gold"], body["stateUpdates"]["gold"], state(A)[0]) == (200, 300, "300"), body
        body = pick("turns")
        assert (body["turnsWon"], body["turns"]["currentTurns"], turns(A)) == (70, 1040, 1040), body["turns"]
        # Nobody is knocked out by a scene, and nobody gets more than the maximum.
        most = s.ask("GET", "/api/v1/hp", A)[1]["maxHp"]
        sql(f"UPDATE players SET current_hp={most} WHERE id='{A}'")
        half = (most + 1) // 2
        moved = [pick(name)["health"] for name in ("hurt", "dying", "dying")]
        assert (moved, state(A)[1]) == ([half - most, 1 - half, 0], "1"), (most, moved)
        assert (pick("healed")["health"], state(A)[1]) == (most - 1, str(most)), most
        loot = pick("hoard")
        assert loot["cache"]["soulboundItem"]["name"] == "Mouse Tooth" and len(loot["stateUpdates"]["inventoryAdded"]) == 1, loot
        camp = pick("camp")["camp"]
        site, = sql(f"SELECT id,mob_family_id,name,size,zone_id FROM encounter_sites WHERE player_id='{A}'")
        assert site == [camp["encounterSiteId"], MICE, camp["siteName"], camp["size"], ZONE] and camp["totalMobs"] > 0, (camp, site)
        assert pick("nobody")["camp"] is None
        for seed in range(0, 2**32, 2**28):
            assert pick("coin", seed)["gold"] == 1 + sum(next(dice(seed)) >= edge for edge in (0.1, 0.3, 0.6)), ("the coin", seed)


def alone(program):
    """An effect changes the zone for the player who chose it, until it ends. Nobody else sees or feels it. An event for everybody
    stands beside it."""
    grove()
    sql(f"""INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,status,created_by)
            VALUES ('fog','mob','{ZONE}','Fog','Fog','hp_up',0,{battle.NOW},'active','system')""")
    with server(standstill(program)) as s, scenes():
        scene("drum", option("beat", {"effect": {"title": "Drums", "type": "spawn_rate_up", "value": 0.5, "hours": 6}}),
              option("sing", {"effect": {"title": "Songs", "type": "hp_up", "value": 1, "family": "Mice", "hours": 24}}))
        scene("horn", option("blow", {"effect": {"title": "Horns", "type": "spawn_rate_up", "value": 1, "hours": 6}}))
        chance = lambda who: s.ask("GET", f"/api/v1/exploration/estimate?turns=1000&zoneId={ZONE}", who)[1]["estimate"]["expectedAmbushes"]
        seen = lambda who: sorted((event["title"], event.get("personal")) for event in s.ask("GET", f"/api/v1/events/zone/{ZONE}", who)[1]["events"])
        plain = chance(A)
        wait(A, "drum")
        effect = choose(s, A, "drum", "beat")[1]["effect"]
        assert (effect["title"], effect["personal"], effect["zoneName"], effect["expiresAt"]) == ("Drums", True, "Forest Edge", "2026-06-17T18:00:00.000Z"), effect
        assert seen(A) == [("Drums", True), ("Fog", None)] and seen(B) == [("Fog", None)], (seen(A), seen(B))
        wait(A, "horn")
        assert choose(s, A, "horn", "blow")[0] == 200
        assert [round(chance(who) / plain, 9) for who in (A, B)] == [3, 1], "two effects multiply, for one player"
        # The same scene replaces what it did before, and its name of a family becomes the id.
        wait(A, "drum")
        assert choose(s, A, "drum", "sing")[0] == 200
        assert seen(A) == [("Fog", None), ("Horns", True), ("Songs", True)], seen(A)
        assert sql("SELECT target_family FROM player_zone_effects WHERE source='drum'") == [[MICE]]
        sql(f"UPDATE player_zone_effects SET expires_at={battle.NOW} WHERE source='horn'")
        assert round(chance(A) / plain, 9) == 1 and seen(A) == [("Fog", None), ("Songs", True)], "an effect after its end"
        # The same dice give both the same monster, apart from the effect.
        health = []
        for who in (A, B):
            put(who, 1000, last=LATER)
            status, body, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": ZONE, "mobTemplateId": MOUSE}, headers={"x-request-id": seeded(1)})
            assert status == 200, body
            health.append(body["combat"]["mobMaxHp"])
        assert abs(health[0] - 2 * health[1]) <= 1, ("the health of a monster", health)


def stories(program):
    """A scene that follows from a decision comes before the others, once for each decision."""
    grove()
    with server(standstill(program)) as s, scenes():
        change(EXPLORING, 0.01)
        scene("toll", option("rob", {"gold": 1}))
        scene("revenge", after=("toll", "rob"))
        told = []
        for seed, choice in enumerate(("go", "rob", "go", "go", "rob"), 1):
            key = explore(s, A, seed)["roadScene"]["key"]
            told.append(key)
            assert choose(s, A, key, choice)[0] == 200, (key, choice)
        assert told == ["toll", "toll", "revenge", "toll", "toll"], told


def leaves(program):
    """A scene waits only while the player stays. Every way out of the zone ends it for this player, and the way back doesn't bring
    it back. Only chance can, and a scene that follows from a decision comes first again."""
    grove()
    haven()
    stone, scroll = player(711), player(712)
    sql(f"""
        INSERT INTO shop_items(id,key,name,description,cost,category) VALUES
            ('{stone}','hearthstone','Hearthstone','Home',1,'travel'),('{scroll}','teleport_scroll','Scroll','Away',1,'travel');
        INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,quest_tokens)
            VALUES ('quests','{A}',{battle.NOW},{battle.NOW},40);
    """)
    with server(standstill(program)) as s, scenes():
        change(CHANCE, 0)
        scene("toll", option("rob", {"gold": 1}), place="explore")
        scene("well")
        met = lambda who: sql(f"SELECT scene_key,times,choice FROM player_road_scenes WHERE player_id='{who}' ORDER BY 1")
        seen = lambda who: (s.ask("GET", CURRENT, who)[1]["scene"] or {}).get("key")
        here = lambda: sql(f"SELECT current_zone_id FROM players WHERE id='{A}'")[0][0]
        over = lambda key="toll": (seen(A), choose(s, A, key, "go")) == (None, (409, "SCENE_IS_OVER"))

        def buy(item, **more):
            status, body, _ = s.ask("POST", f"/api/v1/shop/purchase/{item}", A, more)
            assert status == 200, body

        # What was decided stays, and so does the scene of the other player.
        wait(A, "well")
        assert choose(s, A, "well", "go")[0] == 200
        wait(B, "toll")
        wait(A, "toll")
        explore(s, A)
        buy(scroll, targetZoneId=ZONE)
        put(A, 49, last=LATER)
        assert travel(s, A, TOWN)[1]["error"]["code"] == "INSUFFICIENT_TURNS" and travel(s, A, ZONE)[1]["error"]["code"] == "ALREADY_IN_ZONE"
        assert (here(), seen(A), met(A)) == (ZONE, "toll", [["toll", "1", ""], ["well", "1", "go"]]), "gone without leaving"

        put(A, 10000, last=LATER)
        for way, leave in (("a journey", lambda: travel(s, A, TOWN)), ("a scroll", lambda: buy(scroll, targetZoneId=TOWN)),
                           ("a hearthstone", lambda: buy(stone))):
            wait(A, "toll")
            leave()
            assert here() == TOWN and over() and met(A) == [["well", "1", "go"]], ("still there after", way, met(A))
            # The way back is free, and it is a way out of the town.
            assert travel(s, A, ZONE)[1]["breadcrumbReturn"] and here() == ZONE and over(), ("back again after", way)

        # A journey can end one scene and bring the next. That one waits in the town for the wild zone behind the player.
        change(TRAVELLING, 0.01)
        scene("ford", place="travel")
        seed = next(seed for seed in range(1000) if next(islice(dice(seed), 50, None)) < 1 - 0.99 ** 50)
        for decide in True, False:
            wait(A, "toll")
            sql(f"UPDATE players SET last_travelled_from_zone_id=NULL WHERE id='{A}'")
            card = travel(s, A, TOWN, seed)[1]["roadScene"]
            assert (card["key"], card["zone"]["id"], here(), seen(A)) == ("ford", ZONE, TOWN, "ford") and len(met(A)) == 2, (card, met(A))
            if decide:
                assert choose(s, A, "ford", "go")[0] == 200
                sql("DELETE FROM player_road_scenes WHERE scene_key='ford'")
            assert travel(s, A, ZONE)[0] == 200 and over("ford"), "a scene of the road outlives the next one"

        # Nobody escapes from what follows.
        change(EXPLORING, 0.01)
        scene("revenge", after=("toll", "rob"))
        wait(A, "toll")
        assert choose(s, A, "toll", "rob")[0] == 200
        for seed, leave in ((2, lambda: buy(stone)), (3, lambda: choose(s, A, "revenge", "go"))):
            assert explore(s, A, seed)["roadScene"]["key"] == "revenge", ("who leaves escapes", met(A))
            leave()
            travel(s, A, ZONE)
        assert explore(s, A, 4)["roadScene"]["key"] != "revenge"

        # Who escapes from a lost fight stays. Who is knocked out wakes up at home.
        sql(f"UPDATE mob_templates SET level=100,hp=100000,accuracy=1000,damage_min=9999,damage_max=9999 WHERE id='{MOUSE}'")
        ends = set()
        for seed in range(50):
            sql(f"""UPDATE players SET current_zone_id='{ZONE}',current_hp=600,is_recovering=false WHERE id='{A}';
                    DELETE FROM player_road_scenes WHERE player_id='{A}'""")
            wait(A, "toll")
            put(A, 10000, last=LATER)
            status, body, _ = s.ask("POST", "/api/v1/combat/start", A, {"zoneId": ZONE, "mobTemplateId": MOUSE},
                                    headers={"x-request-id": seeded(seed), "x-forwarded-for": f"192.0.2.{seed + 100}"})
            assert status == 200, body
            end = body["combat"]["fleeResult"]["outcome"]
            assert (here(), seen(A)) == ((TOWN, None) if end == "knockout" else (ZONE, "toll")), ("after a lost fight", end)
            ends.add(end)
            if {"knockout"} < ends:
                break
        assert {"knockout"} < ends and seen(B) == "toll" and met(B) == [["toll", "1", ""]], (ends, met(B))


def newer(program):
    """A scene that only a newer server understands stays out, and the log names it."""
    grove()
    with tempfile.TemporaryFile("w+") as log, scenes():
        with server(standstill(program), log=log) as s:
            change(EXPLORING, 0.01)
            scene("toll")
            scene("moon", option("fly", {"gems": 5}))
            wait(A, "moon")
            assert s.ask("GET", CURRENT, A)[1] == {"scene": None}
            assert choose(s, A, "moon", "fly") == (409, "SCENE_IS_OVER")
            assert explore(s, A)["roadScene"]["key"] == "toll"
        log.seek(0)
        assert "does not understand the road scene moon" in log.read(), "left out in silence"


TESTS = without, rights, meets, roads, refusals, outcomes, alone, stories, leaves, newer


if __name__ == "__main__":
    run_tests(TESTS)
