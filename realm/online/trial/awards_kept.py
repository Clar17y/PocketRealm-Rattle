"""Kept ranking pages. They ask the database nothing, name nobody who asks, grow old in time and leave after payouts and season steps.

With a number of characters as the second argument it measures what a page and an own place cost."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import closing, contextmanager
from itertools import islice
import json
from statistics import median
import subprocess
import sys
import tempfile
import time

from awards_scale import EXPECTED, as_admin, populate, short_season
from check import DATABASE, SECRET, Proxy, Session, player, server, sql, this_monday, token, waits

PATH = "/api/v1/leaderboard/"
BOARDS = ["public-summary", "crowns", *EXPECTED, *(slug+"?period=weekly" for slug in EXPECTED)]
SEASONS = "/api/v1/admin/seasons/"
TOP, LOW, ADMIN = player(10), player(500), player(97)


class Count(Proxy):
    """Counts calculations, and every SELECT and BEGIN of both sides. Without kept statements each question sends its text."""
    questions = boards = 0

    def write(self, stream, data):
        # The server looks for its database with SELECT 1 all the time. An answer of one row ends with the same words.
        self.questions += data.count(b"SELECT ") - data.count(b"SELECT 1\0") + data.count(b"BEGIN")
        self.boards += data.count(b"ranked AS MATERIALIZED")
        super().write(stream, data)


@contextmanager
def held(tables):
    """Somebody else locks these tables."""
    with closing(Session()) as other:
        other.ask(f"BEGIN; LOCK TABLE {tables} IN ACCESS EXCLUSIVE MODE;")
        yield


@contextmanager
def refused_reads():
    # PostgreSQL has no SELECT trigger. Make the ranking projection fail on the disposable database.
    sql("ALTER TABLE players RENAME COLUMN character_level TO hidden_level")
    try:
        yield
    finally:
        sql("ALTER TABLE players RENAME COLUMN hidden_level TO character_level")


def get(s, path, who=None, address=1):
    status, body, seconds = s.ask("GET", PATH+path, who, headers={"x-forwarded-for": f"198.51.100.{address}"})
    assert status == 200, (path, status, body, seconds)
    return body


def cost(program, n):
    populate(n, False)
    for name, seconds, who in ("page", 0, None), ("own place", 900, player(n//2)):
        times = []
        with server(program, RANKING_SECONDS=seconds) as s:
            for i, path in enumerate(("crowns", *EXPECTED)):
                get(s, path, address=i)
                times.append(median(s.ask("GET", PATH+path, who, headers={"x-forwarded-for": f"198.51.100.{i}"})[2] for _ in range(3)))
        print(n, "characters,", name, "median", round(1000*median(times), 1), "slowest", round(1000*max(times), 1),
              "all", round(1000*sum(times), 1), "ms", flush=True)


def level(who, value):
    sql(f"UPDATE players SET character_level={value} WHERE id='{who}'")


def no_statement(program):
    count = Count()
    with server(program, count.url, KEPT_STATEMENTS=0) as s:
        first = {path: get(s, path) for path in BOARDS}
        assert count.questions >= len(BOARDS), count.questions
        with held("players,guilds,player_crowns,player_skills"):
            questions, start = count.questions, time.monotonic()
            assert {path: get(s, path, address=2) for path in BOARDS} == first
            assert get(s, "crowns?limit=2", address=3) == {**first["crowns"], "entries": first["crowns"]["entries"][:2]}
            assert get(s, "character_level?around_me=true&seasonId=permanent", address=3) == first["character_level"]
            seconds = time.monotonic()-start
            assert count.questions == questions, count.questions-questions
        # Invented seasons cost no calculation and push no page out.
        boards = count.boards
        with ThreadPoolExecutor(8) as pool:
            empty = list(pool.map(lambda i: get(s, f"skill_melee?seasonId=invented-{i}", address=10+i//100), range(600)))
        # No text in the database can hold the last two.
        empty += [get(s, "skill_melee?seasonId=" + season, address=20) for season in ("%00", "permanent%00")]
        assert all((page["entries"], page["totalPlayers"]) == ([], 0) for page in empty)
        with held("players,guilds,player_crowns,player_skills"):
            assert {path: get(s, path, address=4) for path in BOARDS} == first
        assert count.boards == boards, (boards, count.boards)
    print("ok", len(BOARDS), "kept boards with locked tables in", round(seconds, 3), "s, 600 invented seasons", flush=True)


def private(program):
    with server(program) as s:
        for path, own in (("character_level", {"playerId", "isAdmin"}), ("crowns", set())):
            # The person who asks first fills the page.
            top = get(s, path, TOP)
            assert top["myRank"]["rank"] == 1 and own <= top["myRank"].keys(), top
            page = get(s, path)
            assert page == {**top, "myRank": None}, page
            assert not any(word in json.dumps(page) for word in ("playerId", "isAdmin", TOP)), page
            low = get(s, path, LOW)
            assert {**low, "myRank": None} == page and low["myRank"]["rank"] > 25, low
            near = get(s, path+"?around_me=true", LOW)
            assert near["myRank"] == low["myRank"] and low["myRank"]["rank"] in [e["rank"] for e in near["entries"]], near
            assert get(s, path) == page
    print("ok public pages without the first visitor, own places from their own statement", flush=True)


def age(program):
    with server(program, RANKING_SECONDS=5) as s:
        start = time.monotonic()
        old = get(s, "character_level", TOP)
        read = time.monotonic()
        level(TOP, 91)
        new = get(s, "character_level", TOP)
        assert time.monotonic() < start+5, "too slow for this check"
        assert new["entries"] == old["entries"] and new["myRank"]["score"] == 91, new
        time.sleep(read+5.05-time.monotonic())
        assert get(s, "character_level")["entries"][0]["score"] == 91
    with server(program, RANKING_SECONDS=0) as s:
        for value in (92, 93):
            level(TOP, value)
            assert get(s, "character_level")["entries"][0]["score"] == value
    for value in ("901", "-1", "1m", ""):
        env = {"DATABASE_URL": DATABASE, "JWT_SECRET": SECRET, "PORT": "0", "ONLINE_TRIAL": "1", "RANKING_SECONDS": value}
        done = subprocess.run([program], env=env, capture_output=True, text=True, timeout=10)
        assert done.returncode == 2 and "RANKING_SECONDS needs" in done.stderr, (value, done)
    print("ok pages of five seconds, no pages with 0, wrong settings refused", flush=True)


def fallback(program):
    with tempfile.TemporaryFile("w+") as log, server(program, RANKING_SECONDS=1, KEPT_STATEMENTS=0, log=log) as s:
        top = get(s, "character_level", TOP)
        assert top["myRank"]["playerId"] == TOP
        page = {**top, "myRank": None}
        crowns = get(s, "crowns")
        summary = get(s, "public-summary")
        level(TOP, 94)
        time.sleep(1.05)
        with refused_reads():
            assert get(s, "character_level") == get(s, "character_level", LOW) == page
            assert get(s, "crowns?limit=2") == {**crowns, "entries": crowns["entries"][:2]}
            assert get(s, "public-summary") == summary
            for path, who in (("character_xp", None), ("character_level?period=weekly", None),
                              ("character_level?around_me=true", LOW)):
                assert s.ask("GET", PATH+path, who)[0] == 500, path
        # The host learns of the four answers that hid a refusal.
        log.seek(0)
        assert log.read().count("ranking read refused 42703 ") == 4
        # Fallback must not make an expired page fresh again.
        fresh = get(s, "character_level", TOP)
        assert fresh["entries"][0]["score"] == fresh["myRank"]["score"] == 94
        assert fresh["lastRefreshedAt"] > page["lastRefreshedAt"]
        refreshed = get(s, "crowns")
        assert refreshed["entries"][0]["characterLevel"] == 94
        assert refreshed["lastRefreshedAt"] > crowns["lastRefreshedAt"]
    with server(program, RANKING_SECONDS=0) as s:
        get(s, "crowns")
        with refused_reads():
            assert s.ask("GET", PATH+"crowns")[0] == 500
    print("ok refused refresh keeps the public page and time only, recovery replaces it", flush=True)


def shared(program):
    count = Count()
    with server(program, count.url, KEPT_STATEMENTS=0) as s, ThreadPoolExecutor(24) as pool:
        with held("player_crowns"):
            herd = [pool.submit(get, s, "crowns") for _ in range(12)]
            waits()
            # One account can't fill the queue. Somebody else still gets in.
            own = [pool.submit(s.ask, "GET", PATH+"crowns?around_me=true", TOP) for _ in range(10)]
            refused = [job.result() for job in islice(as_completed(own), 6)]
            assert all(status == 503 and seconds < 1 for status, _, seconds in refused), refused
            other = pool.submit(get, s, "crowns?around_me=true", LOW, 2)
        assert len({json.dumps(job.result()) for job in herd}) == 1
        assert sorted(job.result()[0] for job in own) == [200]*4+[503]*6
        assert other.result()["myRank"]["rank"] > 25
        assert count.boards == 1+4+1, count.boards
        assert get(s, "crowns", TOP)["myRank"]["rank"] == 1
    print("ok one calculation for 12 visitors, four places in the queue for one account", flush=True)


def seasons(program):
    short_season("INSERT INTO players(id,account_id,username,season_id,character_level) VALUES('late','account-98','Late','short',5);")
    with server(program, RANKING_SECONDS=900) as s:
        as_admin(s)

        def pages():
            return get(s, "character_level?seasonId=short"), get(s, "character_level")

        def step(name):
            status, body, _ = s.ask("POST", SEASONS+"short/"+name, ADMIN)
            assert status == 200, (name, status, body)
            return body

        before = pages()
        level("late", 6)
        assert pages() == before and before[0]["entries"][0]["score"] == 5, before
        with refused_reads():
            # Only the viewer's own place needs a query while the top page is fresh.
            assert get(s, "character_level", TOP) == before[1]
        # Visitors hang on another table. That is nothing to a season step.
        with ThreadPoolExecutor(3) as pool, held("guilds"):
            for slug in ("guild_level", "guild_renown", "guild_members"):
                pool.submit(s.ask, "GET", PATH+slug)
            waits()
            start = time.monotonic()
            step("end")
            seconds = time.monotonic()-start
            assert seconds < 2, seconds
        with refused_reads():
            assert s.ask("GET", PATH+"character_level?seasonId=short")[0] == 500
        ended = pages()
        assert ended[0]["entries"][0]["score"] == 6 and ended[1]["lastRefreshedAt"] > before[1]["lastRefreshedAt"], ended
        step("evaluate-rewards")
        evaluated = pages()
        assert evaluated[1]["lastRefreshedAt"] > ended[1]["lastRefreshedAt"], evaluated
        done = step("merge")
        assert done["merged"] == 1, done
        merged = pages()
        assert merged[0]["totalPlayers"] == 0 and merged[1]["lastRefreshedAt"] > evaluated[1]["lastRefreshedAt"], merged
    print("ok season end beside waiting visitors in", round(seconds, 3), "s, each step empties the pages", flush=True)


def payout(program):
    monday = this_monday()
    sql(f"""
        UPDATE players SET character_xp=25 WHERE id='{LOW}';
        INSERT INTO rattle.week_jobs(monday,realm,category) VALUES({monday},'permanent','character_xp');
        INSERT INTO rattle.week_scores VALUES({monday}-604800000,'permanent','character_xp','{LOW}',10,false);
        CREATE FUNCTION wait_xp() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'not yet'; END $$;
        CREATE TRIGGER wait_piece BEFORE INSERT ON rattle.week_scores FOR EACH ROW EXECUTE FUNCTION wait_xp();
    """)
    earned = "SELECT coalesce(sum(earned),0) FROM rattle.week_jobs"
    with server(program, ONLINE_TRIAL=0, RANKING_SECONDS=900) as s:
        old = get(s, "crowns")
        assert get(s, "crowns") == old and sql(earned) == [["0"]]
        sql("DROP TRIGGER wait_piece ON rattle.week_scores")
        start = time.monotonic()
        while sql(earned) == [["0"]]:
            assert time.monotonic() < start+90, "no payout"
            time.sleep(0.2)
        time.sleep(0.2)
        new = get(s, "crowns", LOW)
        assert new["myRank"]["crowns"]["gold"] == 1 and new["lastRefreshedAt"] > old["lastRefreshedAt"], new
        assert new["totalPlayers"] == old["totalPlayers"], (old, new)
    print("ok a payout empties the pages", flush=True)


def seed():
    level(TOP, 90)
    # Everybody has a silver crown. One has gold.
    sql(f"""INSERT INTO player_crowns(id,player_id,category,realm_id,rank,week_start)
            SELECT id,id,'total_kills','permanent',CASE WHEN id='{TOP}' THEN 1 ELSE 2 END,'2026-06-01' FROM players""")


if __name__ == "__main__":
    program = sys.argv[1]
    if len(sys.argv) > 2:
        cost(program, int(sys.argv[2]))
        raise SystemExit
    seed()
    for part in (no_statement, private, age, fallback, shared, seasons, payout):
        part(program)
