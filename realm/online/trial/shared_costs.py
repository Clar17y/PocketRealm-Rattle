"""What actions cost, what exploring finds and how far a fight moves the ratings, as the shared table says at that moment.

    shared_costs.py SERVER [NAME...]

Only for the closed box, like shared_numbers.py.
"""
from math import floor, isclose
import time
from uuid import uuid4

import battle
from check import dice, player, put, run_tests, seeded, server, sql, standstill, token, turns
from faults import fresh_players
import rounds
from shared_numbers import COSTS, change, launch, member, refusal, table
from world import A, NODE, ZONE, meadow

AMBUSH, SITE, VEIN, CACHE, FIGHT, GATHER, BOSS, RAID, SPAR, SCOUT, CHALLENGE, REVENGE, FACTOR, *_ = COSTS
FINDS = AMBUSH, SITE, VEIN, CACHE
# A bank that gains nothing, whatever the server's clock says.
LATER = "TIMESTAMP '2099-01-01'"
KINDS = "ambush_victory", "encounter_site", "resource_node", "hidden_cache"
EVENT, TURNS = 0.0001, 2500
MICE = player(250)


def costs(who, price, act):
    """One turn less is refused and stays in the bank. With five more turns those five are left."""
    put(who, price - 1, last=LATER)
    status, body, _ = act()
    assert (status, turns(who)) == (400, price - 1), ("too few turns", price, status, turns(who))
    assert body["error"]["code"] == "INSUFFICIENT_TURNS", body["error"]
    put(who, price + 5, last=LATER)
    status, body, _ = act()
    assert (status, turns(who)) == (200, 5), ("enough turns", price, status, turns(who))
    return body


def logged(who):
    return [int(spent) for spent, in sql(f"SELECT turns_spent FROM activity_logs WHERE player_id='{who}' ORDER BY created_at,ctid")]


def fights(program):
    """The answer, the bank, the log and the statistics name one price. Without the table it is the original's."""
    fresh_players()
    battle.prepare()
    who, _ = battle.site(581)
    order = {"zoneId": battle.ZONE, "mobTemplateId": battle.MOUSE}
    paid = []
    with server(standstill(program)) as s:
        def fight(price):
            body = costs(who, price, lambda: s.ask("POST", "/api/v1/combat/start", who, order))
            paid.append(price)
            assert body["turns"]["spent"] == price and logged(who) == paid, (price, body["turns"], logged(who))
            assert sql(f"SELECT total_turns_spent FROM player_stats WHERE player_id='{who}'") == [[str(sum(paid))]], paid

        fight(50)
        with table():
            for price in (50, 70, 1, 1000):
                change(FIGHT, price)
                fight(price)


def rooms(program):
    """A room costs the price for each monster. Who fights by hand pays the price of the start, and in a room from before
    the shared costs the original's. Whoever cannot pay at the end gets nothing and keeps the turns."""
    fresh_players()
    battle.prepare()
    with server(standstill(program)) as s, table():
        for i, price in ((582, 70), (586, 1), (587, 1000)):
            change(FIGHT, price)
            who, path = battle.site(i, size=3, rooms=2)
            site, = s.ask("GET", "/api/v1/combat/sites", who)[1]["encounterSites"]
            assert site["totalTurnCost"] == 6 * price, ("the list", site["totalTurnCost"])
            costs(who, 3 * price, lambda: s.ask("POST", path + "auto-resolve", who, {}))
            assert logged(who) == [3 * price]

        for i, price, bank, older in ((583, 70, 1000, False), (584, 50, 1000, True), (585, 70, 139, False)):
            who, path = battle.site(i, size=2)
            change(FIGHT, 70)
            assert s.ask("POST", path + "start-room", who, {})[0] == 200
            if older:
                sql(f"UPDATE rattle.room_fights SET state=state #- '{{base,turnCost}}' WHERE player_id='{who}'")
            change(FIGHT, 90)
            put(who, bank, last=LATER)
            while (reply := s.ask("POST", path + "round", who, {}))[1].get("outcome") == "ongoing":
                pass
            paid = [2 * price] if bank >= 2 * price else []
            assert (reply[0], logged(who), turns(who)) == (200 if paid else 400, paid, bank - sum(paid)), ("by hand", price, logged(who))


def gathering(program):
    """An offer below the price of one action is refused. An event that lowers the yield raises the price instead."""
    fresh_players()
    meadow()
    with server(standstill(program)) as s, table():
        def mine(offer):
            put(A, 10000, last=LATER)
            status, body, _ = reply = s.ask("POST", "/api/v1/gathering/mine", A, {"playerNodeId": player(220), "turns": offer})
            if status != 200:
                assert turns(A) == 10000
                return refusal(reply)
            assert body["turns"]["spent"] == 10000 - turns(A), body["turns"]
            return body["results"]["actions"], body["yieldBreakdown"]["turnCostPerAction"], body["turns"]["spent"]

        low = lambda price: (400, "INVALID_TURNS", f"Minimum is {price} turns")
        for price, offer, expected in ((40, 139, (3, 40, 120)), (7, 20, (2, 7, 14)), (30, 89, (2, 30, 60)), (1000, 1000, (1, 1000, 1000)), (1, 3, (3, 1, 3))):
            change(GATHER, price)
            assert price == 1 or mine(price - 1) == low(price), ("an offer below", price)
            found = mine(offer)
            assert found == expected, ("gathering", price, found)
        sql(f"""INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,status,created_by)
                VALUES ('blight','resource','{ZONE}','Blight','Trial','yield_down',0.3,TIMESTAMP '2026-06-17 11:00','active','system')""")
        change(GATHER, 40)
        assert mine(39) == low(40) and mine(139) == (2, 58, 116), "during an event"
        assert mine(57)[:2] == (400, "INSUFFICIENT_TURNS")


def ask_arena(s):
    """Each request comes from another address, because one address has ten of them a minute."""
    asked = iter(range(1, 250))
    return lambda path, who, body: s.ask("POST", path, who, body, headers={"x-forwarded-for": f"192.0.2.{next(asked)}"})


def opponents(*heroes):
    sql(f"""INSERT INTO zones(id,name,travel_cost,zone_type) VALUES ('arena','Arena Town',1,'town') ON CONFLICT DO NOTHING;
            UPDATE players SET current_zone_id='arena',character_level=20,current_hp=100,last_hp_regen_at={battle.NOW}
                WHERE id IN ({','.join(f"'{who}'" for who in heroes)})""")


def duels(program):
    """A spar, a look at an opponent, a challenge and the revenge for it have a price each. The match keeps its own."""
    fresh_players()
    a, b = player(141), player(142)
    friends = str(uuid4())
    opponents(a, b)
    sql(f"""UPDATE accounts SET id=p.id FROM players p WHERE p.account_id=accounts.id AND p.id IN ('{a}','{b}');
            INSERT INTO friendships(id,sender_id,receiver_id,status,accepted_at) VALUES ('{friends}','{a}','{b}','accepted',now())""")
    with server(standstill(program)) as s, table():
        post = ask_arena(s)
        for who in (a, b):
            s.tokens[who] = token(who, accountId=who)
        for prices in ((210, 120, 620, 310), (1, 1, 1, 1), (10000, 10000, 10000, 10000)):
            for key, price in zip((SPAR, SCOUT, CHALLENGE, REVENGE), prices):
                change(key, price)
            sql("DELETE FROM pvp_matches; DELETE FROM pvp_cooldowns")
            costs(a, prices[0], lambda: post(f"/api/v1/friends/{friends}/spar", a, {}))
            costs(a, prices[1], lambda: post("/api/v1/pvp/scout", a, {"targetId": b}))
            for who, target, price, revenge in ((a, b, prices[2], False), (b, a, prices[3], True)):
                sql(f"UPDATE players SET current_hp=100 WHERE id IN ('{a}','{b}')")
                body = costs(who, price, lambda: post("/api/v1/pvp/challenge", who, {"targetId": target}))
                assert (body["turnsSpent"], body["isRevenge"]) == (price, revenge), body["turnsSpent"]
            matches = sql("SELECT turns_spent,is_revenge FROM pvp_matches ORDER BY is_revenge")
            assert matches == [[str(prices[2]), "f"], [str(prices[3]), "t"]], ("the matches", matches)


def ratings(program):
    """A fight moves both ratings by its share of the factor. At 0 it still counts as a victory and a defeat. No rating falls
    below 0. The match names what a defender really lost, but the whole loss of an attacker."""
    fresh_players()
    with server(standstill(program)) as s, table():
        post = ask_arena(s)
        for i, k in enumerate((32, 100, 0, 1)):
            strong, weak = player(150 + 2 * i), player(151 + 2 * i)
            opponents(strong, weak)
            sql(f"""INSERT INTO player_skills(id,player_id,skill_type,level) VALUES ('blade{i}','{strong}','melee',90),('stick{i}','{weak}','melee',1);
                    INSERT INTO pvp_ratings(id,player_id,rating,updated_at) VALUES ('high{i}','{strong}',1100,now()),('low{i}','{weak}',1000,now())""")
            change(FACTOR, k)
            first, second = 1100, 1000
            for who, target, score in ((strong, weak, 1), (weak, strong, 0)):
                put(who, 1000, last=LATER)
                own, other = (first, second) if who == strong else (second, first)
                status, body, _ = post("/api/v1/pvp/challenge", who, {"targetId": target})
                assert status == 200 and body["winnerId"] == strong, (status, body.get("error"))
                points = floor(k * (score - 1 / (1 + 10 ** ((other - own) / 400))) + 0.5)
                assert (body["attackerRatingChange"], body["defenderRatingChange"]) == (points, -points), ("points", k, points, body["attackerRatingChange"])
                first, second = (own + points, other - points) if who == strong else (other - points, own + points)
            assert sql(f"SELECT rating,wins,losses FROM pvp_ratings WHERE player_id IN ('{strong}','{weak}') ORDER BY wins DESC") == [
                [str(first), "2", "0"], [str(second), "0", "2"]], k
            assert (first, second) == (1100, 1000) or k, "a rating moved at 0"
        change(FACTOR, 100)
        for who, target, moved in ((weak, strong, (-50, 50)), (strong, weak, (50, -10))):
            sql(f"UPDATE pvp_ratings SET rating=10 WHERE player_id IN ('{strong}','{weak}'); DELETE FROM pvp_cooldowns")
            put(who, 1000, last=LATER)
            _, body, _ = post("/api/v1/pvp/challenge", who, {"targetId": target})
            assert (body["attackerRatingChange"], body["defenderRatingChange"]) == moved, body
            assert sql(f"SELECT rating FROM pvp_ratings WHERE player_id IN ('{strong}','{weak}') ORDER BY 1") == [["0"], ["60"]], "below 0"


def bosses(program):
    """A place in a round costs what the table says when somebody takes it. All who stay for the next round pay the same."""
    path = rounds.signup_path()
    sql(f"""UPDATE boss_encounters SET current_hp=max_hp,next_round_at={LATER};
            UPDATE boss_participants SET current_hp=500,auto_sign_up=true""")
    with server(program) as s, table():
        a, b, c, _ = rounds.login(s)
        sql(f"UPDATE players SET current_zone_id=(SELECT current_zone_id FROM players WHERE id='{a}') WHERE id='{c}'")
        for price in (350, 1, 10000):
            change(BOSS, price)
            sql(f"DELETE FROM boss_participants WHERE player_id='{c}'")
            costs(c, price, lambda: s.ask("POST", path, c, {}))
            place = sql(f"SELECT round_number,turns_committed FROM boss_participants WHERE player_id='{c}'")
            assert place == [["1", str(price)]], ("the place", place)
        change(BOSS, 450)
        put(a, 455, last=LATER)
        put(b, 449, last=LATER)
        sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01'")
        assert s.ask("GET", path.removesuffix("/signup"), a)[1]["encounter"]["roundNumber"] == 1
        stay = sql("SELECT player_id,turns_committed FROM boss_participants WHERE round_number=2")
        assert (stay, turns(a), turns(b)) == ([[a, "450"]], 5, 449), ("the next round", stay, turns(a), turns(b))


def raids(program):
    """Two members of one raid sign up at two prices, and once more at the lowest and the highest one."""
    pair = rounds.expedition_fixture()
    with server(program) as s, table():
        for who, account in pair:
            member(s, who, account)
        path = launch(s, pair[0][0]) + "/signup"
        for (who, _), price in zip(pair * 2, (300, 620, 1, 10000)):
            change(RAID, price)
            sql(f"DELETE FROM guild_expedition_members WHERE player_id='{who}'")
            costs(who, price, lambda: s.ask("POST", path, who, {}))


def woods():
    """Field Mice live in the meadow, and the hero is healthy enough for any number of them. The scheduler has just looked for
    new events, so it takes no draws from a trip."""
    fresh_players()
    meadow()
    sql(f"""
        UPDATE zones SET name='Forest Edge' WHERE id='{ZONE}';
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES ('mouse','Field Mouse','{ZONE}',1,1,0,0,1,1,1);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large) VALUES ('{MICE}','Mice','Nest','Nest','Nest');
        INSERT INTO mob_family_members(mob_family_id,mob_template_id,role) VALUES ('{MICE}','mouse','trash');
        INSERT INTO zone_mob_families(zone_id,mob_family_id,min_size,max_size) VALUES ('{ZONE}','{MICE}','small','small');
        INSERT INTO player_bestiary(player_id,mob_template_id,kills) VALUES ('{A}','mouse',1);
        INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,status,created_by)
            VALUES ('ran','mob','{ZONE}','Past','Past','hp_up',0,{battle.NOW},'expired','system');
        INSERT INTO player_skills(id,player_id,skill_type,level,last_xp_reset_at) VALUES ('blade','{A}','melee',50,{battle.NOW});
        UPDATE players SET attributes='{{"vitality":100}}' WHERE id='{A}';
    """)


def foretold(seed, chances):
    """The finds of a trip from its dice: four draws for each turn, and a fifth one until a world event is found."""
    dealt, waiting, finds = dice(seed), True, []
    for turn in range(1, TURNS + 1):
        finds += [(turn, kind) for kind, chance in zip(KINDS, chances) if next(dealt) < chance]
        if waiting and next(dealt) < EVENT:
            waiting = False
            finds.append((turn, "world event"))
    return finds


def finds(program):
    """The four chances decide what a trip finds, multiplied with what the zone, the player's choice and the Champion add.
    The page that estimates a trip shows the same chances, but knows nothing of the choice."""
    woods()
    usual = [COSTS[key][0] for key in FINDS]
    highest = [COSTS[key][1][-1] for key in FINDS]
    alone = [tuple(chance if i == n else 0 for i, chance in enumerate(highest)) for n in range(4)]
    seen, slowest, trips = set(), 0.0, 0
    with server(standstill(program), WORKERS=2) as s:
        def travel(chances, spawn=1.0, prospector=False, tracking=False, champion=False):
            nonlocal slowest, trips
            trips += 1
            seed = trips * 0x01234567
            headers = {"x-request-id": seeded(seed), "x-forwarded-for": f"192.0.2.{trips}"}
            # An event that the trip before has found would change the chances.
            sql(f"""UPDATE players SET current_hp=600,last_hp_regen_at={battle.NOW} WHERE id='{A}';
                    DELETE FROM encounter_sites; DELETE FROM player_resource_nodes; DELETE FROM world_events WHERE created_by='player_discovery'""")
            put(A, TURNS, last=LATER)
            ambush, site, vein, cache = chances

            def scaled(spawn, site_share, vein_share):
                return ambush * spawn, site * spawn * site_share, vein * vein_share, cache * (1.1 if champion else 1)

            status, body, _ = s.ask("GET", f"/api/v1/exploration/estimate?turns=1000&zoneId={ZONE}", A, headers=headers)
            page, plain = body["estimate"], scaled(spawn, 1, 1)
            shown = [page[find + "Chance"] for find in ("ambush", "encounterSite", "resourceNode", "hiddenCache")]
            assert status == 200 and all(isclose(got, 1 - (1 - p) ** 1000, rel_tol=1e-9) for got, p in zip(shown, plain)), ("the estimate", chances)
            assert (page["expectedAmbushes"], page["expectedEncounterSites"]) == (1000 * plain[0], 1000 * plain[1]), page

            choice = {"prospectingResourceNodeId": NODE} if prospector else {"trackingFamilyId": MICE} if tracking else {}
            begun = time.monotonic()
            status, body, _ = s.ask("POST", "/api/v1/exploration/start", A, {"zoneId": ZONE, "turns": TURNS, **choice}, headers=headers)
            slowest = max(slowest, time.monotonic() - begun)
            assert status == 200 and not body["aborted"], (status, body.get("error"))
            told = [(event["turn"], event["type"]) for event in body["events"] if event["type"] in KINDS]
            expected = foretold(seed, scaled(spawn * (0.75 if tracking else 1), 1 / 3 if prospector else 1, 3 if prospector else 1))
            assert told == [find for find in expected or [(TURNS, "hidden_cache")] if find[1] != "world event"], ("other finds", chances)
            seen.update(kind for _, kind in expected)

        travel(usual)
        with table():
            travel(usual)
            for chances in (*alone, highest, (0, 0, 0, 0), (0.007, 0.003, 0.002, 0.001)):
                for key, value in zip(FINDS, chances):
                    change(key, value)
                travel(chances)
            travel(chances, prospector=True)
            travel(chances, tracking=True)
            sql(f"""UPDATE accounts SET is_premium=true,premium_expires_at={LATER} WHERE id=(SELECT account_id FROM players WHERE id='{A}');
                    INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,status,created_by)
                    VALUES ('swarm','mob','{ZONE}','Swarm','Trial','spawn_rate_up',0.5,TIMESTAMP '2026-06-17 11:00','active','system')""")
            travel(chances, spawn=1.5, champion=True)
            travel(chances, spawn=1.5, champion=True, tracking=True)
    assert seen >= set(KINDS), seen
    print(f"  the slowest of {trips} trips took {slowest:.2f} s")


TESTS = fights, rooms, gathering, duels, ratings, bosses, raids, finds


if __name__ == "__main__":
    run_tests(TESTS)
