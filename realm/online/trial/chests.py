"""What the chest of an encounter site holds, by the monsters that were beaten there: shared/ground/CONTRACT.md.

    chests.py SERVER [NAME...]

Only for the closed box. Nobody fights here. A chest also opens when the player enters a room that has nobody left, and twenty
beaten elites give it so many rolls that luck can't hide a mistake.
"""
import json

from battle import NOW
from check import player, run_tests, seeded, server, sql, standstill
from faults import fresh_players

SITE = "49b2bb4e-face-4000-8000-{:012}"
# In the cave a spider drops silk and a sac, a beetle a shell and an ooze nothing. Nobody there drops the coin, the fur or the
# potion: an old spider in the mines has the coin, and a wolf, which is no spider, the fur.
DROPS = [("spider", "silk"), ("spider", "sac"), ("beetle", "shell"), ("old", "coin"), ("wolf", "fur")]
# By the number of rooms.
CHESTS = {4: ("epic", ["silk", "sac", "shell", "coin", "fur", "potion"]), 3: ("rare", ["silk", "shell", "potion"])}


def nest():
    fresh_players()
    chests = [(rarity, item) for rarity, items in CHESTS.values() for item in items]
    sql(f"""
        INSERT INTO zones(id,name,travel_cost,zone_type) VALUES ('cave','Cave Entrance',1,'wild'),('mines','Deep Mines',1,'wild');
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
            VALUES ('spiders','Spiders','Nest','Nest','Nest'),('wolves','Wolves','Den','Den','Den');
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            SELECT id,id,zone,1,1,0,0,1,1,1 FROM (VALUES ('spider','cave'),('beetle','cave'),('ooze','cave'),('old','mines'),('wolf','cave')) m(id,zone);
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role)
            VALUES ('spiders','spider','trash'),('spiders','beetle','trash'),('spiders','ooze','trash'),('spiders','old','trash'),('wolves','wolf','trash');
        INSERT INTO item_templates(id,name,item_type,stackable) VALUES ('silk','Spider Silk','resource',true),('sac','Venom Sac','resource',true),
            ('shell','Shell','resource',true),('coin','Old Coin','resource',true),('fur','Fur','resource',true),('potion','Potion','consumable',true);
        INSERT INTO drop_tables(id,mob_template_id,item_template_id,drop_chance,min_quantity,max_quantity)
            VALUES {','.join(f"('{mob}-{item}','{mob}','{item}',1,1,1)" for mob, item in DROPS)};
        INSERT INTO chest_drop_tables(id,mob_family_id,zone_id,chest_rarity,item_template_id,drop_chance,min_quantity,max_quantity)
            VALUES {','.join(f"('{rarity}-{item}','spiders','cave','{rarity}','{item}',{4 if item == 'potion' else 1},1,1)" for rarity, item in chests)};
    """)


def opened(s, i, beaten, other, rooms=4):
    """How often a chest gives each item, if these elites were beaten. Of the other kind twenty have left, one leaves now and
    one is still there, in a room that the player has passed."""
    who, key = player(i), SITE.format(i)
    monsters = [(1, other, "alive")] * 2 + [(1, other, "decayed")] * 20 + [(2, mob, "defeated") for mob in beaten]
    mobs = [{"slot": slot, "room": room, "mobTemplateId": mob, "role": "elite", "status": status, "prefix": None}
            for slot, (room, mob, status) in enumerate(monsters)]
    # Four hours for each one that leaves.
    sql(f"""INSERT INTO encounter_sites(id,player_id,zone_id,mob_family_id,name,size,mobs,discovered_at,total_rooms,current_room)
            VALUES ('{key}','{who}','cave','spiders','Nest','large','{json.dumps({"mobs": mobs})}',{NOW}-INTERVAL '84 hours',{rooms},2);
        UPDATE players SET current_zone_id='cave' WHERE id='{who}'""")
    status, answer, _ = s.ask("POST", f"/api/v1/combat/sites/{key}/start-room", who, {}, headers={"x-request-id": seeded(i)})
    assert status == 200 and answer["siteAutoCleared"], (status, answer)
    assert answer["chestReward"]["rarity"] == CHESTS[rooms][0], answer
    return {item["itemTemplateId"]: item["quantity"] for item in answer["chestReward"]["materials"]}


def beaten(program):
    """Every roll belongs to one of the beaten monsters and gives something that it can leave."""
    nest()
    free = {"coin", "fur", "potion"}
    ways = {"spiders": (["spider"] * 20, "beetle", 4, {"silk", "sac", *free}), "beetles": (["beetle"] * 20, "spider", 4, {"shell", *free}),
            "both": (["spider", "beetle"] * 10, "ooze", 4, {"silk", "sac", "shell", *free}),
            "oozes": (["ooze"] * 20, "spider", 3, {"silk", "shell", "potion"})}
    with server(standstill(program)) as s:
        for i, (way, (mobs, other, rooms, expected)) in enumerate(ways.items(), 631):
            found = opened(s, i, mobs, other, rooms)
            assert set(found) == expected, (way, sorted(found))
            # One guaranteed roll and one more for each elite, and five times what the rooms give.
            base, rest = divmod(sum(found.values()) - 21, 5)
            assert rest == 0 and base in (range(5, 10) if rooms == 4 else range(3, 7)), (way, found)


def known(program):
    """The guaranteed rolls give what the family is known for, if the monster drops it."""
    nest()
    with server(standstill(program)) as s:
        found = opened(s, 641, ["spider"] * 20, "beetle")
        assert found["silk"] >= 21, ("silk", found["silk"])


TESTS = [beaten, known]


if __name__ == "__main__":
    run_tests(TESTS)
