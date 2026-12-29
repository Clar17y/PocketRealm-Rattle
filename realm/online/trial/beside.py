"""Bosses, raids, room fights, world events and cached values beside the other servers of one world.

    beside.py SERVER [NAME...]

Only for the closed box. The other servers are this script: their locks stand in a small Redis, their rows in the database.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import time

import battle
import rows
import world
from check import Proxy, eventually, held, put, run_tests, server, soon, sql, standstill, turns, waits, warm_visit
from faults import fresh_players
from link import Redis, shared
from rounds import before_step, expedition_fixture, login, long_room, signup_path
from settle import guild, numbers

CACHES = "equipment:stats", "guild:member", "guild:modifiers", "player:zone"


class Shared(Redis):
    def answer(self, words, number, line):
        if words[0] == "EXISTS":
            return b":%d\r\n" % sum(key in self.keys for key in words[1:])
        return super().answer(words, number, line)


@contextmanager
def beside(program, *url, keys=(), **settings):
    """Our server, and the Redis that it shares with others."""
    box = Shared()
    box.keys.update(dict.fromkeys(keys, "another server"))
    try:
        with server(program, *url, **shared(box), **settings) as s:
            yield s, box
    finally:
        box.close()


@contextmanager
def gate(table):
    """Our new row of this table waits until the block ends. Another server's row does not."""
    sql(f"""CREATE TABLE rattle.gate(id integer); INSERT INTO rattle.gate VALUES(1);
        CREATE FUNCTION rattle.pass() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            PERFORM 1 FROM rattle.gate FOR UPDATE;
            RETURN NEW;
        END $$;
        CREATE TRIGGER pass BEFORE INSERT ON {table} FOR EACH ROW WHEN (NEW.id<>'other') EXECUTE FUNCTION rattle.pass()""")
    try:
        with held("rattle.gate"):
            yield
    finally:
        sql(f"DROP TRIGGER pass ON {table}; DROP FUNCTION rattle.pass(); DROP TABLE rattle.gate")


def due_boss():
    """Two fighters stand in a round that is due. The page of the boss and the name of its lock."""
    page = signup_path().removesuffix("/signup")
    sql("UPDATE boss_encounters SET current_hp=max_hp; UPDATE boss_participants SET current_hp=500,auto_sign_up=false")
    due()
    return page, "boss_resolve:" + page.rsplit("/", 1)[1]


def due():
    sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01'")


def played():
    return int(sql("SELECT round_number FROM boss_encounters")[0][0])


def boss(program):
    """Another server has the lock of the round. Nobody plays it here, however many ask."""
    page, lock = due_boss()
    with beside(program, keys=[lock], WORKERS=4) as (s, box):
        a, b, c, _ = login(s)
        sql(f"UPDATE players SET current_zone_id=(SELECT current_zone_id FROM players WHERE id='{a}') WHERE id='{c}'")
        put(c, 1000, last="TIMESTAMP '2099-01-01'")
        start = time.monotonic()
        for who in (a, b) * 10:
            status, answer, _ = s.ask("GET", page, who)
            assert status == 200 and answer["encounter"]["roundNumber"] == 0, (status, answer)
        asked = len(box.heard("SET"))
        assert 1 <= asked <= 1 + (time.monotonic() - start) / .9, asked
        status, answer, _ = s.ask("POST", page + "/signup", c, {})
        assert (status, answer["error"]["code"]) == (409, "ROUND_STARTED") and turns(c) == 1000 and played() == 0, answer
        # That server stopped and its lock ran out. The next page has the round played and gives the lock back.
        box.keys.pop(lock)
        time.sleep(1)
        status, answer, _ = s.ask("GET", page, a)
        assert status == 200 and answer["encounter"]["roundNumber"] == 1 and lock not in box.keys, (status, answer)
        status, answer, _ = s.ask("POST", page + "/signup", c, {})
        assert status == 200 and answer["participant"]["roundNumber"] == 2 and turns(c) == 800, (status, answer)
    print("  no page and no signup played a round that another server had, one question a second")


def clock(program):
    page, lock = due_boss()
    with beside(program, keys=[lock], ONLINE_TRIAL=0) as (_, box):
        eventually(lambda: box.heard("SET"))
        time.sleep(3)
        assert 3 <= len(box.heard("SET")) <= 5 and played() == 0, box.heard("SET")
        box.keys.pop(lock)
        soon("SELECT round_number FROM boss_encounters", [["1"]])
        eventually(lambda: lock not in box.keys)
    print("  the clock looked again once a second and played as soon as the lock was free")


def lost(program):
    """The round is saved, but nobody can find that out. The lock stays, and no server plays before it ran out."""
    page, lock = due_boss()
    sql("""UPDATE boss_encounters SET next_round_at=TIMESTAMP '2099-01-01';
        UPDATE boss_participants SET auto_sign_up=true""")
    proxy = Proxy()
    with beside(program, proxy.url, WORKERS=4) as (s, box):
        a, b, _, _ = login(s)
        for who in (a, b):
            put(who, 1000)
        warm_visit(s, a, fixed=False)
        assert s.ask("GET", page, a)[0] == 200 and not box.heard("SET")
        due()
        proxy.plan = "saved"
        s.ask("GET", page, a)
        assert played() == 1 and lock in box.keys and not box.heard("EVAL")
        proxy.plan = None
        due()
        time.sleep(1)
        assert s.ask("GET", page, a)[0] == 200 and played() == 1
        assert [words[1] for words in box.heard("SET")] == [lock] * 2
        box.keys.pop(lock)
        time.sleep(1)
        assert s.ask("GET", page, a)[1]["encounter"]["roundNumber"] == 2 and lock not in box.keys
    print("  a round with an unknown end kept its lock and was not played again")


def next_room(program):
    """An original saw a room before this server cleared it. Its claim or its round comes afterwards, and the next room is not that one."""
    page = before_step("conquest", "clear-room-1")["requests"][0]["url"].removesuffix("/auto-resolve")
    claim = """UPDATE guild_expeditions SET next_round_at=NULL WHERE round_number=0 AND status='in_progress' RETURNING 1"""

    def play(old, new):
        return f"""UPDATE guild_expeditions SET round_number={new},next_round_at=next_round_at+interval '1 minute'
            WHERE round_number={old} AND status='in_progress' AND next_round_at IS NOT NULL RETURNING 1"""

    def state():
        return sql("SELECT current_room,round_number,next_round_at>now() AT TIME ZONE 'UTC' FROM guild_expeditions")

    def fallen(number):
        """The first room again, where nobody is left to fight."""
        sql(f"""UPDATE guild_expeditions SET current_room=0,round_number={number},next_round_at=TIMESTAMP '2099-01-01',
            room_definitions=jsonb_set(room_definitions,'{{0,mobs}}',
                (SELECT jsonb_agg(mob||'{{"hp":0}}') FROM jsonb_array_elements(room_definitions->0->'mobs') mob))""")

    with beside(program, WORKERS=4) as (s, _), ThreadPoolExecutor(2) as pool:
        a, b, _, _ = login(s)
        warm_visit(s, a, fixed=False)
        for number, order, theirs in ((None, "auto-resolve", claim), (0, "auto-resolve", play(0, 1)), (1, "force-round", play(1, 2))):
            if number is not None:
                fallen(number)
            with held(f"players WHERE id='{b}'"):
                ours = pool.submit(s.ask, "POST", f"{page}/{order}", a, {})
                waits()
                late = pool.submit(sql, theirs)
                waits(2)
            status, answer, _ = ours.result()
            assert status == 200 and late.result() == [], (order, status, answer, late.result())
            # Whoever has the answer finds the next room open.
            assert state() == [["1", "0", "t"]], (order, state())
        # An original can also be two rounds behind.
        fallen(2)
        ours = pool.submit(s.ask, "POST", page + "/force-round", a, {})
        eventually(lambda: state()[0][0] == "1")
        late = sql(play(1, 2))
        assert ours.result()[0] == 200 and late == [], ("two rounds behind", late)
        assert state() == [["1", "0", "t"]], state()
        # A server that plays on before the room is open keeps its round.
        fallen(0)
        ours = pool.submit(s.ask, "POST", page + "/auto-resolve", a, {})
        eventually(lambda: sql(play(1, 2)))
        assert ours.result()[0] == 200 and state() == [["1", "2", "t"]], state()
        # If this server had stopped before it opened the room, the raid would go on like this.
        sql("UPDATE guild_expeditions SET round_number=1,next_round_at=TIMESTAMP '2001-01-01'")
        status, answer, _ = s.ask("GET", page, a)
        assert status == 200 and answer["expedition"]["roundNumber"] == 2, (status, answer)
    print("  nobody took the next room of a raid for the one that had just been cleared")


def attempts(program):
    """A room locks the clothes of its fighters, on each website for itself. The next attempt begins with new ones everywhere."""
    page = long_room()
    run = page.rsplit("/", 1)[1]
    with beside(program, WORKERS=4) as (s, box):
        a, b, _, _ = login(s)
        for who in (a, b):
            put(who, 10000)

        def order(name, who=a):
            status, answer, _ = s.ask("POST", f"{page}/{name}", who, {})
            assert status == 200, (name, status, answer)

        def score():
            """How well the leader hits in one more round."""
            order("force-round")
            phases = json.loads(sql("SELECT (round_summaries->-1->'phases')::text FROM guild_expeditions")[0][0])
            return next(hit["attackerHitScore"] for hit in phases["playerAttacks"] if hit["playerId"] == a)

        def theirs(room):
            """An original keeps the stats of both fighters for this room."""
            keys = [f"expedition:{run}:room:{room}:player:{who}:combat" for who in (a, b)]
            box.keys.update(dict.fromkeys(keys, "old"))
            return keys

        def over(room, end):
            keys = theirs(room)
            end()
            left = [key for key in keys if key in box.keys]
            assert not left, ("an original keeps old clothes", left)

        # A server that stopped at a bad moment has left the keys of an earlier attempt. The first round of this one removes them.
        keys, later = theirs(0), theirs(5)
        dressed = score()
        left = [key for key in keys if key in box.keys]
        assert not left, ("old clothes from an earlier attempt", left)
        keys = theirs(0)
        sql(f"UPDATE player_equipment SET item_id=NULL WHERE player_id='{a}'")
        assert score() == dressed and all(key in box.keys for key in keys)
        # An original plays the round that wipes the party. The same people come back, and it plays their first round too.
        sql("""UPDATE guild_expeditions SET wipe_count=wipe_count+1,round_number=1;
            UPDATE guild_expedition_members SET current_hp=max_hp""")
        assert sql("SELECT count(*) FROM rattle.expedition_fights") == [["2"]]
        bare = score()
        assert bare < dressed, ("old clothes", bare, dressed)

        # The other way round this server ends the room, and an original may play on in the next attempt.
        def wipe():
            sql("UPDATE guild_expedition_members SET current_hp=0")
            order("force-round")
            assert sql("SELECT status,wipe_count FROM guild_expeditions") == [["recruiting", "2"]]

        def again(room, more=""):
            sql(f"""UPDATE guild_expeditions SET status='in_progress',current_room={room},round_number=0,completed_at=NULL,
                next_round_at=TIMESTAMP '2099-01-01'{more}""")

        def broken():
            status, answer, _ = s.ask("GET", page, a)
            assert status == 200 and answer["expedition"]["status"] == "failed", (status, answer)

        over(0, wipe)
        for who in (a, b):
            order("signup", who)
        over(0, lambda: order("abandon"))
        # Whoever is knocked out may stand in the next room again.
        again(0, """,room_definitions=jsonb_set(room_definitions,'{0,mobs}',
            (SELECT jsonb_agg(mob||'{"hp":0}') FROM jsonb_array_elements(room_definitions->0->'mobs') mob))""")
        sql(f"UPDATE guild_expedition_members SET is_knocked_out=true WHERE player_id='{b}'")
        over(0, lambda: order("auto-resolve"))
        assert sql("SELECT current_room FROM guild_expeditions") == [["1"]]
        again(1, ",theme_id=NULL")
        sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2001-01-01'")
        over(1, broken)
        assert all(key in box.keys for key in later)
    print("  a new attempt in new clothes on every website, whoever ended the room and however")


def events(program):
    """Another server begins the same event after ours has counted. Its transaction is strict like the original's."""
    rows.load(rows.tables())
    with beside(program, WORKERS=4) as (s, _), ThreadPoolExecutor(1) as pool:
        admin = login(s)[3]
        zone = sql("SELECT id FROM zones WHERE zone_type='wild' ORDER BY id LIMIT 1")[0][0]
        kinds = s.ask("GET", "/api/v1/admin/events/templates", admin)[1]["templates"]
        kind = next(kind for kind in kinds if kind["targeting"] == "zone")
        with gate("world_events"):
            order = pool.submit(s.ask, "POST", "/api/v1/admin/events/spawn", admin,
                                {"templateIndex": kind["id"], "zoneId": zone, "durationHours": 1})
            waits()
            other_event(zone, kind["effectType"])
        status, answer, _ = order.result()
        assert (status, answer["error"]["code"]) == (409, "SLOT_CONFLICT"), (status, answer)
        assert sql("SELECT id FROM world_events WHERE status='active'") == [["other"]]
    print("  one of two events that began in the same moment")


def other_event(zone, effect, more=""):
    sql(f"""BEGIN ISOLATION LEVEL SERIALIZABLE;
        SELECT count(*) FROM world_events WHERE status='active';
        SELECT count(*) FROM boss_encounters WHERE status IN ('waiting','in_progress');
        INSERT INTO world_events(id,type,zone_id,title,description,effect_type,effect_value,started_at,status,created_by)
            VALUES('other','boss','{zone}','Other','Other','{effect}',0,now() AT TIME ZONE 'UTC','active','other');
        {more}
        COMMIT""")


def discovery(program):
    """A traveller finds a boss while another strict server wakes one. He finds something else, and there is one boss."""
    fresh_players()
    world.wolves()
    with beside(standstill(program), WORKERS=2) as (s, _), ThreadPoolExecutor(1) as pool:
        with gate("boss_encounters"):
            # This roll finds a boss, see world.found.
            trip = pool.submit(world.trip, s, 37, 2500)
            waits()
            other_event("lair", "damage_up", """INSERT INTO boss_encounters(id,event_id,mob_template_id,current_hp,max_hp,base_hp,status)
                VALUES('other','other','alpha',900,900,900,'waiting');""")
        found = [event["details"] for event in trip.result()["events"] if event["type"] == "event_discovery"]
        assert not any("bossEncounterId" in details for details in found), found
    assert sql("SELECT id FROM boss_encounters") == [["other"]] and turns(world.A) == 7500
    print("  one of two bosses that woke in the same moment")


def rooms(program):
    """The player already fights in the room on another website."""
    fresh_players()
    battle.prepare()
    with beside(standstill(program), WORKERS=4) as (s, box):
        def elsewhere(i):
            who, path = battle.site(i)
            key = f"encounter-combat:{who}:{path.split('/')[-2]}"
            box.keys[key] = "{}"
            return who, path, key

        who, path, key = elsewhere(1)
        for _ in range(2):
            status, answer, _ = s.ask("POST", path + "start-room", who, {})
            assert status == 409 and answer["error"]["code"] == "COMBAT_SESSION_ELSEWHERE" and key in box.keys, (status, answer)
        assert turns(who) == 1000 and not sql("SELECT 1 FROM rattle.room_fights") and not sql("SELECT 1 FROM activity_logs")

        # A round that is meant for that fight leaves him locked into the site.
        def busy(who, path, key):
            site = path.split("/")[-2]
            sql(f"UPDATE players SET active_encounter_site_id='{site}' WHERE id='{who}'")
            status, answer, _ = s.ask("POST", path + "round", who, {})
            assert (status, answer["error"]["code"]) == (409, "COMBAT_SESSION_ELSEWHERE"), ("stray round", status, answer)
            assert key in box.keys and turns(who) == 1000
            assert sql(f"SELECT active_encounter_site_id FROM players WHERE id='{who}'") == [[site]]

        busy(who, path, key)
        # Auto-Resolve ends the other fight, and so does leaving the site.
        status, answer, _ = s.ask("POST", path + "auto-resolve", who, {})
        assert status == 200 and key not in box.keys, (status, answer)
        battle.settled(who, 1)
        who, path, key = elsewhere(2)
        assert s.ask("POST", path + "abandon", who, {})[0] == 200 and key not in box.keys
        # A fight that began here goes on here, whatever begins elsewhere.
        who, path, key = elsewhere(3)
        box.keys.pop(key)
        for _ in range(2):
            status, answer, _ = s.ask("POST", path + "start-room", who, {})
            assert status == 200, (status, answer)
            box.keys[key] = "{}"
        assert sql(f"SELECT count(*) FROM rattle.room_fights WHERE player_id='{who}'") == [["1"]]
        # An original never sees the fight here. If the player leaves the site there, it is over here too.
        def begun(i, **more):
            who, path = battle.site(i, **more)
            assert s.ask("POST", path + "start-room", who, {})[0] == 200
            return who, path, path.split("/")[-2]

        def over(who, path):
            status, answer, _ = s.ask("POST", path + "round", who, {})
            assert (status, answer["error"]["code"]) == (400, "NO_COMBAT_SESSION") and turns(who) == 1000, (status, answer)
            assert not sql(f"SELECT 1 FROM rattle.room_fights WHERE player_id='{who}'")

        who, path, site = begun(5)
        sql(f"DELETE FROM encounter_sites WHERE id='{site}'; UPDATE players SET active_encounter_site_id=NULL WHERE id='{who}'")
        over(who, path)
        # The same if he clears the room there. His fight in the next room goes on there.
        def cleared(site):
            sql(f"UPDATE encounter_sites SET current_room=2,mobs=jsonb_set(mobs,'{{mobs,0,status}}','\"defeated\"') WHERE id='{site}'")

        who, path, site = begun(6, rooms=2)
        cleared(site)
        key = f"encounter-combat:{who}:{site}"
        box.keys[key] = "{}"
        busy(who, path, key)
        status, answer, _ = s.ask("POST", path + "start-room", who, {})
        assert (status, answer["error"]["code"]) == (409, "COMBAT_SESSION_ELSEWHERE") and key in box.keys, (status, answer)
        # Once that fight has ended too, nothing holds him.
        box.keys.pop(key)
        over(who, path)
        # If he has not begun the next room there, he can begin it here.
        who, path, site = begun(8, rooms=2)
        cleared(site)
        status, answer, _ = s.ask("POST", path + "start-room", who, {})
        assert status == 200 and answer["currentRoom"] == 2, (status, answer)
        # Still locked into a site that has gone, he fights on to the last round, as in the recording.
        who, path, site = begun(7)
        sql(f"DELETE FROM encounter_sites WHERE id='{site}'")
        assert s.ask("POST", path + "round", who, {})[0] in (200, 409)
        # Without Redis nobody can see the other fight. The room still pays once, because the database decides.
        who, path, key = elsewhere(4)
        box.close()
        status, answer, taken = s.ask("POST", path + "start-room", who, {})
        assert status == 200 and taken < 1.5, (status, answer, taken)
    print("  a second fight by hand and its rounds refused, its key gone with the site, a fight over that was left or won elsewhere")


def unknown(program):
    """Redis is away. A round without a fight here may belong to one on another website, so it is refused and changes nothing.
    A fight that began here goes on."""
    fresh_players()
    battle.prepare()
    with beside(standstill(program), WORKERS=4) as (s, box):
        who, path = battle.site(1)
        site = path.split("/")[-2]
        key = f"encounter-combat:{who}:{site}"
        box.keys[key] = "{}"
        sql(f"UPDATE players SET active_encounter_site_id='{site}' WHERE id='{who}'")
        locked = f"SELECT active_encounter_site_id FROM players WHERE id='{who}'"
        ours, here = battle.site(2)
        assert s.ask("POST", here + "start-room", ours, {})[0] == 200
        box.close()
        for _ in range(2):
            status, answer, taken = s.ask("POST", path + "round", who, {})
            assert (status, answer["error"]["code"]) == (503, "COMBAT_SESSION_UNAVAILABLE"), ("round without Redis", status, answer)
            assert taken < 1.5 and sql(locked) == [[site]] and turns(who) == 1000, (taken, sql(locked))
        status, answer, _ = s.ask("POST", here + "round", ours, {})
        assert status == 200 and answer["roundNumber"] == 1, (status, answer)
        # As soon as Redis is back, the fight elsewhere counts again, and its end too.
        box.open()
        eventually(lambda: s.ask("POST", path + "round", who, {})[0] == 409)
        assert sql(locked) == [[site]]
        box.keys.pop(key)
        status, answer, _ = s.ask("POST", path + "round", who, {})
        assert (status, answer["error"]["code"]) == (400, "NO_COMBAT_SESSION") and sql(locked) == [[""]], (status, answer, sql(locked))
    print("  a round for a fight that nobody could look for was refused, and the player stayed locked until Redis was back")


def caches(program):
    """What other servers keep of a player goes before the answer, or a moment later if Redis is slow or away."""
    a, b = (who for who, _ in expedition_fixture())
    put(a, 1000)
    with beside(program, WORKERS=4) as (s, box):
        login(s)

        def kept(order, *players):
            names = [f"{kind}:{who}" for who in players for kind in CACHES]
            box.keys.update(dict.fromkeys(names, "old"))
            status, answer, taken = order()
            assert status in (200, 201) and taken < .9, (status, answer, taken)
            return [name for name in names if name in box.keys]

        def spend():
            return s.spend(a, 10)

        assert kept(spend, a) == [], "old values stayed"
        # The guild pays, so its other member's values go too.
        assert kept(lambda: s.ask("POST", "/api/v1/expedition/launch", a, {"tier": 1}), a, b) == []
        # The planned answer comes too late, and the small Redis does nothing for it.
        box.plan("DEL", 1.5, b":4\r\n")
        assert len(kept(spend, a)) == 4
        eventually(lambda: not box.keys)
        box.close()
        assert len(kept(spend, a)) == 4
        box.open()
        eventually(lambda: not box.keys, 10)
    print("  cached values gone before the answer, and later without holding it up when Redis was slow or away")


def level(program):
    """A victory lifts the guild. Its bonuses count for every member, also on the servers that remember the old ones."""
    fresh_players()
    battle.prepare()
    who, _ = battle.site(1)
    mate = battle.player(2)
    # Level 1 needs 100 points, and a victory brings one.
    key = guild("level", who, mate, xp=98)
    names = [f"{kind}:{mate}" for kind in CACHES]
    with beside(standstill(program), WORKERS=4) as (s, box):
        def victory():
            box.keys.update(dict.fromkeys(names, "old"))
            status, answer, _ = s.ask("POST", "/api/v1/combat/start", who, {"zoneId": battle.ZONE, "mobTemplateId": battle.MOUSE})
            assert status == 200 and answer["combat"]["outcome"] == "victory", (status, answer)
            return [name for name in names if name not in box.keys]

        assert victory() == [] and numbers(key)[:2] == [1, 99], numbers(key)
        assert victory() == [f"guild:modifiers:{mate}"] and numbers(key)[:2] == [2, 0], (numbers(key), box.keys)
    print("  the bonuses of a guild gone for every member when its level rose, and only then")


TESTS = [boss, clock, lost, next_room, attempts, events, discovery, rooms, unknown, caches, level]

if __name__ == "__main__":
    run_tests(TESTS)
