"""Run the production timer against a disposable database, without advancing the server clock."""
import sys
import tempfile
import time

import check
import rounds
from hosted import PLAIN, hosting
from check import player, server, soon, sql, this_monday


def retention(program):
    sql("""
        INSERT INTO rattle.cooldowns VALUES ('gone', 0), ('live', 4102444800000);
        INSERT INTO rattle.attempts VALUES ('gone', 0, 5), ('live', 4102444800000, 5);
        INSERT INTO rattle.room_fights VALUES ('gone','s',0,'{}'), ('live','s',4102444800000,'{}');
        INSERT INTO rattle.expedition_fights VALUES ('e','gone',1,0,'{}'), ('e','live',1,4102444800000,'{}');
        INSERT INTO rattle.pending_loot VALUES ('gone','p','[]',0), ('live','p','[]',4102444800000);
        INSERT INTO rattle.pending_loot SELECT 'loot-batch-'||i,'p','[]',0 FROM generate_series(1,10000) i;
        INSERT INTO api_latency_snapshots (id,bucket_start,bucket_size_seconds,action,method,route,request_count,
            success_count,client_error_count,server_error_count,avg_ms,min_ms,max_ms,p50_ms,p75_ms,p90_ms,p95_ms,p99_ms,
            duration_histogram,active_connections,connected_players,event_loop_lag_ms,memory_usage_mb)
        SELECT id,now()-age,60,'combat.start','GET','route',1,1,0,0,1,1,1,1,1,1,1,1,'{}',0,0,0,0
        FROM (VALUES ('gone',interval '31 days'),('live',interval '29 days')
              UNION ALL SELECT 'sample-batch-'||i,interval '31 days'+i*interval '1 minute'
              FROM generate_series(1,10000) i) t(id,age);
    """)
    try:
        with server(program, ONLINE_TRIAL=0):
            soon("""SELECT
                (SELECT count(*) FROM rattle.pending_loot WHERE player_id='gone' OR player_id LIKE 'loot-batch-%'),
                (SELECT count(*) FROM api_latency_snapshots WHERE id='gone' OR id LIKE 'sample-batch-%')""", [["0", "0"]])
            for table, column in [
                ("rattle.cooldowns", "subject"), ("rattle.attempts", "subject"),
                ("rattle.room_fights", "player_id"), ("rattle.expedition_fights", "player_id"),
                ("rattle.pending_loot", "player_id"), ("api_latency_snapshots", "id"),
            ]:
                soon(f"SELECT {column} FROM {table} WHERE {column} IN ('gone','live')", [["live"]])
    finally:
        sql("""DELETE FROM api_latency_snapshots WHERE id='live' OR id LIKE 'sample-batch-%';
               DELETE FROM rattle.pending_loot WHERE player_id LIKE 'loot-batch-%'""")
    print("ok expired and live fight sessions, loot, attempts, cooldowns and latency retention", flush=True)


def weekly(program):
    # A restart outside the two-minute admission window must finish already admitted work.
    monday = this_monday()
    who = player(83)
    sql(f"""
        UPDATE players SET character_xp=25 WHERE id='{who}';
        INSERT INTO rattle.week_jobs(monday,realm,category)
        VALUES ({monday},'permanent','character_xp'), ({monday},'permanent','character_level');
        INSERT INTO rattle.week_scores VALUES ({monday}-604800000,'permanent','character_xp','{who}',10,false);
        CREATE FUNCTION fail_xp() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'weekly test failure'; END $$;
        CREATE TRIGGER fail_piece BEFORE INSERT ON rattle.week_scores FOR EACH ROW
        WHEN (NEW.category='character_xp') EXECUTE FUNCTION fail_xp();
    """)
    jobs = f"SELECT category,earned FROM rattle.week_jobs WHERE monday={monday} ORDER BY category"
    message = "SELECT count(*) FROM chat_messages WHERE message='Weekly crowns awarded! 1 crowns earned this week.'"
    with server(program, ONLINE_TRIAL=0, WORKERS=1):
        soon(jobs, [["character_level", "0"], ["character_xp", ""]])
        assert sql(message) == [["0"]]
    sql(f"DROP TRIGGER fail_piece ON rattle.week_scores; UPDATE players SET character_xp=40 WHERE id='{who}'")
    with server(program, ONLINE_TRIAL=0, WORKERS=1):
        soon(jobs, [["character_level", "0"], ["character_xp", "1"]])
        assert sql(f"""SELECT category,points FROM rattle.week_scores WHERE monday={monday} AND id='{who}'
                       ORDER BY category""") == [["character_level", "25"], ["character_xp", "40"]]
        assert sql("SELECT player_id,category,rank FROM player_crowns") == [[who, "character_xp", "1"]]
        assert sql(message) == [["1"]]
    print("ok weekly sibling after failure, resume on restart, one crown and one announcement", flush=True)


def failed_round(program):
    for level in ("error", "fatal"):
        round_log(program, level)


def round_log(program, level):
    (bad, _), (good, _) = rounds.broken_pair(False)
    with tempfile.TemporaryFile("w+") as log:
        with server(program, PLAIN, log=log, **hosting(LOG_LEVEL=level)):
            # At least one more scan, and both within the five seconds before the next try.
            soon(f"SELECT round_number FROM guild_expeditions WHERE id='{good}'", [["1"]], 3)
            time.sleep(1.2)
        log.seek(0)
        lines = [line.strip() for line in log if line.startswith("background run/")]
    assert lines == ([f"background run/{bad} 500 retry=5s"] if level == "error" else []), (level, lines)
    assert sql(f"SELECT round_number FROM guild_expeditions WHERE id='{bad}'") == [["-1"]]
    print("ok expedition failure at", level, "and healthy peer advanced independently", flush=True)


if __name__ == "__main__":
    program, *selected = sys.argv[1:]
    for test in (weekly, retention, check.cleanup, check.periodic, check.latency, rounds.periodic, failed_round, rounds.champion):
        if not selected or test.__name__ in selected:
            if test is check.periodic:
                sql("DELETE FROM rattle.cooldowns WHERE subject='events:scheduler'")
            test(program)
            print("ok", test.__module__, test.__name__, flush=True)
