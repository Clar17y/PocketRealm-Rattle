"""Temporary database checks for bounded ranking transfers and weekly recovery."""
import os
import re
import subprocess
import sys
from pathlib import Path

from check import Proxy, player, server, sql

MONDAY = 1_781_481_600_000
NEXT = MONDAY + 604_800_000
PATH = "/api/v1/leaderboard/"


class Meter(Proxy):
    received = 0

    def down(self, far, near):
        while data := self.read(far):
            self.received += len(data)
            self.write(near, data)
        self.cut(near, far)


def monday(start, expected):
    """One tick with its pieces. Returns the jobs of older weeks that it closed."""
    done = subprocess.run(["bin/awards_trial", str(start), expected], check=True, stderr=subprocess.PIPE, text=True)
    closed = re.findall(r"^background weekly-piece/(\d+) 500 closed$", done.stderr, re.M)
    assert len(closed) == done.stderr.count("background"), done.stderr
    return sorted(closed, key=int)


def open_jobs(start):
    return [job for job, in sql(f"SELECT job FROM rattle.week_jobs WHERE monday={start} AND earned IS NULL ORDER BY job")]


def regressions(program):
    proxy = Meter()
    with server(program, proxy.url) as s:
        sql(f"""
            INSERT INTO seasons(id,name,status,starts_at,ends_at)
            VALUES('ties','Ties','active','2026-06-01','2026-07-01');
            UPDATE players SET season_id='ties',username='Fox' WHERE id='{player(703)}';
            UPDATE players SET username='Fox' WHERE id='{player(702)}';
            INSERT INTO player_crowns(id,player_id,category,realm_id,rank,week_start)
            SELECT gen_random_uuid()::text,id,'total_kills',coalesce(season_id,'permanent'),1,'2026-06-01'
            FROM players WHERE username='Fox';
        """)
        ranks = [s.ask("GET", PATH+"crowns", player(702))[1]["myRank"]["rank"] for _ in range(20)]
        assert ranks == [1]*20, ranks
        before = proxy.received
        st, body, elapsed = s.ask("GET", PATH+"character_level", player(1))
        transferred = proxy.received - before
        assert st == 200 and body["totalPlayers"] == 999 and body["myRank"]["rank"] == 999, body
        assert len(body["entries"]) == 25 and transferred < 40000, (transferred, elapsed)
        print("ok 20 tied collector reads, 999 players, one page and viewer", transferred, "database bytes", elapsed, "s")

    who = player(701)
    # The first 500 gains are bots. A human in position 501 receives no crown.
    sql(f"""
        UPDATE players SET is_bot=true WHERE id <= '{player(500)}';
        INSERT INTO pvp_ratings(id,player_id,rating,updated_at)
        SELECT id,id,1000,now() FROM players WHERE is_bot OR id='{who}';
    """)
    subprocess.run(["bin/awards_trial", str(MONDAY), "0"], check=True)
    sql(f"""
        UPDATE pvp_ratings SET rating=rating+CASE WHEN player_id='{who}' THEN 1 ELSE 2 END;
        UPDATE players SET character_xp=100 WHERE id IN ('{who}','{player(703)}');
        CREATE FUNCTION reject_one() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'failed category'; END $$;
        CREATE TRIGGER fail_piece BEFORE INSERT ON rattle.week_scores FOR EACH ROW
        WHEN (NEW.category='character_xp' AND NEW.realm='permanent') EXECUTE FUNCTION reject_one();
    """)
    # Simulate one category failing in the second week. All its siblings must still save.
    subprocess.run(["bin/awards_trial", str(NEXT), "fault"], check=True)
    saved = sql("SELECT realm_id,category FROM player_crowns WHERE week_start='2026-06-15' ORDER BY 1,2")
    assert saved == [
        ["permanent", "character_level"], ["ties", "character_level"], ["ties", "character_xp"]], saved
    assert sql(f"SELECT realm,category FROM rattle.week_jobs WHERE monday={NEXT} AND earned IS NULL") == [
        ["permanent", "character_xp"]]
    assert sql(f"SELECT count(*) FROM rattle.week_jobs WHERE monday={NEXT}") == [["56"]]
    assert sql("SELECT count(*) FROM chat_messages WHERE message LIKE 'Weekly crowns awarded!%'") == [["0"]]
    sql(f"""
        DROP TRIGGER fail_piece ON rattle.week_scores;
        UPDATE players SET character_xp=200 WHERE id='{who}';
    """)
    # Only the pending piece can resample. Cut its COMMIT reply after the admission window.
    cut = Proxy()
    # The tick now writes even after the old window. Cut the category, not the tick.
    send = cut.write
    def arm(stream, data):
        if b"UPDATE rattle.week_jobs SET earned" in data:
            cut.plan = "after"
        send(stream, data)
    cut.write = arm
    subprocess.run(["bin/awards_trial", str(NEXT+120000), "1"], env={**os.environ, "DATABASE_URL": cut.url}, check=True)
    assert cut.plan is None and cut.probes > 0
    assert sql(f"""SELECT category,points FROM rattle.week_scores WHERE monday={NEXT} AND id='{who}'
                   AND category IN ('character_level','character_xp') ORDER BY category""") == [["character_level", "100"], ["character_xp", "200"]]
    assert sql("SELECT count(*) FROM player_crowns WHERE week_start='2026-06-15'") == [["4"]]
    assert sql("SELECT count(*) FROM chat_messages WHERE message='Weekly crowns awarded! 4 crowns earned this week.'") == [["1"]]
    print("ok late resume after a lost COMMIT, one snapshot per piece and one announcement")

    # Two independent boards with different processes race for the same week.
    third = NEXT + 604_800_000
    sql(f"UPDATE players SET character_xp=300 WHERE id IN ('{who}','{player(703)}')")
    subprocess.run(["bin/awards_trial", str(third), "admit"], check=True)
    jobs = [subprocess.Popen(["bin/awards_trial", str(third+120000), "race"]) for _ in range(2)]
    assert [job.wait(timeout=90) for job in jobs] == [0, 0]
    # A process that missed a busy slot may leave work to the next tick.
    subprocess.run(["bin/awards_trial", str(third+180000), "race"], check=True)
    subprocess.run(["bin/awards_trial", str(third+240000), "0"], check=True)
    assert sql(f"SELECT count(*) FROM rattle.week_jobs WHERE monday={third} AND earned IS NOT NULL") == [["56"]]
    assert sql("SELECT count(*) FROM player_crowns WHERE week_start='2026-06-22'") == [["4"]]
    assert sql("SELECT count(*) FROM chat_messages WHERE message='Weekly crowns awarded! 4 crowns earned this week.'") == [["2"]]
    assert sql(f"SELECT count(*) FROM rattle.week_scores WHERE monday={MONDAY}") == [["0"]]
    fourth = third + 604_800_000
    late = fourth + 2*86400000
    subprocess.run(["bin/awards_trial", str(late), "admit"], check=True)
    assert sql(f"SELECT count(*) FROM rattle.week_jobs WHERE monday={fourth} AND earned IS NULL") == [["56"]]
    print("ok two processes, repeat tick and late admission")

    # The fourth week has no finished piece. The fifth Monday gives it up and starts at once.
    fifth, sixth, seventh = (fourth+n*604_800_000 for n in (1, 2, 3))
    messages = "SELECT count(*) FROM chat_messages WHERE message LIKE 'Weekly crowns awarded!%'"
    crowns = "SELECT count(*) FROM player_crowns WHERE week_start='{}'"
    unfinished = open_jobs(fourth)
    assert monday(fifth, "0") == unfinished and open_jobs(fourth) == open_jobs(fifth) == []
    assert sql(f"SELECT count(*) FROM rattle.week_jobs WHERE monday={fifth}") == [["56"]]
    assert sql(crowns.format("2026-06-29")) == sql(crowns.format("2026-07-06")) == [["0"]]
    # One piece fails for the whole sixth week and still fails on the next Monday.
    sql("""CREATE TRIGGER fail_piece BEFORE INSERT ON rattle.week_scores FOR EACH ROW
           WHEN (NEW.category='character_xp' AND NEW.realm='permanent') EXECUTE FUNCTION reject_one()""")
    for week, start in ("2026-07-13", sixth), ("2026-07-20", seventh):
        failed = open_jobs(sixth)
        sql(f"UPDATE players SET character_xp=character_xp+100 WHERE id IN ('{who}','{player(703)}')")
        assert monday(start, "fault") == failed, (week, failed)
        assert sql(f"SELECT count(*) FROM rattle.week_jobs WHERE monday={start}") == [["56"]]
        assert len(open_jobs(start)) == 1 and sql(crowns.format(week)) == [["3"]], week
    assert len(failed) == 1 and open_jobs(sixth) == [] and sql(messages) == [["2"]]
    sql("DROP TRIGGER fail_piece ON rattle.week_scores")
    assert monday(seventh+60000, "1") == [] and sql(messages) == [["3"]]
    assert sql(crowns.format("2026-07-13")) == sql(crowns.format("2026-07-20")) == [["3"]]
    print("ok unfinished pieces of older weeks closed without crowns, message or delay for the new week")

    sql(f"""INSERT INTO rattle.week_scores(monday,realm,category,id,points,bot)
            SELECT {MONDAY},'retired','old',i::text,1,false FROM generate_series(1,85001) i""")
    old = f"SELECT count(*) FROM rattle.week_scores WHERE monday<{sixth}"
    for minute in (65, 66, 67):
        assert monday(seventh+minute*60000, "0") == []
    assert sql(old) == [["0"]], sql(old)
    assert sql(f"SELECT count(DISTINCT monday) FROM rattle.week_scores") == [["2"]]
    print("ok hourly cleanup drains multiple batches without another category or plan")


if __name__ == "__main__":
    regressions(str(Path(sys.argv[1]).absolute().with_name("standstill")))
