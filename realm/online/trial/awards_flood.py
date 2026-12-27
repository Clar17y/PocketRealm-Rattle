"""One address floods the rankings while the weekly job runs with many characters. Real clock, real timers."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from itertools import cycle
from statistics import median
import sys
import tempfile
from threading import Event, Thread
import time

from awards_scale import EXPECTED, SKILLS, as_admin, populate, short_season
from check import player, server, sql, this_monday

WEEK = 604_800_000
MONDAY = this_monday()
PATIENCE = 8  # Seconds that a request may wait for a worker.
STATEMENT = 5  # Seconds that one statement may take.
LIMIT = 120  # Questions of one address in a minute.
PATH = "/api/v1/leaderboard/"


def last_week():
    """Everybody has gained one point in every category since the last Monday."""
    points = {**EXPECTED, "character_level": 2417, "total_skill_level": 10500,
              **{"skill_"+name: i*100 for i, name in enumerate(SKILLS, 1)}}
    values = ",".join(f"('{name}',{n-1})" for name, n in points.items() if not name.startswith("guild_"))
    sql(f"""
        INSERT INTO rattle.week_scores(monday,realm,category,id,points,bot)
        SELECT {MONDAY-WEEK},'permanent',category,id,points,false FROM players
            CROSS JOIN (VALUES {values}) b(category,points);
        -- The wheel is not part of this trial. Its clock would pay everybody in the middle of it.
        UPDATE roulette_rounds SET result=0,resolved_at=now() AT TIME ZONE 'UTC';
        ANALYZE;
    """)


def again():
    sql(f"""
        DELETE FROM rattle.week_jobs;
        DELETE FROM rattle.week_scores WHERE monday={MONDAY};
        DELETE FROM player_crowns WHERE week_start>'2026-06-01';
        DELETE FROM chat_messages;
    """)


def finish(limit):
    """The seconds until all 28 pieces are saved, and the longest wait for the next one."""
    start = last = time.monotonic()
    saved, gap = 0, 0
    pieces = f"SELECT count(*),count(earned),coalesce(sum(earned),0) FROM rattle.week_jobs WHERE monday={MONDAY}"
    while (state := [int(n) for n in sql(pieces)[0]])[:2] != [28, 28]:
        now = time.monotonic()
        if state[1] > saved:
            saved, last = state[1], now
        gap = max(gap, now-last)
        assert now < start+limit, f"{saved} of {state[0]} pieces after {limit:.0f} s, longest wait {gap:.1f} s"
        time.sleep(0.25)
    assert state[2] == 125, state  # Five crowns in each of the 25 categories of players.
    return time.monotonic()-start, gap


@contextmanager
def crowd(s):
    """One address sends all that its limit allows. Somebody else plays, a third one looks at a board."""
    stop, answers = Event(), {"flood": [], "play": [], "visitor": []}

    def ask(name, address, path, who=None):
        start = time.monotonic()
        try:
            status, _, seconds = s.ask("GET", path, who, headers={"x-forwarded-for": address})
        except (OSError, HTTPException, ValueError) as error:
            # Whoever gets no answer counts too, or nobody would notice.
            status, seconds = type(error).__name__, time.monotonic()-start
        answers[name].append((status, seconds))

    def flood():
        boards = cycle(PATH+slug+period for period in ("?period=weekly", "") for slug in EXPECTED)
        with ThreadPoolExecutor(LIMIT) as pool:
            while not stop.is_set():
                # Half of them fill the queue at once. The others keep it filled for the rest of the minute.
                for i in range(LIMIT):
                    pool.submit(ask, "flood", "203.0.113.1", PATH+"public-summary" if i % 2 else next(boards))
                    if i >= LIMIT//2 and stop.wait(1.02):
                        break

    def repeat(*what):
        while not stop.wait(1):
            ask(*what)

    threads = [Thread(target=flood), Thread(target=repeat, args=("play", "203.0.113.2", "/api/v1/turns", player(4))),
               Thread(target=repeat, args=("visitor", "203.0.113.3", PATH+"character_level"))]
    for thread in threads:
        thread.start()
    try:
        yield answers
    finally:
        stop.set()
        for thread in threads:
            thread.join()
        for name, got in answers.items():
            slow = sorted(seconds for _, seconds in got) or [0]
            busy = sum(status == 503 for status, _ in got)
            print(name, len(got), "answers,", busy, "busy, median", round(median(slow), 3), "slowest", round(slow[-1], 3), "s", flush=True)


def end_season(s):
    """A season step in the middle of the flood."""
    short_season(f"UPDATE players SET season_id='short' WHERE id='{player(98)}';")
    as_admin(s)
    status, body, seconds = s.ask("POST", "/api/v1/admin/seasons/short/end", player(97))
    print("season end", status, round(seconds, 3), "s", flush=True)
    assert status == 200, body


def flooded(program, n):
    populate(n, False)
    last_week()
    with server(program, ONLINE_TRIAL=0):
        alone, gap = finish(600)
    print(n, "characters, weekly job alone", round(alone, 1), "s, longest wait", round(gap, 1), "s", flush=True)
    again()
    with tempfile.TemporaryFile("w+") as log:
        with server(program, log=log, ONLINE_TRIAL=0) as s:
            with crowd(s) as answers:
                start = time.monotonic()
                together, wait = finish(2*alone+PATIENCE)
                print("weekly job in the flood", round(together, 1), "s, longest wait", round(wait, 1), "s", flush=True)
                end_season(s)
                lasted = time.monotonic()-start
        log.seek(0)
        failed = [line for line in log if " background " in line]
    assert not failed, failed
    # Behind the visitors a piece would wait as long as they do.
    assert wait < gap+PATIENCE, (gap, wait)
    assert {status for got in answers.values() for status, _ in got} <= {200, 503}, answers
    # The two others asked all the time, and the flood filled the queue.
    pressed = sum(status == 503 or seconds > 1 for status, seconds in answers["flood"])
    plays, visits = len(answers["play"]), len(answers["visitor"])
    assert (plays > lasted/2-1 and visits > lasted/(1+PATIENCE+STATEMENT)-1
            and pressed >= 20), (lasted, plays, visits, pressed)
    assert all(status == 200 and seconds < 1 for status, seconds in answers["play"]), answers["play"]
    assert all(seconds < PATIENCE+(STATEMENT if status == 200 else 1) for got in answers.values() for status, seconds in got)


if __name__ == "__main__":
    flooded(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20000)
    print("ok weekly job, season end and ordinary pages in a flood of ranking questions", flush=True)
