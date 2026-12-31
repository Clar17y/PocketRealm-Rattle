"""What the pieces of a raid set give with other percentages than usual: "Bonuses of a raid set" in NUMBERS.md.

    raid_sets.py SERVER [NAME...]

Only for the closed box. With 0 and 100 percent no second hit, no splash and no mana is left to chance. A whole raid with the usual
percentages, which the later original has recorded, is in online/reference/later.
"""
from contextlib import contextmanager
from pathlib import Path

from check import run_tests, server, sql
import rounds
from shared_numbers import RAID, SETS, arm, change, launch, member, phases, table

HEALTH, CRITICAL, DOUBLE, MANA, SPLASH = SETS


@contextmanager
def heroes(program):
    """A guild with two heroes of 500 health who wear nothing."""
    (leader, first), (other, second) = rounds.expedition_fixture()
    sql(Path("raid_shop.sql").read_text())
    sql("UPDATE player_equipment SET item_id=NULL")
    with server(program) as s, table():
        member(s, leader, first)
        member(s, other, second)
        yield s, leader, other


def wear(who, name, *slots, durability=140):
    for slot in slots:
        sql(f"""WITH piece AS (INSERT INTO items(id,template_id,owner_id,rarity,max_durability,current_durability)
                    VALUES (gen_random_uuid()::text,'expedition_{name}_{slot}','{who}','epic',140,{durability}) RETURNING id)
                UPDATE player_equipment SET item_id=(SELECT id FROM piece) WHERE player_id='{who}' AND slot='{slot}'""")


def plan(who, action):
    sql(f"""INSERT INTO combat_templates(id,player_id,name,is_active,updated_at) VALUES ('{who}','{who}','Raid',true,now());
            INSERT INTO combat_template_slots(id,template_id,sort_order,action_id) VALUES ('{who}','{who}',0,'{action}')""")


def enter(s, *party):
    path = launch(s, party[0])
    for who in party:
        assert s.ask("POST", path + "/signup", who, {})[0] == 200
    return path


# Monsters that hardly hurt and do not fall.
HARMLESS = dict(maxHp=100_000, dodge=0, damageMin=1, damageMax=1)


def begin(s, path, leader):
    assert s.ask("POST", path + "/force-start", leader, {})[0] == 200
    arm(0, **HARMLESS)


def finish(s, path, leader):
    """The monsters of this room fall with one blow each. Everybody goes into the rest with ten health less than the most."""
    [[room]] = sql("SELECT current_room FROM guild_expeditions")
    arm(int(room), maxHp=1)
    sql("UPDATE guild_expedition_members SET current_hp=max_hp-10")
    while sql("SELECT current_room FROM guild_expeditions") == [[room]]:
        phases(s, path, leader)


def pools():
    lines = sql("SELECT player_id,current_hp,max_hp FROM guild_expedition_members")
    return {who: (int(hp), int(most)) for who, hp, most in lines}


def hits(s, path, leader):
    """How often the leader hit in four rounds, how often of these a second time, and how often critically."""
    mine = [line for _ in range(4) for line in phases(s, path, leader)["playerAttacks"] if line["playerId"] == leader and line.get("hit")]
    second = sum(line["actionLabel"].endswith(" (double hit)") for line in mine)
    return len(mine) - second, second, sum(line["crit"] for line in mine)


def texts(program):
    """The shop promises the percentages of the table."""
    with heroes(program) as (s, leader, _):
        for percent, key in enumerate(SETS, 1):
            change(key, percent)
        status, body, _ = s.ask("GET", RAID + "shop", leader)
        assert status == 200 and len(body["items"]) == 15, (status, body)
        assert {item["setId"]: (item["setBonus2pc"], item["setBonus4pc"]) for item in body["items"]} == {
            "vanguard": ("+1% max HP", "Counter triggers AoE taunt"), "sharpshooter": ("+2% crit chance", "3% double-hit"),
            "arcanist": ("+4% mana regen", "Heal splash 5% to lowest HP")}, "other percentages"


def health(program):
    """Two whole pieces of Vanguard raise the maximum at sign-up, for each room with its rest and at the return, but not
    outside a raid. A broken one counts for nothing."""
    with heroes(program) as (s, leader, other):
        wear(leader, "vanguard", "head", "chest")
        wear(other, "vanguard", "legs")
        wear(other, "vanguard", "boots", durability=0)
        change(HEALTH, 25)
        path = enter(s, leader, other)
        assert pools() == {leader: (725, 725), other: (540, 540)}, ("sign-up", pools())
        assert s.ask("GET", "/api/v1/hp", leader)[1]["maxHp"] == 580, "outside a raid"
        change(HEALTH, 50)
        begin(s, path, leader)
        phases(s, path, leader)
        (hp, most), (_, usual) = pools()[leader], pools()[other]
        # Nobody gets health from it, only room for more.
        assert (most, usual) == (870, 540) and 700 < hp <= 725, ("a round", pools())
        finish(s, path, leader)
        assert pools() == {leader: (870, 870), other: (540, 540)}, ("the rest", pools())
        change(HEALTH, 10)
        sql(f"UPDATE guild_expedition_members SET is_knocked_out=true,current_hp=0 WHERE player_id='{leader}'")
        status, body, _ = s.ask("POST", path + "/recover", leader, {})
        assert status == 200, (status, body)
        assert (body["member"]["currentHp"], body["member"]["maxHp"]) == pools()[leader] == (191, 638), ("the return", pools()[leader])


def kept(program):
    """A room keeps the pieces and the percentages of its first round. The next one looks again."""
    with heroes(program) as (s, leader, other):
        pieces = "head", "chest", "gloves", "legs"
        wear(leader, "sharpshooter", *pieces)
        change(DOUBLE, 100)
        path = enter(s, leader, other)
        begin(s, path, leader)

        def land(times, where):
            first, second, _ = hits(s, path, leader)
            assert first and second == first * (times - 1), (where, first, second)

        land(2, "four pieces")
        change(DOUBLE, 0)
        sql("UPDATE player_equipment SET item_id=NULL")
        land(2, "the same room")
        change(DOUBLE, 100)
        finish(s, path, leader)
        arm(1, **HARMLESS)
        land(1, "the next room")
        wear(leader, "sharpshooter", *pieces)
        land(1, "put on too late")
        finish(s, path, leader)
        arm(2, **HARMLESS)
        land(2, "the last room")


def fights(program):
    """At 100 percent every hit is critical and lands twice, twice the mana comes back, and a second hero gets the whole
    heal too. At 0 percent every hit lands once, and nobody gets more mana or a second heal."""
    with heroes(program) as (s, leader, other):
        wear(leader, "sharpshooter", "head", "chest", "gloves", "legs")
        wear(other, "arcanist", "head", "chest", "gloves", "legs")
        plan(other, "heal_ally")
        for percent in (100, 0):
            for key in (CRITICAL, DOUBLE, MANA, SPLASH):
                change(key, percent)
            path = enter(s, leader, other)
            begin(s, path, leader)
            sql(f"UPDATE guild_expedition_members SET current_mana=60,current_hp=CASE player_id WHEN '{leader}' THEN 100 ELSE 200 END")
            heals = [(line["actionLabel"], line["targetPlayerId"], line["amountHealed"]) for line in phases(s, path, leader)["healing"]]
            splash = [("Heal Ally (splash)", other, 150)] if percent else []
            assert heals == [("Heal Ally", leader, 150), *splash], ("heals", percent, heals)
            # A heal costs 35, and with magic 20 a round brings 8 back.
            mana = int(sql(f"SELECT current_mana FROM guild_expedition_members WHERE player_id='{other}'")[0][0])
            assert mana == 60 - 35 + (16 if percent else 8), ("mana", percent, mana)
            first, second, critical = hits(s, path, leader)
            assert 0 < first and second == (first if percent else 0), ("second hits", percent, first, second)
            assert not percent or critical == first + second, ("critical", first, second, critical)


def taunts(program):
    """Counter taunts for whoever wears four whole pieces of Vanguard."""
    with heroes(program) as (s, leader, other):
        wear(leader, "vanguard", "head", "chest", "gloves")
        plan(leader, "counter")
        for durability in (0, 140):
            wear(leader, "vanguard", "legs", durability=durability)
            path = enter(s, leader, other)
            begin(s, path, leader)
            phases(s, path, leader)
            threat = float(sql(f"SELECT threat_value FROM guild_expedition_members WHERE player_id='{leader}'")[0][0])
            assert (threat >= 500) == (durability > 0), ("threat", durability, threat)


TESTS = texts, health, kept, fights, taunts


if __name__ == "__main__":
    run_tests(TESTS)
