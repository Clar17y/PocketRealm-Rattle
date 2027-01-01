"""Raids of one player with hired companions: the rules are in COMPANIONS.md.

    companions.py SERVER [NAME...]

Only for the closed box. The other trials know the original's 87 tables, so each case makes the two new ones with companions.sql
and drops them again. Five whole raids, which the later original has recorded, are in online/reference/later. Here is what no
recording shows: a world without the tables, two orders in the same moment, an order from an old page, a lost answer and an
ended season.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import time

from check import DATABASE, Proxy, Session, database_check, held, put, receipts, run_tests, server, sql, token, turns, waits, warm_visit
import rounds
from shared_numbers import member, refusal

RAIDS = "/api/v1/raids"
CREW = ["torvin", "ysolde", "tamsin", "corvin"]
START = {"themeId": "wolf_pack", "companionIds": CREW}
GONE = (404, "NOT_FOUND", "Raid not found")
NOWHERE = (404, "NOT_IN_RAID", "You are not in a raid")
MOVED = (409, "CONCURRENT_MODIFICATION", "The raid has moved on in the meantime")
BUSY = (409, "ALREADY_IN_RAID", "You are already in a raid")


def latest():
    """The raid that began last."""
    return sql("SELECT id FROM companion_raids ORDER BY started_at DESC LIMIT 1")[0][0]


def order(mode="round", room=0, raid=None, attempt=1):
    """For the first round of a room."""
    return "/fight", {"id": raid or latest(), "mode": mode, "attempt": attempt, "currentRoom": room, "roundNumber": 0}


def leave(raid=None):
    return "/abandon", {"id": raid or latest()}


@contextmanager
def tables():
    sql(Path("companions.sql").read_text())
    try:
        yield
    finally:
        sql("DROP TABLE companion_raids, companions")


@contextmanager
def hero(program, url=DATABASE, **settings):
    """Somebody with gold and turns for three raids."""
    (who, account), _ = rounds.expedition_fixture()
    put(who, 1000)
    sql(f"UPDATE players SET gold=30000,expedition_tokens=0 WHERE id='{who}'")
    with tables(), server(program, url, WORKERS=4, **settings) as s:
        member(s, who, account)
        warm_visit(s, who, fixed=False)
        yield s, who


def ask(s, who, path, body):
    return s.ask("POST", RAIDS + path, who, body)


def purse(who):
    [[gold, tokens]] = sql(f"SELECT gold,expedition_tokens FROM players WHERE id='{who}'")
    return int(gold), int(tokens)


def raids():
    """Each raid: how it stands, its attempt, room and round, its tokens and how many rounds its log has."""
    return [[status, *map(int, numbers)] for status, *numbers in
            sql("""SELECT status,attempt,current_room,round_number,tokens_earned,jsonb_array_length(round_logs)
                   FROM companion_raids ORDER BY started_at,status""")]


def weaken():
    """One blow is enough for every monster, and nobody of the party can fall. The first room pays 1 token, or 2 in one go."""
    rooms = json.loads(sql("SELECT rooms FROM companion_raids WHERE status='in_progress'")[0][0])
    rooms[0]["roomType"] = "trash"
    for mob in (mob for room in rooms for mob in room["mobs"]):
        mob |= {"hp": 1, "maxHp": 1}
        mob["stats"] |= {"dodge": 0, "damageMin": 1, "damageMax": 1}
    sql(f"""UPDATE companion_raids SET rooms=$rooms${json.dumps(rooms)}$rooms$,mobs=$mobs${json.dumps(rooms[0]["mobs"])}$mobs$
            WHERE status='in_progress'""")


def absent(program):
    """A world without the two tables has no such raids, and everything else works. As soon as they are there the raids are, too."""
    (who, account), _ = rounds.expedition_fixture()
    before = database_check(program)
    with server(program) as s:
        member(s, who, account)
        for path, body in ("", START), order(raid="none"), leave("none"):
            assert refusal(ask(s, who, path, body)) == GONE, ("without the tables", path)
        assert refusal(s.ask("GET", RAIDS, who)) == GONE
        assert s.ask("GET", "/api/v1/expedition/active", who)[0] == 200
        with tables():
            status, page, _ = s.ask("GET", RAIDS, who)
            assert status == 200 and len(page["companions"]) == 6 and page["raid"] is None, (status, page)
            assert refusal(ask(s, who, *order(raid="none"))) == NOWHERE
            assert database_check(program) == before, "two tables more"
        assert refusal(s.ask("GET", RAIDS, who)) == GONE


def twice(program):
    """Of two equal orders in the same moment one counts. Whoever gives up during a round loses that round or the raid."""
    with hero(program) as (s, who):
        def both(*orders):
            """While somebody else keeps the player, all orders arrive."""
            with ThreadPoolExecutor(len(orders)) as pool:
                with held(f"players WHERE id='{who}'"):
                    jobs = [pool.submit(ask, s, who, *one) for one in orders]
                    waits()
                    time.sleep(0.2)
                return sorted((refusal(job.result()) for job in jobs), key=str)

        start = "", START
        assert both(start, start) == [BUSY, 201], "two starts"
        assert raids() == [["in_progress", 1, 0, 0, 0, 0]] and 700 <= turns(who) <= 710, (raids(), turns(who))
        assert purse(who) == (20000, 0), ("the price", purse(who))
        weaken()
        fight = order("room")
        assert both(fight, fight) == [MOVED, 200], "fought twice"
        (_, _, room, _, tokens, _), = raids()
        assert room == 1, raids()
        assert (tokens, purse(who)) == (2, (20000, 2)), ("the pay", tokens, purse(who))

        fight, give_up = order(room=1), leave()
        replies = both(fight, give_up)
        assert replies in ([200, 200], [NOWHERE, 200]), replies
        (status, _, _, _, _, logs), = raids()
        assert status == "failed" and logs == 0 and purse(who)[0] == 20000, raids()
        assert refusal(ask(s, who, *fight)) == NOWHERE and refusal(ask(s, who, *give_up)) == MOVED
        # A cleared room closes this raid for a week, and the others stay open.
        status, body, _ = ask(s, who, *start)
        assert status == 400 and body["error"]["code"] == "RAID_CLOSED" and purse(who)[0] == 20000, ("open again", status)
        assert ask(s, who, "", START | {"themeId": "bandit_camp"})[0] == 201 and purse(who)[0] == 10000


def outdated(program):
    """Somebody gives a raid up and begins another one. A page that still shows the first one changes nothing in the second."""
    with hero(program) as (s, who):
        assert ask(s, who, "", START)[0] == 201
        first = latest()
        assert ask(s, who, *leave())[0] == 200 and ask(s, who, "", START)[0] == 201
        assert refusal(ask(s, who, *order("room", raid=first))) == MOVED, "fought in a newer raid"
        assert refusal(ask(s, who, *leave(first))) == MOVED, "gave a newer raid up"
        assert raids() == [["failed", 1, 0, 0, 0, 0], ["in_progress", 1, 0, 0, 0, 0]] and purse(who) == (10000, 0), raids()


def overtaken(program):
    """The TypeScript server gives a raid up without a lock on the player. Whoever fights meanwhile wins nothing in it any more."""
    with hero(program) as (s, who), ThreadPoolExecutor(1) as pool:
        assert ask(s, who, "", START)[0] == 201
        weaken()
        other = Session()
        try:
            other.ask("BEGIN; UPDATE companion_raids SET status='failed',round_logs='[]',completed_at=now();")
            job = pool.submit(ask, s, who, *order("room"))
            waits()
            other.ask("COMMIT;")
        finally:
            other.close()
        reply = job.result()
        assert purse(who) == (20000, 0), ("paid for a raid that was over", purse(who))
        assert refusal(reply) == NOWHERE and raids() == [["failed", 1, 0, 0, 0, 0]], (reply, raids())


def lost(program):
    """The database connection breaks at COMMIT. The player pays once and is paid once, whatever had been saved."""
    proxy = Proxy()
    with hero(program, proxy.url) as (s, who):
        paid, gold = 0, 30000
        for cut, theme in ("before", "wolf_pack"), ("after", "bandit_camp"):
            count = receipts()
            proxy.plan = cut
            status, body, _ = ask(s, who, "", START | {"themeId": theme})
            gold -= 10000
            assert status == 201 and proxy.plan is None and body["stateUpdates"] == {"gold": gold}, (cut, status, body)
            assert purse(who) == (gold, paid) and receipts() == count + 1
            weaken()
            proxy.plan = cut
            status, body, _ = ask(s, who, *order("room"))
            paid += 2
            assert status == 200 and proxy.plan is None and body["tokensAwarded"] == 2 and body["raid"]["currentRoom"] == 1, (cut, status, body)
            assert purse(who) == (gold, paid) and receipts() == count + 2
            assert ask(s, who, *leave())[0] == 200
        assert [raid[:5] for raid in raids()] == [["failed", 1, 1, 0, 2]] * 2, raids()


def dismissed(program):
    """A companion whose row has gone stays behind, and the others go on. Alone they can't hold a room."""
    with hero(program) as (s, who):
        assert ask(s, who, "", START)[0] == 201
        weaken()
        sql("DELETE FROM companions WHERE id='ysolde'")
        status, body, _ = ask(s, who, *order("room"))
        assert status == 200 and body["outcome"] == "cleared" and len(body["raid"]["party"]) == 5, (status, body)
        busy = {deed["playerId"] for log in body["raid"]["roundLogs"] for deed in log["phases"]["playerAttacks"]}
        assert busy and "ysolde" not in busy, busy
        sql("DELETE FROM companions WHERE id<>'ragna'")
        assert ask(s, who, *order("room", room=1))[0] == 200
        assert ask(s, who, *leave())[0] == 200
        status, code, _ = refusal(ask(s, who, "", {"themeId": "bandit_camp", "companionIds": ["ragna", "torvin"]}))
        assert (status, code) == (400, "INVALID_COMPANION") and purse(who)[0] == 20000
        assert ask(s, who, "", {"themeId": "bandit_camp", "companionIds": ["ragna"]})[0] == 201 and purse(who)[0] == 17500
        # Nobody but a companion who has gone stands after the hero falls, and then already before the fight.
        sql("DELETE FROM companions")
        for attempt, health, down in (1, 1, "false"), (2, 0, "true"):
            sql(f"""UPDATE companion_raids SET party=jsonb_set(jsonb_set(party,'{{0,currentHp}}','{health}'),'{{0,isKnockedOut}}','{down}')
                    WHERE status='in_progress'""")
            status, body, _ = ask(s, who, *order("room", attempt=attempt))
            assert status == 200 and body["outcome"] == "lost", ("who has gone holds the room", status, body.get("outcome"))
            assert raids()[-1][:5] == ["in_progress", attempt + 1, 0, 0, 0] and bool(body["raid"]["roundLogs"]) == bool(health), raids()


def season(program):
    """After the end of a season its heroes can only look."""
    with hero(program) as (s, who):
        account, = sql(f"SELECT account_id FROM players WHERE id='{who}'")[0]
        assert ask(s, who, "", START)[0] == 201
        sql(f"""INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('over','Over','ended',now()-interval '2 years',now()-interval '1 year');
                UPDATE players SET season_id='over' WHERE id='{who}'""")
        s.tokens[who] = token(who, accountId=account, seasonId="over")
        status, page, _ = s.ask("GET", RAIDS, who)
        assert status == 200 and page["raid"]["themeId"] == "wolf_pack", (status, page)
        for path, body in ("", START), order(), leave():
            assert refusal(ask(s, who, path, body))[:2] == (403, "SEASON_ENDED"), path
        assert raids() == [["in_progress", 1, 0, 0, 0, 0]] and purse(who) == (20000, 0)


TESTS = absent, twice, outdated, overtaken, lost, dismissed, season

if __name__ == "__main__":
    run_tests(TESTS)
