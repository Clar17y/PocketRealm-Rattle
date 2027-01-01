"""Numbers and rows that somebody changes in the shared tables while the server runs, as NUMBERS.md describes them.

    shared_numbers.py SERVER [NAME...]

Only for the closed box. The other trials know the original's 87 tables, so each case makes the new one with numbers.sql
and drops it again.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from hashlib import md5
from itertools import count
import json
from pathlib import Path
import subprocess
from uuid import UUID

from awards import seed_shop_items
from check import PSQL, Session, database_check, dice, ids, player, put_many, run_tests, seeded, server, sql, standstill, token, waits, warm_visit
from faults import fresh_players
import rounds
import rows
import world

CHANCE = "EXPLORATION_CONSTANTS.TRAVEL_AMBUSH_CHANCE_PER_TURN"
TIERS = tuple(f"EXPEDITION_CONSTANTS.LEVEL_REQUIREMENT_BY_TIER.{tier}" for tier in (1, 2, 3))
ARMOR, WEAPON = (f"EQUIPMENT_CONSTANTS.{kind}_ATTRIBUTE_PER_LEVEL" for kind in ("ARMOR", "WEAPON"))
SETS = tuple(f"EXPEDITION_SET_CONSTANTS.{bonus}_PERCENT" for bonus in (
    "VANGUARD_MAX_HP", "SHARPSHOOTER_CRIT_CHANCE", "SHARPSHOOTER_DOUBLE_HIT", "ARCANIST_MANA_REGEN", "ARCANIST_HEAL_SPLASH"))
# What exploring finds and what actions cost: the original's value, a few allowed ones and the first ones beyond both limits.
COSTS = {f"{group}_CONSTANTS.{name}": numbers for group, name, *numbers in (
    ("EXPLORATION", "AMBUSH_CHANCE_PER_TURN", 0.005, (0, 0.007, 0.02), (-1e-9, 0.0200001)),
    ("EXPLORATION", "ENCOUNTER_SITE_CHANCE_PER_TURN", 0.0015, (0, 0.01), (-1e-9, 0.0100001)),
    ("EXPLORATION", "RESOURCE_NODE_CHANCE", 0.0005, (0, 0.01), (-1e-9, 0.0100001)),
    ("EXPLORATION", "HIDDEN_CACHE_CHANCE", 0.0002, (0, 0.01), (-1e-9, 0.0100001)),
    ("COMBAT", "ENCOUNTER_TURN_COST", 50, (1, 1000), (0, 50.5, 1001)),
    ("GATHERING", "BASE_TURN_COST", 30, (1, 1000), (0, 30.5, 1001)),
    ("WORLD_EVENT", "BOSS_SIGNUP_TURN_COST", 200, (1, 10000), (0, 200.5, 10001)),
    ("EXPEDITION", "SIGNUP_TURN_COST", 300, (1, 10000), (0, 300.5, 10001)),
    ("SPAR", "TURN_COST", 200, (1, 10000), (0, 200.5, 10001)),
    ("PVP", "SCOUT_TURN_COST", 100, (1, 10000), (0, 100.5, 10001)),
    ("PVP", "CHALLENGE_TURN_COST", 500, (1, 10000), (0, 500.5, 10001)),
    ("PVP", "REVENGE_TURN_COST", 250, (1, 10000), (0, 250.5, 10001)),
    ("PVP", "K_FACTOR", 32, (0, 100), (-1, 32.5, 101)),
    ("EXPLORATION", "SCENE_CHANCE_PER_TURN", 0, (0.0002, 0.01), (-1e-9, 0.0100001)),
    ("EXPLORATION", "TRAVEL_SCENE_CHANCE_PER_TURN", 0, (0.0005, 0.01), (-1e-9, 0.0100001)))}
# What the attributes are worth, in the same form.
WORTH = {f"{group}_CONSTANTS.{name}": numbers for group, name, *numbers in (
    ("HP", "HP_PER_VITALITY", 5, (0, 3, 20), (-1, 2.5, 21)),
    ("HP", "HP_PER_LEVEL", 0, (1, 20), (-1, 0.5, 21)),
    ("HP", "REST_HEAL_SHARE", 0, (0.024, 1), (-1e-9, 1.0000001)),
    ("CHARACTER", "CRIT_CHANCE_PER_LUCK", 0, (0.015, 0.05), (-1e-9, 0.0500001)),
    ("CHARACTER", "PROFESSION_LUCK_PER_LUCK", 0, (0.5, 1), (-1e-9, 1.0000001)),
    ("COMBAT", "GLANCING_BLOW_DAMAGE", 1, (0, 0.5), (-1e-9, 1.0000001)),
    ("WORLD_EVENT", "BOSS_ATTACKS_CAN_MISS", 0, (1,), (-1, 0.5, 2)),
    ("WORLD_EVENT", "BOSS_DAMAGE_MULTIPLIER", 1, (0, 1.5, 10), (-1e-9, 10.0000001)),
    ("CHARACTER", "STAMINA_AND_MANA_PER_SPIRIT", 0, (5, 20), (-1, 0.5, 21)),
    ("CHARACTER", "REGEN_PER_SPIRIT", 0, (0.3, 2), (-1e-9, 2.0000001)),
    ("CHARACTER", "DOUBLE_HIT_CHANCE_PER_SPEED", 0, (0.0125, 0.05), (-1e-9, 0.0500001)),
    ("CHARACTER", "INITIATIVE_PER_SPEED", 0, (0.5, 2), (-1e-9, 2.0000001)),
    ("CHARACTER", "FIND_BONUS_PER_PERCEPTION", 0, (0.03, 1), (-1e-9, 1.0000001)),
    ("CHARACTER", "MAX_FIND_BONUS", 0.6, (0, 1), (-1e-9, 1.0000001)))}
# What two and three pieces of a jewellery set add, in the same form.
JEWELS = {f"JEWELLERY_SET_CONSTANTS.{name}_{size}_BONUS": (0, (1, 55, 100), (-1, 12.5, 101))
          for name in ("MIGHT", "STONE", "WIND", "FORTUNE") for size in ("SMALL", "BIG")}
ORIGINAL = {CHANCE: 0.04, TIERS[0]: 10, TIERS[1]: 16, TIERS[2]: 23, ARMOR: 0, WEAPON: 0, **dict(zip(SETS, (10, 10, 15, 15, 30))),
            **{key: usual for key, (usual, _, _) in (COSTS | WORTH | JEWELS).items()}}
PAGE = "/api/v1/game-numbers"
RAID = "/api/v1/expedition/"
WOOD, TOWN = player(210), player(242)
TRAVELLERS = [player(i) for i in range(301, 341)]
# Accuracy, armour against blows and magic, dodge, weakest and strongest blow.
STATS = ("accuracy", "defence", "magicDefence", "dodge", "damageMin", "damageMax")
SMASHING = 1_000_000
SCROLL = "/api/v1/shop/purchase/00000000-0000-4000-8000-000000000701"
# Slot, weight, skill and level of each piece. The rest is what it asks for when armor takes three quarters of its level
# and a weapon half of it.
WARDROBE = {
    "plate": ("chest", "heavy", None, 30, "strength", 22),
    "hood": ("head", "medium", None, 5, "dexterity", 3),
    "wraps": ("gloves", "light", None, 12, "intelligence", 9),
    "axe": ("main_hand", None, "melee", 25, "strength", 12),
    "bow": ("main_hand", None, "ranged", 30, "dexterity", 15),
    "staff": ("main_hand", None, "magic", 3, "intelligence", 1),
    "shield": ("off_hand", "heavy", None, 30, None, 0),
    "ring": ("ring", None, None, 30, None, 0),
    "boots": ("boots", "light", None, 1, None, 0),
}


@contextmanager
def table():
    sql(Path("numbers.sql").read_text())
    try:
        yield
    finally:
        sql("DROP TABLE game_numbers; DROP FUNCTION raise_static_data_revision() CASCADE;")


def change(key, value):
    sql(f"UPDATE game_numbers SET value={value} WHERE key='{key}'")


def page(program):
    """The page shows the numbers that count at this moment, whatever the table holds."""
    asked = count()
    with server(program) as s:
        def shown():
            # An address has 120 questions a minute.
            status, body, _ = s.ask("GET", PAGE, headers={"x-forwarded-for": f"192.0.2.{next(asked) // 100 + 1}"})
            assert status == 200 and list(body) == ["numbers"], (status, body)
            return body["numbers"]

        assert shown() == ORIGINAL, "no table yet"
        with table():
            assert shown() == ORIGINAL
            for key, values in ((CHANCE, (0, 0.03, 0.15)), (TIERS[0], (1, 15, 95)), (TIERS[1], (95,)), (TIERS[2], (1,)),
                                (ARMOR, (0.75, 1)), (WEAPON, (0.5, 1)), *((key, (0, 55, 100)) for key in SETS),
                                *((key, allowed) for key, (_, allowed, _) in (COSTS | WORTH | JEWELS).items())):
                for value in values:
                    change(key, value)
                    assert shown() == ORIGINAL | {key: value}
                change(key, ORIGINAL[key])
            # Without the table's own check. Beyond the limits of NUMBERS.md the original's number stands in.
            sql("ALTER TABLE game_numbers DROP CONSTRAINT game_numbers_value_allowed")
            strange = "'NaN'", "'Infinity'", "'-Infinity'"
            for key, values in ((CHANCE, (-1e-9, 0.15000001, *strange)), (TIERS[0], (0, 0.5, 10.5, 96, -10, 2**32 + 15, *strange)),
                                (ARMOR, (-1e-9, 1.00000001, *strange)), (WEAPON, (-1e-9, 1.00000001, *strange)),
                                *((key, (-1, 12.5, 101, 2**32 + 12, *strange)) for key in SETS),
                                *((key, (*beyond, 2**32 + 12, *strange)) for key, (_, _, beyond) in (COSTS | WORTH | JEWELS).items())):
                for value in values:
                    change(key, value)
                    assert shown() == ORIGINAL, (key, value)
                change(key, ORIGINAL[key])
            change(TIERS[0], 15)
            sql(f"""DELETE FROM game_numbers WHERE key='{CHANCE}';
                    INSERT INTO game_numbers VALUES ('SOMETHING_NEW',7,0,9,true,'A key that no server knows')""")
            assert shown() == ORIGINAL | {TIERS[0]: 15}
            sql("TRUNCATE game_numbers")
            assert shown() == ORIGINAL
        assert shown() == ORIGINAL, "the table has gone"

        assert s.ask("HEAD", PAGE)[:2] == (200, None)
        assert [s.ask("GET", PAGE + rest)[0] for rest in ("/", "?key=1", "/1", "s")] == [200, 200, 404, 404]
        assert [s.ask(method, PAGE, None, {})[0] for method in ("POST", "PUT", "DELETE")] == [404] * 3
        one = {"x-forwarded-for": "192.0.2.77"}
        assert [s.ask("GET", PAGE, headers=one)[0] for _ in range(121)] == [200] * 120 + [429]


def checked(program):
    """`online check` names every number in whose place the original's stands."""
    def named():
        code, lines = database_check(program)
        return code, [line for line in lines if line.startswith("game_numbers.")]

    rows.load(rows.tables())
    usual = named()
    assert usual[1] == [], usual
    with table():
        assert named() == usual
        change(CHANCE, 0.15)
        assert named() == usual
        sql(f"""ALTER TABLE game_numbers DROP CONSTRAINT game_numbers_value_allowed;
                UPDATE game_numbers SET value=0.5 WHERE key='{CHANCE}'; DELETE FROM game_numbers WHERE key='{TIERS[2]}'""")
        assert named() == (1, [f'game_numbers.value "{key}"' for key in (CHANCE, TIERS[2])]), named()


def chosen(seed, turns, chance):
    """The turns with an ambush, one draw for each turn as in the original."""
    return [turn for turn, draw in zip(range(1, turns + 1), dice(seed)) if draw < chance]


def journeys(program):
    """Every road has exactly the ambushes of its number. Forty roads of fifty turns, each with its own dice."""
    fresh_players()
    everybody = ids(TRAVELLERS)
    sql(f"""
        INSERT INTO zones(id,name,zone_type,travel_cost,is_starter)
            VALUES ('{WOOD}','Forest Edge','wild',50,false), ('{TOWN}','Haven','town',1,true);
        INSERT INTO zone_connections(id,from_zone_id,to_zone_id) VALUES ('road','{WOOD}','{TOWN}');
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('{world.MOUSE}','Field Mouse','{WOOD}',1,1,0,0,1,1,4);
        INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) SELECT 'blade-'||id,id,'melee',{world.NOW} FROM players WHERE id IN ({everybody});
        INSERT INTO player_zone_discoveries(id,player_id,zone_id) SELECT 'seen-'||id,id,'{TOWN}' FROM players WHERE id IN ({everybody});
    """)
    put_many(TRAVELLERS, 10000, last=world.NOW)
    met = {}
    with server(standstill(program), WORKERS=2) as s:
        def travel(chance):
            sql(f"""UPDATE players SET current_zone_id='{WOOD}',last_travelled_from_zone_id=NULL,tutorial_step=0,current_hp=50,
                    is_recovering=false WHERE id IN ({everybody})""")
            for i, who in enumerate(TRAVELLERS):
                seed = i * (2**32 // len(TRAVELLERS))
                status, body, _ = s.ask("POST", "/api/v1/zones/travel", who, {"zoneId": TOWN},
                                        headers={"x-request-id": seeded(seed), "x-forwarded-for": f"192.0.2.{i + 1}"})
                assert status == 200 and not body["aborted"], (status, body)
                assert {event["type"] for event in body["events"]} <= {"ambush_victory"}
                assert [event["turn"] for event in body["events"]] == chosen(seed, 50, chance), (seed, chance)
                met[chance] = met.get(chance, 0) + len(body["events"])

        travel(0.04)
        with table():
            for chance in (0.04, 0.03, 0, 0.15):
                change(CHANCE, chance)
                travel(chance)
    assert met[0] == 0 < met[0.03] < met[0.04] < met[0.15], met


def member(s, who, account, role="player"):
    s.tokens[who] = token(who, accountId=account, role=role)


def refusal(reply):
    status, body, _ = reply
    return status if status < 300 else (status, body["error"]["code"], body["error"]["message"])


def mobs(rooms="*"):
    """The monsters of a raid, of all its rooms or of one."""
    return [json.loads(mob) for mob, in sql(f"SELECT jsonb_path_query(room_definitions,'$[{rooms}].mobs[*]') FROM guild_expeditions")]


def launch(s, leader):
    """A new raid in place of the old one."""
    sql("""TRUNCATE guild_expeditions CASCADE; TRUNCATE expedition_cooldowns; TRUNCATE rattle.expedition_fights;
           UPDATE guilds SET treasury_turns=1000000""")
    status, body, _ = s.ask("POST", RAID + "launch", leader, {"tier": 1})
    assert status == 201, (status, body)
    return RAID + body["expedition"]["id"]


def levels(program):
    """The level counts at sign-up. Whoever is on the list stays there, and bots come five levels above it."""
    (leader, first), (other, second) = rounds.expedition_fixture()
    with server(program) as s, table():
        member(s, leader, first, "admin")
        member(s, other, second)
        sql(f"UPDATE accounts SET role='admin' WHERE id='{first}'")
        path = launch(s, leader)
        low = lambda level: (400, "LEVEL_TOO_LOW", f"Character level {level} required for tier 1")
        change(TIERS[0], 15)
        for level, answer in ((14, low(15)), (15, 200)):
            sql(f"UPDATE players SET character_level={level} WHERE id='{other}'")
            reply = refusal(s.ask("POST", path + "/signup", other, {}))
            assert reply == answer, ("sign-up at level", level, reply)
        change(TIERS[0], 50)
        assert refusal(s.ask("POST", path + "/signup", leader, {})) == low(50)
        assert sql("SELECT player_id FROM guild_expedition_members") == [[other]]
        status, body, _ = s.ask("POST", "/api/v1/admin/expedition/fill", leader, {})
        assert status == 200 and body["botsCreated"] == 4, (status, body)
        assert sql("SELECT DISTINCT character_level FROM players WHERE is_bot AND username LIKE 'ExpBot_%'") == [["55"]], "bots of another level"
        assert s.ask("POST", path + "/force-start", leader, {})[0] == 200
        assert sql("SELECT count(*) FROM guild_expedition_members") == [["5"]]


def strength(mob):
    return [mob["maxHp"], *(mob["stats"][name] for name in STATS)]


def stored(season):
    """What the rows say now about each raid monster."""
    where = f"season_id='{season}'" if season else "season_id IS NULL"
    lines = sql(f"""SELECT name,hp,accuracy,defence,magic_defence,evasion,damage_min,damage_max FROM mob_templates
                    WHERE is_expedition_mob AND {where}""")
    return {name: [int(n) for n in numbers] for name, *numbers in lines}


def monsters(program):
    """A room gets its monsters from the rows of that moment and keeps them. The guild's season comes first."""
    (leader, first), (other, second) = rounds.expedition_fixture()
    with server(program) as s:
        member(s, leader, first)
        member(s, other, second)
        path, before = launch(s, leader), stored(None)
        assert len(before) == 32 and all(strength(mob) == before[mob["name"]] for mob in mobs())
        begun = mobs()
        sql("""UPDATE mob_templates SET hp=hp+1000,accuracy=accuracy+1,defence=defence+2,magic_defence=magic_defence+3,evasion=evasion+4,
               damage_min=damage_min+5,damage_max=damage_max+6 WHERE is_expedition_mob""")
        after = stored(None)
        for who in (leader, other):
            assert s.ask("POST", path + "/signup", who, {})[0] == 200
        assert s.ask("POST", path + "/force-start", leader, {})[0] == 200
        assert mobs() == begun
        sql("UPDATE guild_expedition_members SET current_hp=0")
        assert s.ask("POST", path + "/force-round", leader, {})[0] == 200
        assert sql("SELECT status,wipe_count FROM guild_expeditions") == [["recruiting", "1"]]
        assert all(strength(mob) == after[mob["name"]] != before[mob["name"]] for mob in mobs())

        # A season with rows of its own only for the last monster of each raid. Those four have a `the` in their names.
        sql("""INSERT INTO seasons(id,name,starts_at,ends_at) VALUES ('frost','Frost','2026-01-01','2099-01-01'),('sun','Sun','2026-01-01','2099-01-01');
               INSERT INTO mob_templates SELECT (jsonb_populate_record(NULL::mob_templates,to_jsonb(m)||jsonb_build_object(
                   'id',gen_random_uuid()::text,'season_id','frost','hp',hp+5000))).* FROM mob_templates m WHERE is_expedition_mob AND name ~* 'the '""")
        frost = stored("frost")
        assert len(frost) == 4
        for season, own in (("NULL", {}), ("'frost'", frost), ("'sun'", {})):
            sql(f"UPDATE guilds SET season_id={season}")
            launch(s, leader)
            *others, last = mobs()
            assert strength(last) == (own or after)[last["name"]] and all(strength(mob) == after[mob["name"]] for mob in others), season

    # The new table comes with the numbers that every server had built in, for each row of these monsters.
    with table():
        assert stored(None) == before and stored("frost") == {name: before[name] for name in frost}, "raid rows"
        # A second run stops at the table, also in a psql that goes on after an error. What the host has changed stays.
        sql("UPDATE mob_templates SET hp=hp+1 WHERE is_expedition_mob")
        again = subprocess.run([*PSQL, "-v", "ON_ERROR_STOP=0"], input=Path("numbers.sql").read_bytes(), capture_output=True, timeout=60)
        assert b"already exists" in again.stderr and stored(None) == {name: [hp + 1, *rest] for name, (hp, *rest) in before.items()}, "a second run"


def arm(room, **numbers):
    """Gives every monster of one room these numbers and full health, and the party too. The server keeps what it knows about the room."""
    rooms = json.loads(sql("SELECT room_definitions FROM guild_expeditions")[0][0])
    for mob in rooms[room]["mobs"]:
        mob["maxHp"] = numbers.get("maxHp", mob["maxHp"])
        mob["hp"] = mob["maxHp"]
        mob["stats"] |= {name: numbers[name] for name in STATS if name in numbers}
    sql(f"""UPDATE guild_expeditions SET room_definitions=$rooms${json.dumps(rooms)}$rooms$,next_round_at=TIMESTAMP '2099-01-01';
            UPDATE guild_expedition_members SET current_hp=max_hp,current_stamina=max_stamina,is_knocked_out=false,active_effects='[]'""")


def phases(s, path, who):
    """What happened in one round. A lost attempt keeps its rounds elsewhere."""
    status, body, _ = s.ask("POST", path + "/force-round", who, {})
    assert status == 200, (status, body)
    return json.loads(sql("""SELECT COALESCE(round_summaries->-1,expedition_attempt_logs->-1->'roundLogs'->-1)->'phases'
                             FROM guild_expeditions""")[0][0])


def fight(s, path, who):
    """The blows of one round, those of the party and those of the monsters."""
    told = phases(s, path, who)
    return told["playerAttacks"], [target for deed in told["mobActions"] for target in deed["targets"]], told["outcome"]


def blows(program):
    """A fight counts with the numbers of its room, not with those that the original has for the name."""
    path = rounds.before_step("conquest", "clear-room-1")["requests"][0]["url"].removesuffix("/auto-resolve")
    with server(program) as s:
        who = rounds.login(s)[0]
        arm(0, maxHp=5000, accuracy=21, defence=SMASHING, magicDefence=SMASHING, dodge=7, damageMin=1, damageMax=1)
        hits = []
        for _ in range(4):
            ours, theirs, _ = fight(s, path, who)
            assert {blow["defenderAvoidScore"] for blow in ours} == {7} and {blow["mobHitScore"] for blow in theirs} == {21}, "not the room's numbers"
            assert all(blow["damageTaken"] <= 1 for blow in theirs)
            hits += [blow["totalDamage"] for blow in ours if blow["hit"]]
        assert hits and set(hits) == {1}, hits
        arm(0, maxHp=5000, accuracy=SMASHING, dodge=0, defence=0, magicDefence=0, damageMin=900_000, damageMax=900_000)
        ours, theirs, end = fight(s, path, who)
        assert any(blow["totalDamage"] > 1 for blow in ours if blow["hit"])
        assert any(blow["knockedOut"] for blow in theirs) and all(blow["knockedOut"] for blow in theirs if blow["damageTaken"]), theirs


def called(program):
    """A boss calls monsters with the strength of that moment. Then they keep it."""
    path = rounds.before_step("conquest", "clear-room-5")["requests"][0]["url"].removesuffix("/auto-resolve")
    with server(program) as s:
        who = rounds.login(s)[0]
        arm(4, maxHp=9000)
        king, = mobs(4)
        sql("""UPDATE guild_expeditions SET round_number=4;
               UPDATE mob_templates SET hp=4321,accuracy=22,defence=1000000,magic_defence=1000000,evasion=9,damage_min=2,damage_max=3 WHERE is_expedition_mob""")
        fight(s, path, who)
        first, *guards = mobs(4)
        assert strength(first) == strength(king) and first["name"] == king["name"]
        assert guards and all(mob["id"].startswith("mob-summon-") for mob in guards), guards
        assert all(strength(mob) == [4321, 22, 1000000, 1000000, 9, 2, 3] and mob["hp"] == 4321 for mob in guards), guards
        sql("UPDATE mob_templates SET hp=11,defence=0,magic_defence=0,evasion=0 WHERE is_expedition_mob")
        sql(f"UPDATE guild_expedition_members SET current_hp=max_hp,current_stamina=max_stamina,target_mob_id='{guards[0]['id']}'")
        ours, _, _ = fight(s, path, who)
        aimed = [blow for blow in ours if blow["targetMobId"] == guards[0]["id"]]
        assert aimed and all(blow["defenderAvoidScore"] == 9 and blow.get("totalDamage", 1) == 1 for blow in aimed), ours


def midway(program):
    """Somebody changes a worn belt while a fight is being prepared. That fight still counts with the belt it began with."""
    fresh_players()
    who, rival, mouse = player(404), player(405), player(244)
    sql(f"""INSERT INTO zones(id,name,zone_type,travel_cost,is_starter)
                VALUES ('{WOOD}','Forest Edge','wilderness',1,false), ('{TOWN}','Haven','town',1,true);
            INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
                VALUES ('{mouse}','Field Mouse','{WOOD}',8,8,1,2,1,3,4);
            INSERT INTO item_templates(id,name,item_type,slot) VALUES ('belt','Belt','armor','belt');
            INSERT INTO items(id,template_id,owner_id) VALUES ('belt','belt','{who}');
            INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{who}','belt','belt');
            INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) VALUES ('blade','{who}','melee',{world.NOW});
            UPDATE players SET character_level=10 WHERE id='{rival}';""")
    # Each fight reads the table with the lock after the health and before the rest of what the hero wears.
    fights = [(WOOD, "mob_templates", "/api/v1/combat/start", {"zoneId": WOOD, "mobTemplateId": mouse}, "playerMaxHp"),
              (TOWN, "pvp_cooldowns", "/api/v1/pvp/challenge", {"targetId": rival}, "combatantAMaxHp")]
    seen = []
    with server(program) as s, ThreadPoolExecutor(1) as pool:
        warm_visit(s, who, fixed=False)
        for place, table, path, order, most in fights:
            sql(f"""UPDATE item_templates SET base_stats='{{"health":50}}' WHERE id='belt';
                    UPDATE players SET character_level=10,current_zone_id='{place}',current_hp=150,last_hp_regen_at={world.NOW}
                        WHERE id='{who}';""")
            with closing(Session()) as other:
                other.ask(f"BEGIN; LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE;")
                reply = pool.submit(s.ask, "POST", path, who, order)
                waits()
                other.ask("""UPDATE item_templates SET base_stats='{"health":10}' WHERE id='belt'; COMMIT;""")
            status, body, _ = reply.result()
            seen.append((status, body.get("combat", {}).get(most), s.ask("GET", "/api/v1/hp", who)[1]["maxHp"]))
    assert seen == [(200, 150, 110)] * 2, seen


def dress(heroes, **points):
    """Heroes of level 30 with every piece of the wardrobe in a full backpack, enough tokens for a scroll, and these points."""
    fresh_players()
    seed_shop_items()
    everybody = ids(heroes)
    text = lambda value: f"'{value}'" if value else "NULL"
    pieces = ",".join(f"('{name}','{name}','{'weapon' if skill else 'armor'}','{slot}',{text(weight)},{text(skill)},{level})"
                      for name, (slot, weight, skill, level, *_) in WARDROBE.items())
    sql(f"""INSERT INTO item_templates(id,name,item_type,slot,weight_class,required_skill,required_level) VALUES {pieces},
                ('stone','Stone','resource',NULL,NULL,NULL,1);
            INSERT INTO items(id,template_id,owner_id,rarity,quantity,in_stash) SELECT md5(t.id||p.id||n)::uuid,t.id,p.id,'common',1,false
                FROM players p, item_templates t, generate_series(1,CASE t.id WHEN 'stone' THEN 60 ELSE 1 END) n WHERE p.id IN ({everybody});
            UPDATE players SET character_level=30,attributes='{json.dumps(points)}' WHERE id IN ({everybody});
            INSERT INTO player_skills(id,player_id,skill_type,level,xp,last_xp_reset_at)
                SELECT skill||' '||p.id,p.id,skill,30,0,{world.NOW} FROM players p, unnest(ARRAY['melee','ranged','magic']) skill WHERE p.id IN ({everybody});
            INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,quest_tokens)
                SELECT 'quests '||id,id,{world.NOW},{world.NOW},40 FROM players WHERE id IN ({everybody});""")


def put_on(s, who, piece):
    item = str(UUID(md5(f"{piece}{who}1".encode()).hexdigest()))
    return refusal(s.ask("POST", "/api/v1/equipment/equip", who, {"itemId": item, "slot": WARDROBE[piece][0]}))


def worn(who):
    return {piece for piece, in sql(f"SELECT i.template_id FROM player_equipment e JOIN items i ON i.id=e.item_id WHERE e.player_id='{who}'")}


def points(who, **spent):
    sql(f"UPDATE players SET attributes='{json.dumps(spent)}' WHERE id='{who}'")


def ask_for_points():
    change(ARMOR, 0.75)
    change(WEAPON, 0.5)


def gear(program):
    """A piece asks for its points when somebody puts it on. One too few is refused and changes nothing."""
    hero = player(401)
    dress([hero])
    with server(program) as s:
        assert all(put_on(s, hero, piece) == 200 for piece in WARDROBE), "without the table"
        with table():
            sql(f"UPDATE player_equipment SET item_id=NULL WHERE player_id='{hero}'")
            assert all(put_on(s, hero, piece) == 200 for piece in WARDROBE), "with the original's numbers"
            ask_for_points()
            before, reply = worn(hero), put_on(s, hero, "axe")
            assert reply == (400, "INSUFFICIENT_ATTRIBUTE", "Insufficient strength to equip item (requires 12)"), ("axe", reply)
            assert worn(hero) == before == {"plate", "hood", "wraps", "staff", "shield", "ring", "boots"}, "worn gear stays on"
            sql(f"UPDATE player_equipment SET item_id=NULL WHERE player_id='{hero}'")
            for piece, (*_, attribute, needed) in WARDROBE.items():
                many = {name: 30 for name in ("vitality", "strength", "dexterity", "intelligence", "luck") if name != attribute}
                if attribute:
                    points(hero, **many, **{attribute: needed - 1})
                    before, reply = worn(hero), put_on(s, hero, piece)
                    assert reply == (400, "INSUFFICIENT_ATTRIBUTE", f"Insufficient {attribute} to equip item (requires {needed})"), (piece, reply)
                    assert worn(hero) == before
                    points(hero, **{attribute: needed})
                else:
                    points(hero)
                reply = put_on(s, hero, piece)
                assert reply == 200 and piece in worn(hero), (piece, reply)
            sql(f"UPDATE players SET character_level=29 WHERE id='{hero}'")
            assert put_on(s, hero, "plate") == (400, "INSUFFICIENT_LEVEL", "Insufficient character level to equip chest (requires level 30)"), "the level comes first"


def scroll(program):
    """An Attribute Reset Scroll takes off what asks for points, although the backpack is full. Everything else stays on."""
    first, second = heroes = [player(402), player(403)]
    dress(heroes, strength=30, dexterity=30, intelligence=30)
    everything = set(WARDROBE) - {"axe", "bow"}
    with server(program) as s, table():
        for who in heroes:
            assert all(put_on(s, who, piece) == 200 for piece in WARDROBE) and worn(who) == everything
        for who, left in ((first, everything), (second, {"shield", "ring", "boots"})):
            status, body, _ = s.ask("POST", SCROLL, who, {})
            assert status == 200 and body["effect"] == {"type": "attribute_reset", "refundedPoints": 90}, (status, body)
            assert worn(who) == left, ("after the scroll", worn(who))
            assert sql(f"SELECT attributes->>'strength',attribute_points FROM players WHERE id='{who}'") == [["0", "90"]]
            ask_for_points()
        status, body, _ = s.ask("GET", "/api/v1/player/equipment", second)
        assert status == 200 and {place["slot"] for place in body["equipment"] if place["itemId"]} == {"off_hand", "ring", "boots"}, body
        assert sql(f"SELECT count(*) FROM items WHERE owner_id='{second}'") == [[str(60 + len(WARDROBE))]]


def both(program):
    """Who puts plate on and uses the scroll in the same moment ends without points and without the plate, in either order."""
    heroes = [player(i) for i in range(410, 470)]
    dress(heroes, strength=22)
    with server(program) as s, table(), ThreadPoolExecutor(2 * len(heroes)) as pool:
        ask_for_points()
        replies = []
        for i, who in enumerate(heroes):
            asks = [lambda who=who: put_on(s, who, "plate"), lambda who=who: refusal(s.ask("POST", SCROLL, who, {}))]
            jobs = [pool.submit(ask) for ask in (asks if i % 2 else reversed(asks))]
            replies.append(jobs if i % 2 else jobs[::-1])
        orders = {(plate.result(), reset.result()) for plate, reset in replies}
    late = 400, "INSUFFICIENT_ATTRIBUTE", "Insufficient strength to equip item (requires 22)"
    assert orders == {(200, 200), (late, 200)}, orders
    assert sql("SELECT count(*) FROM player_equipment WHERE item_id IS NOT NULL") == [["0"]], "plate without strength"


TESTS = page, checked, journeys, levels, monsters, blows, called, midway, gear, scroll, both


if __name__ == "__main__":
    run_tests(TESTS)
