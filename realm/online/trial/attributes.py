"""What the nine attributes and the jewellery sets give, as the shared table says at that moment: "What attributes give" and
"Jewellery sets" in NUMBERS.md.

    attributes.py SERVER [NAME...]

Only for the closed box, like shared_numbers.py.
"""
import json
from math import floor, isclose
from uuid import uuid4

from awards import seed_shop_items
from battle import NOW
from check import dice, player, put, run_tests, seeded, server, sql, standstill
import discord_links
from faults import fresh_players
import raid_sets
import rounds
from shared_costs import FINDS, KINDS, LATER, TURNS, foretold, woods
from shared_numbers import CHANCE, COSTS, JEWELS, SCROLL, WORTH, arm, change, launch, member, mobs, phases, refusal, table
from world import A, B, ZONE, meadow, trip, tutorial

HEALTH, GROWTH, REST, CRITICAL, CRAFT, GLANCING, MISSES, FURY, WELLS, FLOW, DOUBLE, INITIATIVE, FINDING, MOST = WORTH
SIX = "vitality", "strength", "dexterity", "intelligence", "luck", "evasion"
# The three that the original does not know, and the number that opens each.
OPENED = {"spirit": WELLS, "speed": DOUBLE, "perception": FINDING}


def give(who, level=20, **points):
    """A hero of this level with these points, and health for any fight."""
    sql(f"""UPDATE players SET character_level={level},attributes='{json.dumps(points)}',is_recovering=false,recovery_cost=NULL,current_hp=5000,
            current_stamina=5000,current_mana=5000,last_hp_regen_at={NOW},last_stamina_regen_at={NOW},last_mana_regen_at={NOW} WHERE id='{who}'""")


def names(program):
    """A later attribute takes points only while its number makes it worth something. Who has points in it sees them always,
    and the scroll gives them back."""
    fresh_players()
    seed_shop_items()
    hero, guest = player(601), player(602)
    give(guest, vitality=2, speed=7)
    sql(f"""UPDATE players SET attribute_points=50 WHERE id='{hero}';
            INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,quest_tokens) VALUES ('quests','{hero}',{NOW},{NOW},40)""")
    closed = 400, "ATTRIBUTE_NOT_AVAILABLE", "This attribute is not available yet"
    with server(standstill(program)) as s, table():
        def seen(who):
            status, body, _ = s.ask("GET", "/api/v1/player/attributes", who)
            assert status == 200, body
            return body["attributes"]

        def tries():
            return [refusal(s.ask("POST", "/api/v1/player/attributes", hero, {"attribute": name, "points": 2})) for name in OPENED]

        nobody, spent = dict.fromkeys(SIX, 0), {}
        assert tries() == [closed] * 3, "a closed attribute took points"
        assert list(seen(hero)) == list(SIX) and seen(guest) == nobody | {"vitality": 2, "speed": 7}, ("the names", seen(hero), seen(guest))
        for name, key in OPENED.items():
            change(key, 0.01 if key != WELLS else 1)
            assert tries() == [200 if other == name else closed for other in OPENED], name
            assert seen(guest) == nobody | {"vitality": 2, "speed": 7, name: 7 if name == "speed" else 0}, name
            spent[name] = 2
            change(key, 0)
            assert tries() == [closed] * 3 and seen(hero) == nobody | spent, name
        assert sql(f"SELECT attribute_points,attributes->>'perception' FROM players WHERE id='{hero}'") == [["44", "2"]]
        status, body, _ = s.ask("POST", SCROLL, hero, {})
        assert status == 200 and body["effect"]["refundedPoints"] == 6 and seen(hero) == nobody, (status, body)


def health(program):
    """Level and Vitality make the health, and with a share of it in each turn of rest a full recovery takes everybody as long.
    Without that share Vitality heals, as in the original."""
    fresh_players()
    who = player(603)
    give(who, vitality=40)
    put(who, 1000, last=LATER)
    with server(standstill(program)) as s, table():
        for vitality, level, share in ((5, 0, 0), (3, 1, 0.024), (0, 20, 0.5), (20, 0, 0), (20, 20, 1)):
            for key, value in ((HEALTH, vitality), (GROWTH, level), (REST, share)):
                change(key, value)
            most = 100 + 40 * vitality + 20 * level
            turn, second = (most * share, most * share * 0.2) if share else (2 + 40 * 0.2, 0.4 + 40 * 0.04)
            sql(f"""UPDATE players SET is_recovering=true,recovery_cost=10,current_hp=0,last_hp_regen_at={NOW}-INTERVAL '1 hour' WHERE id='{who}'""")
            status, body, _ = s.ask("POST", "/api/v1/hp/recover", who, {})
            assert (status, body["currentHp"], body["maxHp"]) == (200, most // 4, most), ("the recovery", body)
            sql(f"UPDATE players SET current_hp=10,last_hp_regen_at={NOW}-INTERVAL '9 seconds' WHERE id='{who}'")
            status, body, _ = s.ask("GET", "/api/v1/hp", who)
            now = min(most, floor(10 + 9 * second))
            assert (body["maxHp"], body["currentHp"]) == (most, now) and isclose(body["regenPerSecond"], second), ("the health", most, now, body)
            page = s.ask("GET", "/api/v1/hp/rest/estimate?turns=3", who)[1]
            assert isclose(page["healPerTurn"], turn) and page["maxHp"] == most, ("the estimate", turn, page)
            if now < most:
                status, body, _ = s.ask("POST", "/api/v1/hp/rest", who, {"turns": 3})
                assert (status, body["currentHp"]) == (200, min(most, floor(now + 3 * turn))), ("the rest", turn, body)


def wells(program):
    """Each point of Spirit adds as much stamina as mana, and as much comes back in a round and in a turn of rest. What a second
    brings back does not change."""
    fresh_players()
    who = player(604)
    give(who, spirit=30)
    with server(standstill(program)) as s, table():
        def seen():
            status, body, _ = s.ask("GET", "/api/v1/resources", who)
            assert status == 200, body
            return [[body[pool][part] for part in ("max", "regenPerRound", "restHealPerTurn", "regenPerSecond")] for pool in ("stamina", "mana")]

        usual = seen()
        for pool, flow in ((0, 0), (5, 0.3), (20, 2), (0, 2), (20, 0)):
            change(WELLS, pool)
            change(FLOW, flow)
            for (most, round_, turn, second), now in zip(usual, seen()):
                expected = most + 30 * pool, round_ + 30 * flow, turn + 30 * flow, second
                assert all(isclose(a, b) for a, b in zip(now, expected)), ("the wells", pool, flow, now, expected)


def finds(program):
    """Perception finds more sites, nodes and caches, up to a limit, but no more ambushes. The estimate knows the hero's eyes too."""
    woods()
    give(A, vitality=100, perception=30)
    chances = [COSTS[key][1][-1] for key in FINDS]
    found = set()
    with server(standstill(program), WORKERS=2) as s, table():
        for key, value in zip(FINDS, chances):
            change(key, value)
        for trip, (each, most, more) in enumerate(((0, 0.6, 1), (0.01, 0.6, 1.3), (0.03, 0.6, 1.6), (1, 1, 2), (0.03, 0, 1)), 1):
            change(FINDING, each)
            change(MOST, most)
            seed = trip * 0x01234567
            headers = {"x-request-id": seeded(seed), "x-forwarded-for": f"192.0.2.{trip}"}
            sql("DELETE FROM encounter_sites; DELETE FROM player_resource_nodes; DELETE FROM world_events WHERE created_by='player_discovery'")
            put(A, TURNS, last=LATER)
            mine = [chance * (more if kind != "ambush_victory" else 1) for kind, chance in zip(KINDS, chances)]
            page = s.ask("GET", f"/api/v1/exploration/estimate?turns=100&zoneId={ZONE}", A, headers=headers)[1]["estimate"]
            shown = [page[find + "Chance"] for find in ("ambush", "encounterSite", "resourceNode", "hiddenCache")]
            assert all(isclose(got, 1 - (1 - chance) ** 100) for got, chance in zip(shown, mine)), ("the estimate", more)
            status, body, _ = s.ask("POST", "/api/v1/exploration/start", A, {"zoneId": ZONE, "turns": TURNS}, headers=headers)
            assert status == 200 and not body["aborted"], (status, body.get("error"))
            told = [(event["turn"], event["type"]) for event in body["events"] if event["type"] in KINDS]
            assert told == [find for find in foretold(seed, mine) if find[1] != "world event"], ("the finds", more)
            found.update(kind for _, kind in told)
    assert found == set(KINDS), found


def work(program):
    """A point of Luck counts in the workshop and at the rock as much as a point on gear, times its number."""
    fresh_players()
    meadow()
    recipe, smith = player(650), player(605)
    give(A, luck=40)
    give(smith, luck=160)
    sql(f"""INSERT INTO zones(id,name,travel_cost,zone_type,max_crafting_level) VALUES ('workshop','Haven',1,'town',20);
            UPDATE players SET current_zone_id='workshop' WHERE id='{smith}';
            INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) VALUES ('smith','{smith}','weaponsmithing',{NOW});
            INSERT INTO item_templates(id,name,item_type,slot,weight_class,base_stats) VALUES
                ('blade','Blade','weapon','main_hand','heavy','{{"attack":30}}'),('ruby','Rough Ruby','resource',NULL,NULL,'{{}}');
            UPDATE item_templates SET stackable=true WHERE id='ruby';
            INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,turn_cost,materials,xp_reward)
                VALUES ('{recipe}','weaponsmithing',1,'blade',1,'[]',1)""")
    # The first draw decides the rarity. Without Luck it stays below a chance of 5%, and each point adds 0.2%.
    seed = next(n for n in range(0, 2**32, 99_991) if 0.209 < next(dice(n)) < 0.211)
    with server(standstill(program)) as s, table():
        for share, rarity, chance in ((0, "common", 0.03), (0.49, "common", 0.03 + 19 * 0.003), (0.51, "uncommon", 0.03 + 20 * 0.003),
                                      (1, "uncommon", 0.03 + 40 * 0.003)):
            change(CRAFT, share)
            sql(f"DELETE FROM items WHERE owner_id='{smith}'")
            status, body, _ = s.ask("POST", "/api/v1/crafting/craft", smith, {"recipeId": recipe}, headers={"x-request-id": seeded(seed)})
            assert status == 200, (status, body)
            made, = sql(f"SELECT rarity FROM items WHERE owner_id='{smith}'")
            assert made == [rarity], ("the workshop", share, made)
            put(A, 10000, last=LATER)
            sql(f"""UPDATE player_resource_nodes SET remaining_capacity=1000 WHERE player_id='{A}';
                    UPDATE player_skills SET level=1,xp=0 WHERE player_id='{A}'""")
            status, body, _ = s.ask("POST", "/api/v1/gathering/mine", A, {"playerNodeId": player(220), "turns": 3000}, headers={"x-request-id": seeded(seed)})
            assert status == 200 and isclose(body["gemCrit"]["critChance"], chance), ("the rock", share, body.get("gemCrit", body))


# A ring, a necklace and a charm of each jewellery set, in the order of its numbers.
WORN = (("Death Knight's Ring", "Wolf Fang Necklace", "Spectral Lantern"), ("Golem Band", "Primordial Shard Necklace", "Crystal Core Charm"),
        ("Naga Queen's Ring", "Windsong Necklace", "Fae Crown"), ("Pixie Dust Ring", "Clover Pendant", "Goblin Trinket Charm"))


def jewellery(program):
    """Two pieces of a jewellery set give its small bonus and three the big one: power, health, dodge or Luck. A broken piece doesn't count,
    and pieces of three sets give nothing. A bonus is like a stat of the gear: in a fight, for an opponent, at the rock, at the forge and
    in the workshop."""
    fresh_players()
    meadow()
    tutorial(A)
    friends, recipe, *blades = map(player, range(660, 664))
    quoted = lambda name: "'" + name.replace("'", "''") + "'"
    sql(f"""INSERT INTO zones(id,name,travel_cost,zone_type,max_crafting_level) VALUES ('town','Haven',1,'town',20);
            INSERT INTO item_templates(id,name,item_type,slot,required_level,max_durability,base_stats) VALUES
                ('blade','Blade','weapon','main_hand',1,100,'{{}}'),('ruby','Rough Ruby','resource',NULL,1,1,'{{}}'),
                {",".join(f"({quoted(name)},{quoted(name)},'armor','{slot}',1,100,'{{}}')" for names in WORN for name, slot in zip(names, ("ring", "neck", "charm")))};
            UPDATE item_templates SET stackable=true WHERE id='ruby';
            INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,turn_cost,materials,xp_reward)
                VALUES ('{recipe}','weaponsmithing',1,'blade',1,'[]',1);
            INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) VALUES ('smith','{A}','weaponsmithing',{NOW});
            UPDATE accounts SET id=p.id,active_player_id=p.id FROM players p WHERE p.account_id=accounts.id AND p.id IN ('{A}','{B}');
            INSERT INTO friendships(id,sender_id,receiver_id,status,accepted_at) VALUES ('{friends}','{A}','{B}','accepted',now())""")
    # The first draw makes a better blade from a Luck of 4 on.
    seed = next(n for n in range(0, 2**32, 99_991) if 0.056 < next(dice(n)) < 0.058)
    with server(standstill(program)) as s, table():
        ask = asker(s, seed)
        for who in (A, B):
            member(s, who, who)

        def post(path, zone, body, who=A):
            put(A, 10000, last=LATER)
            put(B, 10000, last=LATER)
            sql(f"""UPDATE players SET current_zone_id='{zone}' WHERE id IN ('{A}','{B}');
                    UPDATE player_skills SET level=1,xp=0 WHERE player_id='{A}';
                    UPDATE player_resource_nodes SET remaining_capacity=1000 WHERE player_id='{A}'""")
            status, answer, _ = ask(path, who, body)
            assert status == 200, (path, status, answer)
            return answer

        def read(*names, broken=()):
            """Health, dodge, the power in the Arena, the chance of a gem and the chance at the forge. Then the blows in two fights, and what
            the workshop made."""
            things = [(blade, "blade", 100) for blade in blades] + [(name, name, 0 if name in broken else 50) for name in names]
            sql(f"""DELETE FROM player_equipment WHERE player_id='{A}';
                    DELETE FROM items WHERE owner_id='{A}';
                    DELETE FROM activity_logs WHERE player_id='{A}';
                    INSERT INTO items(id,template_id,owner_id,rarity,max_durability,current_durability) VALUES
                        {",".join(f"({quoted(thing)},{quoted(kind)},'{A}','common',100,{left})" for thing, kind, left in things)};
                    INSERT INTO player_equipment(player_id,slot,item_id)
                        SELECT i.owner_id,t.slot,i.id FROM items i JOIN item_templates t ON t.id=i.template_id WHERE i.owner_id='{A}' AND t.id<>'blade';
                    UPDATE players SET current_zone_id='{ZONE}',tutorial_step=6 WHERE id='{A}'""")
            give(A)
            give(B)
            put(A, 10000, last=LATER)
            mouse, = [event["details"]["playerMaxHp"] for event in trip(s, 1, 100)["events"] if event["type"] == "ambush_victory"]
            (log,), = sql(f"SELECT result->'log' FROM activity_logs WHERE player_id='{A}' AND result->>'source'='exploration_ambush'")
            spar = post(f"friends/{friends}/spar", "town", {}, B)["combat"]
            health = s.ask("GET", "/api/v1/hp", A)[1]["maxHp"]
            assert mouse == spar["combatantBMaxHp"] == health, ("the health in a fight", names, mouse, spar["combatantBMaxHp"], health)
            fights = (json.loads(log), "combatantA"), (spar["log"], "combatantB")
            blows = [line["rawDamage"] for fight, me in fights for line in fight if line["actor"] == me and "rawDamage" in line]
            dodge, = {line["targetDodge"] for line in spar["log"] if line["actor"] == "combatantA" and "targetDodge" in line}
            return (health, dodge, post("pvp/scout", "town", {"targetId": B})["myPowerRating"],
                    post("gathering/mine", ZONE, {"playerNodeId": player(220), "turns": 3000})["gemCrit"]["critChance"],
                    post("crafting/forge/upgrade", "town", {"itemId": blades[0], "sacrificialItemId": blades[1]})["forge"]["successChance"]), blows, \
                post("crafting/craft", "town", {"recipeId": recipe})["craftedItemDetails"][0]["rarity"]

        def given(*names, **more):
            """The power, the health, the dodge and the Luck that the gear gives."""
            now, blows, made = read(*names, **more)
            health, dodge, rating, gems, forge = (a - b for a, b in zip(now, bare))
            power, luck, lucky = rating - health - dodge, round(gems / 0.003), round(forge / 0.001)
            assert luck == lucky and made == ("uncommon" if luck else "common"), ("Luck", names, luck, lucky, made)
            assert 1 + (1 + power) // 5 <= max(blows) <= 5 + (1 + power) // 2, ("the blows", names, power, blows)
            return power, health, dodge, luck

        bare, *_ = read()
        assert all(given(*names) == (0, 0, 0, 0) for names in WORN), "a set without its numbers"
        bonuses = (30, 70), (11, 29), (2, 5), (4, 9)
        for key, value in zip(JEWELS, sum(bonuses, ())):
            change(key, value)
        for place, (names, (small, big)) in enumerate(zip(WORN, bonuses)):
            for worn, bonus in ((names[:1], 0), (names[:2], small), (names[1:], small), (names, big)):
                now = given(*worn)
                assert now == tuple(bonus if i == place else 0 for i in range(4)), ("a set", worn, now)
            now = given(*names, broken=names[2:])
            assert now == tuple(small if i == place else 0 for i in range(4)), ("a broken piece", names, now)
        mixed = [WORN[place][slot] for slot, place in enumerate((3, 0, 1))]
        assert given(*mixed) == (0, 0, 0, 0), ("three sets", mixed)


# With a number of 0.05 for each, every hit of this hero is critical and lands twice.
QUICK = {"vitality": 100, "luck": 20, "speed": 20}


def asker(s, seed=None):
    """Each request comes from another address, because one has few of them a minute, and has the same dice in every run.
    With a seed all requests have the same ones."""
    number = iter(range(1, 65536))

    def ask(path, who, body):
        n = next(number)
        return s.ask("POST", "/api/v1/" + path, who, body,
                     headers={"x-forwarded-for": f"192.0.{n >> 8}.{n & 255}", "x-request-id": seeded(n if seed is None else seed)})
    return ask


def single(log, who="combatantA"):
    """How often somebody hit in a fight of two, how often of these a second time, and how often critically."""
    mine = [line for line in log if line["actor"] == who and "damage" in line]
    second = sum("doubleHit" in line for line in mine)
    return len(mine) - second, second, sum(line["isCritical"] for line in mine)


def party(phases, who):
    """The same in a round of a room or a raid. A hit that goes on to the next monster never lands twice, so it doesn't count."""
    mine = [line for line in phases["playerAttacks"] if line["playerId"] == who and line["hit"] and "splashCascade" not in line]
    second = sum(line["actionLabel"].endswith(" (double hit)") for line in mine)
    return len(mine) - second, second, sum(line["crit"] for line in mine)


def wilds():
    """The recorded world with two friends who wear nothing, and the wolf that they hunt: its zone, its name and its pack."""
    (hero, _), (rival, _) = rounds.expedition_fixture()
    sql(f"""UPDATE player_equipment SET item_id=NULL;
            UPDATE accounts SET id=p.id,active_player_id=p.id FROM players p WHERE p.account_id=accounts.id AND p.id IN ('{hero}','{rival}')""")
    wolf, = sql("""SELECT m.zone_id,m.id,f.mob_family_id FROM mob_templates m JOIN mob_family_members f ON f.mob_template_id=m.id
                   WHERE m.name='Pack Alpha' AND NOT m.is_expedition_mob""")
    return hero, rival, wolf


def den(hero, wolf, *roles):
    """A new site of this hero with one room, and its address."""
    place, (zone, beast, pack) = str(uuid4()), wolf
    mobs = [{"slot": n, "room": 1, "mobTemplateId": beast, "role": role, "status": "alive", "prefix": None} for n, role in enumerate(roles, 1)]
    sql(f"""DELETE FROM encounter_sites WHERE player_id='{hero}';
            INSERT INTO encounter_sites(id,player_id,zone_id,mob_family_id,name,size,mobs,discovered_at)
            VALUES ('{place}','{hero}','{zone}','{pack}','Den','small','{json.dumps({"mobs": mobs})}',{NOW})""")
    return f"combat/sites/{place}/"


def by_hand(ask, path, hero, begun=lambda: None):
    """What happens in each round of a room until somebody has fallen."""
    status, body, _ = ask(path + "start-room", hero, {})
    assert status == 200, body
    begun()
    while True:
        status, body, _ = ask(path + "round", hero, {})
        assert status == 200, body
        yield body["roundLog"]["phases"]
        if body["outcome"] != "ongoing":
            return


def blows(program):
    """Luck makes hits critical and Speed makes them land twice, wherever somebody fights. With the numbers at 0 neither does."""
    hero, rival, wolf = wilds()
    wild, beast, _ = wolf
    forest, town = (sql(f"SELECT id FROM zones WHERE name='{name}'")[0][0] for name in ("Deep Forest", "Thornwall"))
    friends, duel = str(uuid4()), str(uuid4())
    # This clock stands still, so the wait after a training fight of an earlier run would never end.
    sql(f"""DELETE FROM rattle.cooldowns WHERE subject LIKE 'training:%';
            INSERT INTO friendships(id,sender_id,receiver_id,status,accepted_at) VALUES ('{friends}','{hero}','{rival}','accepted',now());
            INSERT INTO player_zone_discoveries(id,player_id,zone_id) VALUES ('seen','{hero}','{forest}') ON CONFLICT DO NOTHING;
            INSERT INTO player_bestiary(player_id,mob_template_id,kills,first_encountered_at)
                SELECT who,'{beast}',1,{NOW} FROM unnest(ARRAY['{hero}','{rival}']) who ON CONFLICT DO NOTHING""")

    with server(standstill(program), WORKERS=2, DISCORD_INTERNAL_API_KEY=discord_links.KEY) as s, table():
        ask = asker(s)
        for who in (hero, rival):
            member(s, who, who)

        def ready(zone=wild):
            for who in (hero, rival):
                give(who, **QUICK)
                put(who, 10000, last=LATER)
            sql(f"""UPDATE players SET current_zone_id='{zone}',last_travelled_from_zone_id=NULL,tutorial_step=0 WHERE id IN ('{hero}','{rival}');
                    DELETE FROM pvp_cooldowns""")

        def post(path, body, zone=wild, by=hero):
            ready(zone)
            status, body, _ = ask(path, by, body)
            assert status == 200, (path, status, body)
            return body

        def both(log):
            return [single(log), single(log, "combatantB")]

        def room():
            return [party(one["log"]["phases"], hero) for one in post(den(hero, wolf, "trash", "elite") + "auto-resolve", {})["rounds"]]

        def room_by_hand():
            ready()
            return [party(phases, hero) for phases in by_hand(ask, den(hero, wolf, "trash", "elite"), hero)]

        def trip():
            sql(f"DELETE FROM activity_logs WHERE player_id='{hero}'")
            post("exploration/start", {"zoneId": wild, "turns": 1000})
            return [single(json.loads(log)) for log, in sql(f"""SELECT result->'log' FROM activity_logs
                WHERE player_id='{hero}' AND result->>'source'='exploration_ambush'""")]

        def journey():
            return [single(event["details"]["log"]) for event in post("zones/travel", {"zoneId": forest})["events"]]

        def discord():
            sql(f"""DELETE FROM discord_duels;
                    INSERT INTO discord_duels(id,guild_id,channel_id,challenger_discord_user_id,target_discord_user_id,challenger_player_id,target_player_id,expires_at)
                    VALUES ('{duel}','1','1','{discord_links.USER}','{discord_links.OTHER}','{hero}','{rival}',{LATER})""")
            status, _ = discord_links.bot(s, f"duels/{duel}/resolve", {"acceptedByDiscordUserId": discord_links.OTHER})
            assert status == 200
            return both(json.loads(sql("SELECT combat_log FROM discord_duels")[0][0]))

        places = {
            "a fight": lambda: [single(post("combat/start", {"zoneId": wild, "mobTemplateId": beast})["combat"]["log"])],
            # Who has trained waits a minute, so the other one does it the second time.
            "training": lambda: [single(post("training/fight", {"mobTemplateId": beast}, town, rival if number else hero)["combat"]["log"])],
            "a room": room, "a room by hand": room_by_hand, "a trip": trip, "a journey": journey,
            "a friend": lambda: both(post(f"friends/{friends}/spar", {}, town)["combat"]["log"]),
            "the Arena": lambda: both(post("pvp/challenge", {"targetId": rival}, town)["combat"]["log"]),
            "Discord": discord,
        }
        change(CHANCE, 0.15)
        for number in (0, 0.05):
            change(CRITICAL, number)
            change(DOUBLE, number)
            for place, fights in places.items():
                seen = fights()
                first, second, critical = map(sum, zip(*seen))
                if number:
                    # Whoever falls by the first hit gets no second one.
                    fallen = first - second
                    assert critical == first + second and 0 <= fallen <= (2 if "room" in place else len(seen)), (place, first, second, critical)
                else:
                    # One hit in twenty is critical for everybody.
                    assert second == 0 and critical < first / 3, (place, first, second, critical)


def glancing(program):
    """The crushing blow of an elite always hits. What is left of it for a nimble hero, and whether hits land twice, follows the
    numbers from the start of a room that somebody fights by hand. One from before these rules goes on without them."""
    hero, _, wolf = wilds()
    with server(standstill(program), WORKERS=2) as s, table():
        ask = asker(s)
        member(s, hero, hero)

        def numbers(share, double):
            change(GLANCING, share)
            change(DOUBLE, double)

        def fight(begun=lambda: None):
            """The damage of the blows that hit in full, the damage of those that glanced, and the second hits of the hero."""
            give(hero, vitality=40, speed=20, evasion=100)
            put(hero, 10000, last=LATER)
            sql(f"UPDATE players SET current_zone_id='{wolf[0]}',tutorial_step=0 WHERE id='{hero}'")
            told = list(by_hand(ask, den(hero, wolf, "elite"), hero, begun))
            crushed = [target for phases in told for deed in phases["mobActions"] if deed["actionId"] == "elite_crushing_blow" for target in deed["targets"]]
            return *([target["damageTaken"] for target in crushed if target.get("glanced", False) == glanced] for glanced in (False, True)), \
                sum(party(phases, hero)[1] for phases in told)

        def plain(name, *begun):
            whole, weak, second = fight(*begun)
            assert whole and not weak and not second, (name, whole, weak, second)

        plain("without the numbers")
        numbers(0, 0.05)
        whole, weak, second = fight(lambda: numbers(1, 0))
        assert second and set(weak) == {1}, ("the numbers of its start", whole, weak, second)
        plain("the next room")
        numbers(0, 0.05)
        plain("a room from before", lambda: sql("UPDATE rattle.room_fights SET state=state #- '{base,edge}'"))


def raids(program):
    """Sign-up fills the pools that the points give at that moment, and helpers have their own. A room keeps the hits that it began with.
    What a dodge leaves of a blow that always hits follows the number of each round."""
    with raid_sets.heroes(program) as (s, leader, other):
        for who in (leader, other):
            put(who, 10000, last=LATER)
        give(leader, vitality=50, spirit=10, luck=20, speed=20, evasion=60)
        [[account]] = sql(f"SELECT account_id FROM players WHERE id='{leader}'")
        sql(f"UPDATE accounts SET role='admin' WHERE id='{account}'")
        member(s, leader, account, "admin")

        def pools(who):
            return [[int(n) for n in row] for row in sql(f"""SELECT DISTINCT m.max_hp,m.max_stamina,m.max_mana FROM guild_expedition_members m
                JOIN players p ON p.id=m.player_id WHERE {who}""")]

        def enter():
            """Into a raid whose first room has Fungal Spores. They spray everybody, and that always hits."""
            path = launch(s, leader)
            # About one raid in six has them. The door lets 120 requests a minute through, so nobody signs up for the others.
            while all(mob["name"] != "Fungal Spore" for mob in mobs(0)):
                path = launch(s, leader)
            for who in (leader, other):
                status, body, _ = s.ask("POST", path + "/signup", who, {})
                assert status == 200, (status, body)
            return path

        enter()
        (most, stamina, mana), = pools(f"p.id='{leader}'")
        assert most == 350, ("sign-up", most)
        for key, value in ((HEALTH, 4), (GROWTH, 2), (WELLS, 6), (CRITICAL, 0.05), (DOUBLE, 0.05)):
            change(key, value)
        path = enter()
        assert pools(f"p.id='{leader}'") == [[340, stamina + 60, mana + 60]], ("sign-up", pools(f"p.id='{leader}'"))
        assert s.ask("POST", "/api/v1/admin/expedition/fill", leader, {})[0] == 200
        # They have level 15, 20 points of Vitality and no Spirit.
        assert pools("p.is_bot") == [[210, 130, 80]], ("the helpers", pools("p.is_bot"))

        raid_sets.begin(s, path, leader)
        for number in (0.05, 0):
            change(CRITICAL, number)
            change(DOUBLE, number)
            first, second, critical = raid_sets.hits(s, path, leader)
            assert first == second and critical == first + second > 0, ("the first room", number, first, second, critical)

        def sprayed(share):
            change(GLANCING, share)
            taken = set()
            for _ in range(8):
                arm(0, maxHp=100_000, dodge=0, accuracy=1, damageMin=40, damageMax=40)
                taken |= {(target.get("glanced", False), target["damageTaken"]) for deed in phases(s, path, leader)["mobActions"]
                          if deed["actionId"] == "boss_poison_spray" for target in deed["targets"] if target["playerId"] == leader}
            return taken

        (glanced, whole), = sprayed(1)
        assert not glanced and whole > 3, ("the spray", whole)
        for share, left in ((0.5, whole // 2), (0, 1)):
            taken = sprayed(share)
            assert (True, left) in taken <= {(False, whole), (True, left)}, ("the spray", share, whole, taken)

        raid_sets.finish(s, path, leader)
        arm(1, **raid_sets.HARMLESS)
        first, second, critical = raid_sets.hits(s, path, leader)
        assert second == 0 and critical < first, ("the next room", first, second, critical)


def bosses(program):
    """Against a world boss Luck and Speed count as anywhere else. Its own attacks miss whoever is nimble and hurt as much as their
    number says. A storm can't be dodged, only weakened. Sign-up fills the pools of that moment."""
    path = rounds.signup_path()
    with server(standstill(program)) as s, table():
        hero = rounds.login(s)[0]
        number = iter(range(1, 65536))

        def play(seed, turn=1, boss="Alpha Wolf"):
            """One round of this hero alone, always from the same start: the pools, the damage done, the critical hits and the damage taken."""
            sql(f"""DELETE FROM boss_participants;
                    UPDATE boss_encounters SET mob_template_id=(SELECT id FROM mob_templates WHERE name='{boss}' AND is_boss),status='in_progress',
                        current_hp=100000,max_hp=100000,boss_effects='[]',round_number={turn - 1},next_round_at=TIMESTAMP '2099-01-01'""")
            put(hero, 10000, last=LATER)
            n = next(number)
            address = {"x-forwarded-for": f"192.0.{n >> 8}.{n & 255}"}
            status, body, _ = s.ask("POST", path, hero, {}, headers=address)
            assert status == 200 and body["participant"]["roundNumber"] == turn, (status, body)
            sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01'")
            status, after, _ = s.ask("GET", path.removesuffix("/signup"), hero, headers=address | {"x-request-id": seeded(seed * 99_991)})
            assert status == 200, after
            mine, = after["participants"]
            return body["participant"]["currentStamina"], body["participant"]["currentMana"], mine["totalDamage"], mine["crits"], mine["damageAbsorbed"]

        def some(*where):
            """The same six rounds each time, so that only the numbers make a difference."""
            return [play(seed, *where) for seed in range(1, 7)]

        give(hero, vitality=80, luck=20, speed=20, spirit=10)
        usual = some()
        assert any(dealt for _, _, dealt, _, _ in usual) and not any(critical for *_, critical, _ in usual), usual
        for name, key, value, right in (
                ("the pools", WELLS, 6, lambda a, b: b == (a[0] + 60, a[1] + 60, *a[2:])),
                ("critical hits", CRITICAL, 0.05, lambda a, b: b[3] == (a[2] > 0) and (b[2] > a[2] or a[2] == 0)),
                ("second hits", DOUBLE, 0.05, lambda a, b: b[3] == 0 and (b[2] > a[2] or a[2] == 0)),
                ("its strength", FURY, 10, lambda a, b: b[:4] == a[:4] and abs(b[4] - 10 * a[4]) <= 10),
                ("no strength", FURY, 0, lambda a, b: b == (*a[:4], 1))):
            change(key, value)
            now = some()
            assert all(map(right, usual, now)), (name, usual, now)
            change(key, WORTH[key][0])

        give(hero, vitality=20, evasion=140)
        hurt = lambda *where: [taken for *_, taken in some(*where)]
        storm = 3, "Ancient Spirit"
        assert all(hurt()), "a boss missed"
        change(MISSES, 1)
        assert not all(hurt()), "no blow missed"
        whole = hurt(*storm)
        for share in (0.5, 0):
            change(GLANCING, share)
            left = [max(1, floor(blow * share)) for blow in whole]
            now = hurt(*storm)
            assert now != whole and all(blow in both for blow, both in zip(now, zip(whole, left))), ("the storm", share, whole, now)


TESTS = names, health, wells, finds, work, jewellery, blows, glancing, raids, bosses


if __name__ == "__main__":
    run_tests(TESTS)
