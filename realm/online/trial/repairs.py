"""Two repairs of REPAIRS.md: gear from hidden caches has its bonuses, and the raid shop sells its fifteen items.

    repairs.py SERVER [NAME...]
"""
from collections import Counter
import json
from math import floor
from pathlib import Path

from check import database_check, dice, player, put, run_tests, server, sql, standstill, token, until
from faults import fresh_players
import rows
from world import A, NOW, ZONE, trip, wolves

# What the caches hide, in the order in which a draw finds it: its family, the kinds of bonuses for the slot, and what the item has without them.
GEAR = {
    "belt": ("wolves", ("armor", "magicDefence", "health", "inventorySlots"), {"armor": 20, "health": 50}),
    "sword": ("wolves", ("attack", "critChance", "critDamage", "accuracy"), {"attack": 30}),
    "boots": ("bears", ("armor", "magicDefence", "health", "dodge"), {"dodge": 20, "armor": 10}),
}
# The sizes of GEAR.md: two kinds have their own range, attack follows the item's own, and the others follow its level.
CRITICAL = {"critChance": (0.02, 0.04), "critDamage": (0.15, 0.25)}
LEVEL = 40
SHARES = {"armor": 0.2, "magicDefence": 0.28, "health": 0.15, "accuracy": 0.1, "dodge": 0.05, "inventorySlots": 0.07}
# The share of each rarity in 101 caches. Its place is its number of rolls.
RARITIES = {"common": 50, "uncommon": 30, "rare": 15, "epic": 5, "legendary": 1}
SHOP = "/api/v1/expedition/shop"
TURNS = 2500
# The chances to find a node, a cache or an event in one turn, and that a cache holds something of its own family.
NODE, CACHE, EVENT, OWN = 0.0005, 0.0002, 0.0001, 0.15


def den():
    """Every hidden cache holds a bound item of the wolves or the bears, because the meadow has no gems. No event is a boss.
    The bears come first among the recipes and in the meadow, but not among the families."""
    fresh_players()
    wolves()
    sql(f"""
        UPDATE mob_templates SET is_boss=false;
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large) VALUES ('bears','Bears','Cave','Cave','Cave');
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role) VALUES ('bears','alpha','boss'),('bears','wolf','trash');
        DELETE FROM zone_mob_families;
        INSERT INTO zone_mob_families(zone_id,mob_family_id,min_size,max_size) VALUES ('{ZONE}','bears','small','small'),('{ZONE}','wolves','small','small');
        DELETE FROM crafting_recipes; DELETE FROM item_templates WHERE id='fang';
        INSERT INTO item_templates(id,name,item_type,slot,max_durability,base_stats,required_level) VALUES
            ('stone','Stone','resource',NULL,1,'{{}}',1),
            ('boots','Bear Boots','armor','boots',40,'{json.dumps(GEAR["boots"][2])}',{LEVEL}),
            ('belt','Wolf Belt','armor','belt',40,'{json.dumps(GEAR["belt"][2])}',{LEVEL}),
            ('sword','Wolf Sword','weapon','main_hand',40,'{json.dumps(GEAR["sword"][2])}',{LEVEL});
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,soulbound,mob_family_id,turn_cost,materials,xp_reward)
            SELECT 'hidden '||item,'weaponsmithing',1,item,true,family,1,'[]',1
                FROM (VALUES ('boots','bears'),('belt','wolves'),('sword','wolves')) AS hidden(item,family);
    """)


def rarity_of(draw):
    draw *= sum(RARITIES.values())
    for rarity, share in RARITIES.items():
        draw -= share
        if draw < 0:
            return rarity


def rolled(name, draws):
    """The bonuses of these rolls. Each takes two draws, the kind and the size. No kind comes twice."""
    _, kinds, base = GEAR[name]
    found = {}
    for draw, place in zip(draws[::2], draws[1::2]):
        left = [kind for kind in kinds if kind not in found]
        kind = left[floor(draw * len(left))]
        low, high = CRITICAL.get(kind, (0.05, 0.1) if kind == "attack" else (0.7, 1.3))
        size = low + place * (high - low)
        if kind in CRITICAL:
            found[kind] = floor(size * 100 + 0.5) / 100
        else:
            found[kind] = max(1, floor((base[kind] if kind == "attack" else LEVEL * SHARES[kind]) * size + 0.5))
    return bonus(found or None)


def bonus(stats):
    return stats and tuple(sorted((kind, round(size, 9)) for kind, size in stats.items()))


def foretold(number):
    """What a trip finds and when, the items of its caches, and how many come from the cache's own family, all from its dice alone.
    Each turn takes four draws, the last two for a node and a cache, and a fifth until one finds an event. Then the finds follow in their
    order: an event or a node takes two, and a cache one for its family, bears or wolves. At the end each cache draws for something of its
    own family, for the recipe, for the rarity, and twice for each roll. Without such luck and without gems it holds something of any
    family here."""
    dealt = dice(int(player(1000 + number)[-8:], 16))

    def draw(times):
        return [next(dealt) for _ in range(times)]

    finds, waiting = [], True
    for turn in range(1, TURNS + 1):
        *_, node, cache = draw(4)
        if node < NODE:
            finds.append((turn, "resource_node"))
        if cache < CACHE:
            finds.append((turn, "hidden_cache"))
        if waiting and next(dealt) < EVENT:
            waiting = False
            finds.append((turn, "world event"))
    families = []
    for _, kind in finds:
        if kind == "hidden_cache":
            families.append("bears" if draw(1)[0] < 0.5 else "wolves")
        else:
            draw(2)
    found, own = Counter(), 0
    for family in families:
        luck, recipe, rarity = draw(3)
        own += luck < OWN
        choice = [name for name, (whose, *_) in GEAR.items() if luck >= OWN or whose == family]
        name, rarity = choice[floor(recipe * len(choice))], rarity_of(rarity)
        found[name, rarity, rolled(name, draw(2 * list(RARITIES).index(rarity)))] += 1
    return finds, found, own


def told(items):
    return Counter((item["templateId"], item["rarity"], bonus(item["bonusStats"])) for item in items)


def caches(program):
    """The draws of a trip decide what it finds and which bonuses its items have. The answer names each item, and one that waits keeps them."""
    den()
    seen, own = {False: Counter(), True: Counter()}, 0
    with server(standstill(program), WORKERS=2) as s:
        # The last two hold a legendary item each.
        for number in (*range(80), 263, 458):
            full = number % 4 == 3
            sql(f"""DELETE FROM items WHERE owner_id='{A}';
                    INSERT INTO items(id,owner_id,template_id) SELECT 'stone'||n,'{A}','stone' FROM generate_series(1,{24 if full else 1}) n""")
            put(A, 10000, last=NOW)
            data = trip(s, number, TURNS)
            finds, items, near = foretold(number)
            # A trip that finds nothing says so in an event of the same type as a cache.
            shown = [find for find in finds or [(TURNS, "hidden_cache")] if find[1] != "world event"]
            assert [(event["turn"], event["type"]) for event in data["events"] if event["type"] in ("resource_node", "hidden_cache")] == shown, "other finds"
            held = [(cache["soulboundItem"]["itemTemplateId"], cache["soulboundItem"]["rarity"]) for cache in data["hiddenCaches"]]
            assert len(held) == items.total(), "a cache without its item"
            if not held:
                continue
            if full:
                assert "inventoryAdded" not in data["stateUpdates"], data["stateUpdates"]
                session, = data["pendingLootSessionIds"]
                sql(f"DELETE FROM items WHERE owner_id='{A}'")
                status, data, _ = s.ask("POST", "/api/v1/inventory/loot/claim", A, {"sessionId": session, "selectedIndices": list(range(len(held)))})
                assert status == 200, data
            kept = told(data["stateUpdates"].get("inventoryAdded", []))
            assert kept.total() == len(held), "a spare item without its name"
            for _, rarity, stats in kept.elements():
                assert (stats is None) == (rarity == "common"), (rarity, stats, full)
                seen[full][rarity] += 1
            assert kept == items, "not from these dice" + full * " after the wait"
            own += near
            saved = sql(f"""SELECT template_id,rarity,coalesce(bonus_stats::text,'null') FROM items
                            WHERE owner_id='{A}' AND template_id<>'stone' AND current_durability=40 AND max_durability=40""")
            assert Counter((name, rarity, bonus(json.loads(stats))) for name, rarity, stats in saved) == kept, saved
    assert set(seen[False] | seen[True]) == set(RARITIES) and 0 < own < sum(map(Counter.total, seen.values())), (seen, own)
    print(own, "items of the cache's own family. In the backpack and after a wait", *(dict(counts) for counts in seen.values()))


def shop(program):
    """Fifteen items with the bonuses of their rows. Without a row the shop neither shows nor sells an item."""
    rows.load(rows.tables())
    # The list of the original, with bonuses that no worn item counts.
    pieces = until("expedition", "expedition-shop-list")[1]["responses"][0]["json"]["items"]
    price = sum(piece["tokenCost"] for piece in pieces)
    (hero, first), (guest, second) = sql("SELECT id,account_id FROM players WHERE NOT is_bot ORDER BY id LIMIT 2")
    sql(f"""UPDATE players SET expedition_tokens={price + 7},character_level=10,current_zone_id=(SELECT id FROM zones WHERE zone_type='town' LIMIT 1);
            DELETE FROM items; INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES
                ('winter','Winter','active',now()-interval '1 day',now()+interval '1 year'),
                ('summer','Summer','ended',now()-interval '2 years',now()-interval '1 year');
            UPDATE players SET season_id='winter' WHERE id='{guest}'""")

    def template(place, name, slot, stats, season="NULL"):
        sql(f"""INSERT INTO item_templates(id,name,item_type,slot,base_stats,required_level,max_durability,season_id)
                VALUES ('{place}','{name}','armor','{slot}','{json.dumps(stats)}',3,35,{season})""")

    def templates(season):
        return {name: (place, json.loads(stats), 2 * int(durability)) for name, place, stats, durability in
                sql(f"SELECT name,id,base_stats::text,max_durability FROM item_templates WHERE season_id IS NOT DISTINCT FROM {season} ORDER BY id DESC")}

    with server(program) as s:
        s.tokens[hero] = token(hero, accountId=first)
        s.tokens[guest] = token(guest, accountId=second, seasonId="winter")

        def listed(who):
            status, body, _ = s.ask("GET", SHOP, who)
            assert status == 200 and body["tokens"] == price + 7, (status, body)
            return body["items"]

        def buy(who, item):
            return s.ask("POST", SHOP + "/purchase", who, {"itemId": item})[:2]

        def health():
            status, body, _ = s.ask("GET", "/api/v1/hp", hero)
            assert status == 200, (status, body)
            return body["maxHp"]

        assert listed(hero) == [], "an item without a row"
        status, body = buy(hero, "vanguard_head")
        assert (status, body["error"]["code"]) == (500, "TEMPLATE_NOT_FOUND"), (status, body)
        # A row that is already there stays, and nothing comes twice. Of two such rows the one with the smallest id counts.
        template("two", "Arcanist Wraps", "gloves", {"luck": 8})
        template("own", "Arcanist Wraps", "gloves", {"luck": 9})
        before = int(sql("SELECT count(*) FROM item_templates")[0][0])
        sql(Path("raid_shop.sql").read_text() * 2)
        assert int(sql("SELECT count(*) FROM item_templates")[0][0]) == before + 14
        template("cold", "Vanguard Helm", "head", {"armor": 1}, "'winter'")
        template("hot", "Arcanist Robes", "chest", {"luck": 50}, "'summer'")
        permanent = templates("NULL")
        assert permanent["Arcanist Wraps"] == ("own", {"luck": 9}, 70)
        for who, rows_of in (hero, permanent), (guest, permanent | templates("'winter'")):
            shown = listed(who)
            strange = [piece["name"] for piece in shown if piece["stats"] != rows_of[piece["name"]][1]]
            assert not strange, ("another row", strange)
            assert [piece | {"stats": 0} for piece in shown] == [piece | {"stats": 0} for piece in pieces], shown
            for piece in pieces:
                status, body = buy(who, piece["id"])
                assert status == 200, (status, body)
            assert sql(f"SELECT expedition_tokens FROM players WHERE id='{who}'") == [["7"]]
            bought = sql(f"""SELECT template_id,rarity,is_soulbound,current_durability,max_durability,coalesce(bonus_stats::text,'none')
                             FROM items WHERE owner_id='{who}'""")
            assert {row[-1] for row in bought} == {"none"}, "bonuses beside those of the row"
            assert sorted(bought) == sorted([place, "epic", "t", str(durability), str(durability), "none"] for place, _, durability in
                                    (rows_of[piece["name"]] for piece in pieces)), bought
        usual = health()
        cuirass, = sql(f"SELECT id FROM items WHERE owner_id='{hero}' AND template_id='expedition_vanguard_chest'")[0]
        assert s.ask("POST", "/api/v1/equipment/init", hero, {})[0] == 200
        status, body, _ = s.ask("POST", "/api/v1/equipment/equip", hero, {"itemId": cuirass, "slot": "chest"})
        assert status == 200, (status, body)
        assert health() == usual + 50, (usual, health())
    print("Both heroes bought", len(pieces), "items for", price, "tokens")


# The pieces that came with the jewellery sets: their places and who makes them.
NEWER = {"Ancient Staff": ("main_hand", "weaponsmithing"), "Mithril Bulwark": ("off_hand", "armorsmithing"), "Naga Scale Buckler": ("off_hand", "leatherworking"),
         "Fae Orb": ("off_hand", "tailoring"), "Cursed Grimoire": ("off_hand", "tailoring"), "Spectral Grimoire": ("off_hand", "tailoring"),
         "Golem Band": ("ring", "jewelcrafting"), "Windsong Necklace": ("neck", "jewelcrafting"), "Clover Pendant": ("neck", "jewelcrafting")}


def known(program):
    """`online check` knows the fifteen items by name and slot, a crown by the name that the later original gives it, and the pieces
    that came with the jewellery sets, also in their recipes."""
    def strange():
        return [line.split('"')[1] for line in database_check(program)[1] if line.startswith(("item_templates.", "crafting_recipes.skill"))]

    rows.load(rows.tables())
    assert strange() == [], strange()
    sql(Path("raid_shop.sql").read_text())
    unknown = strange()
    assert not unknown, f"{len(unknown)} unknown items"
    assert sql("""UPDATE item_templates SET name='Goblin Hoarder''s Crown',required_level=15 WHERE id='achievement_goblins_helm' RETURNING 1""") == [["1"]]
    assert strange() == [], strange()
    sql("UPDATE item_templates SET slot='head' WHERE name='Vanguard Cuirass'")
    assert strange() == ["expedition_vanguard_chest"], strange()
    sql("UPDATE item_templates SET slot='chest' WHERE name='Vanguard Cuirass'")
    for name, (slot, craft) in NEWER.items():
        sql(f"""INSERT INTO item_templates(id,name,item_type,slot,required_level) VALUES ('new {name}','{name}','armor','{slot}',20);
                INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,turn_cost,materials,xp_reward)
                    VALUES ('making {name}','{craft}',20,'new {name}',1,'[]',1)""")
    unknown = strange()
    assert not unknown, f"{len(unknown)} unknown pieces"
    sql("UPDATE item_templates SET slot='belt' WHERE id LIKE 'new %'; UPDATE crafting_recipes SET skill_type='refining' WHERE id LIKE 'making %'")
    assert sorted(strange()) == sorted(f"{kind} {name}" for kind in ("new", "making") for name in NEWER), strange()


TESTS = caches, shop, known

if __name__ == "__main__":
    run_tests(TESTS)
