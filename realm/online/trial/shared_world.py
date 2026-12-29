"""The wheel, the week and the sign-ins of a world that several servers share, with moments that no player can produce.

    shared_world.py SERVER [NAME...]

Only for the closed box: servers on one database, a small Redis, and a proxy that cuts connections at their COMMIT.
Nobody waits for a round here. `later` moves the rows and keys back, so for the servers the time has passed.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
import json
import time

from check import DATABASE, Proxy, Session, eventually, ids, listen, player, polling, run_tests, said, server, signed_in, sql, token, waits
from link import Redis, bulk

WHEEL = "/api/v1/casino/roulette/"
CURRENT, RESOLVED = "roulette:current_round", "roulette:resolved_round"
STAKES = ("red", "red", 100), ("black", "black", 100), ("straight", "7", 10)
PEOPLE = 1, 2, 3
CLOCK = {"ONLINE_TRIAL": 0}
WEEK = 604_800_000


class Table(Redis):
    """Also knows how long a key lives, and the scripts of the wheel and of the counts."""

    def __init__(self):
        self.ends = {}
        super().__init__()

    def put(self, key, value, seconds):
        with self.lock:
            self.keys[key], self.ends[key] = value, time.time() + seconds

    def drop(self, *keys):
        with self.lock:
            for key in keys or list(self.keys):
                self.keys.pop(key, None)
                self.ends.pop(key, None)

    def answer(self, words, number, line):
        name, *rest = words
        self.drop(*[key for key, end in self.ends.items() if end <= time.time()] or [""])
        if name == "MGET":
            return b"*%d\r\n" % len(rest) + b"".join(bulk(self.keys.get(key)) for key in rest)
        if name == "SET":
            key, value, *how = rest
            old = self.keys.get(key)
            if "NX" in how and old is not None:
                return bulk(None)
            self.put(key, value, int(how[1]) / (1000 if how[0] == "PX" else 1))
            return bulk(old) if "GET" in how else b"+OK\r\n"
        if name == "TTL":
            return b":%d\r\n" % (round(self.ends[rest[0]] - time.time()) if rest[0] in self.keys else -2)
        if name == "EVAL" and "INCR" in rest[0]:
            _, _, key, life = rest
            count = int(self.keys.get(key, 0)) + 1
            self.put(key, str(count), int(life) if count == 1 else self.ends[key] - time.time())
            return b":%d\r\n" % count
        if name == "EVAL" and rest[1] == "2":
            _, _, current, resolved, old, new = rest
            if self.keys.get(current) != old:
                return b":0\r\n"
            self.drop(current)
            self.put(resolved, new, 5)
            return b":1\r\n"
        return super().answer(words, number, line)


def later(box, seconds):
    with box.lock:
        box.ends = {key: end - seconds for key, end in box.ends.items()}
        for key in {CURRENT, RESOLVED} & box.keys.keys():
            seat = json.loads(box.keys[key])
            seat["startedAt"] -= int(seconds * 1000)
            box.keys[key] = json.dumps(seat, separators=(",", ":"))
        sql(f"""UPDATE roulette_rounds SET started_at=started_at-interval '{seconds} seconds',
                resolved_at=resolved_at-interval '{seconds} seconds'""")


@contextmanager
def world(program, people=PEOPLE):
    """An empty table with its Redis, and a function that starts one more server."""
    sql(f"""DELETE FROM roulette_bets; DELETE FROM roulette_rounds; DELETE FROM rattle.attempts;
            INSERT INTO zones (id,name,zone_type,travel_cost,is_starter) VALUES ('town','Shared Town','town',1,true) ON CONFLICT DO NOTHING;
            DELETE FROM chat_messages;
            INSERT INTO item_templates(id,name,item_type,max_durability)
                VALUES ('starter_wayfinder_buckler','Shared buckler','armor',40) ON CONFLICT DO NOTHING;
            UPDATE players SET current_zone_id='town',gold=10000 WHERE id IN ({ids(map(player, people))})""")
    with ExitStack() as stack:
        box = Table()
        stack.callback(box.close)

        def start(url=DATABASE, **more):
            one = stack.enter_context(server(program, url, SHARED_WORLD=1, REDIS_URL=box.url, ALLOW_INSECURE_REDIS=1, **more))
            one.tokens.update({player(i): token(player(i), accountId=f"account-{i}", username=f"Trial{i}") for i in people})
            return one
        yield box, start


def page(one, i=1):
    return one.ask("GET", WHEEL + "round", player(i), headers={"x-forwarded-for": f"192.0.2.{i}"})


def bet(one, i, kind="red", value="red", amount=100):
    status, body, _ = one.ask("POST", WHEEL + "bet", player(i), {"betType": kind, "betValue": value, "amount": amount},
                              headers={"x-forwarded-for": f"192.0.2.{i}"})
    return status, body


def stake(*servers):
    """Everybody bets on red, on black and on the seven. The round of these bets."""
    answers = [bet(servers[i % len(servers)], i, *one) for i in PEOPLE for one in STAKES]
    assert all(status == 200 for status, _ in answers), answers
    round_, = {body["roundId"] for _, body in answers}
    return round_


def settled(round_):
    """The number, if there is one. Then every bet must be paid exactly once. One statement, so no draw comes in between."""
    (result, bets, paid, gold), = sql(f"""SELECT r.result,count(b.id),count(b.payout),
        (SELECT string_agg(DISTINCT gold::text,' ') FROM players WHERE id IN ({ids(map(player, PEOPLE))}))
        FROM roulette_rounds r JOIN roulette_bets b ON b.round_id=r.id WHERE r.id='{round_}' GROUP BY r.id""")
    due = 0 if result in ("", "0") else 200 + 360 * (result == "7")
    assert (bets, paid, gold) == ("9", "9" if result else "0", str(9790 + due)), (result, bets, paid, gold)
    return int(result) if result else None


def openers(program):
    """Twenty first bets on two servers in one moment begin one round."""
    with world(program, range(1, 21)) as (box, start), ThreadPoolExecutor(20) as pool:
        both = start(), start()
        box.awake.clear()
        jobs = [pool.submit(bet, both[i % 2], i) for i in range(1, 21)]
        time.sleep(.25)
        box.awake.set()
        answers = [job.result() for job in jobs]
        assert {status for status, _ in answers} == {200}, answers
        assert sum(words[1] == CURRENT for words in box.heard("SET")) > 1, "nobody met"
        rounds = {body["roundId"] for _, body in answers}
        assert len(rounds) == 1, "more than one round"
        round_, = rounds
        assert json.loads(box.keys[CURRENT])["roundId"] == round_
        assert sql("SELECT r.id,count(b.id) FROM roulette_rounds r LEFT JOIN roulette_bets b ON b.round_id=r.id GROUP BY 1") \
            == [[round_, "20"]]


def draw(program):
    """Visitors and the clocks of two servers all want the same draw."""
    with world(program) as (box, start), ThreadPoolExecutor(12) as pool:
        both = start(**CLOCK), start(**CLOCK)
        round_ = stake(*both)
        later(box, 60)
        pages = [job.result() for job in [pool.submit(page, both[i % 2], i % 3 + 1) for i in range(12)]]
        number = settled(round_)
        assert {(status, body["roundId"], body["result"]) for status, body, _ in pages} == {(200, round_, number)}, pages
        assert CURRENT not in box.keys and json.loads(box.keys[RESOLVED])["result"] == number
        assert [status for status, _ in (bet(one, 1) for one in both)] == [400, 400]
        time.sleep(2.2)
        assert settled(round_) == number


def lost(program):
    """The connection breaks at the COMMIT of a draw, and twice nobody can ask how it ended."""
    for plan in ("before", "after", "gone", "unsaved"):
        with world(program) as (box, start), ThreadPoolExecutor(1) as pool:
            proxy = Proxy()
            one, other = start(proxy.url), start()
            round_ = stake(one, other)
            later(box, 60)
            # On the table for longer than nobody knows the end. So Redis hears nothing only if the server keeps quiet.
            box.ends[CURRENT] += 30
            proxy.plan = plan
            job = pool.submit(page, one)
            eventually(lambda: proxy.plan != plan)
            known = proxy.plan is None
            # The other server visits the table while the first one still asks how it ended.
            status, body, _ = page(other, 2)
            number = settled(round_)
            assert (status, body.get("result")) == ((409, None) if number is None else (200, number)), (plan, status, body)
            assert (number is None, known) == (plan == "unsaved", plan in ("before", "after")), (plan, number)
            assert job.result()[0] == (200 if known else 500), (plan, job.result())
            proxy.plan = None
            # Without a certain end Redis hears nothing, and the lock keeps everybody away.
            assert (RESOLVED in box.keys, "roulette:lock:" + round_ in box.keys) == (known, True), (plan, box.keys)
            start(**CLOCK)
            time.sleep(2.2)
            assert settled(round_) == number, plan
            if number is None:
                later(box, 31)
                eventually(lambda: settled(round_) is not None)
            print(f"  {plan}: paid once", flush=True)


def stranger(program):
    """A bet that another server has not saved yet is waited for and paid."""
    with world(program) as (box, start), ThreadPoolExecutor(1) as pool, closing(Session()) as other:
        one = start()
        round_ = stake(one)
        other.ask(f"""BEGIN; INSERT INTO roulette_bets(id,round_id,player_id,bet_type,bet_value,amount)
                      VALUES ('other','{round_}','{player(4)}','red','red',100);""")
        later(box, 61)
        job = pool.submit(page, one)
        waits()
        other.ask("COMMIT;")
        assert job.result()[0] == 200
        assert sql("SELECT payout IS NULL FROM roulette_bets WHERE id='other'") == [["f"]]


def late(program):
    """Two rows hold up a bet until second 55. It is undone, because an original has read the bets by then."""
    with world(program) as (box, start), ThreadPoolExecutor(1) as pool, closing(Session()) as first, closing(Session()) as second:
        one = start()
        round_ = stake(one)
        second.ask(f"BEGIN; SELECT 1 FROM players WHERE id='{player(1)}' FOR UPDATE;")
        later(box, 49.7 - time.time() + json.loads(box.keys[CURRENT])["startedAt"] / 1000)
        first.ask(f"BEGIN; SELECT 1 FROM roulette_rounds WHERE id='{round_}' FOR UPDATE;")
        # Nobody waits longer than three seconds for one row.
        begun = time.monotonic()
        job = pool.submit(bet, one, 1)
        waits()
        for number, holder in enumerate((first, second), 1):
            time.sleep(begun + 2.7 * number - time.monotonic())
            assert not job.done(), job.result()
            holder.ask("COMMIT;")
        status, body = job.result()
        assert (status, body["error"]["code"]) == (400, "BETTING_CLOSED"), body
        assert settled(round_) is None


def stuck(program):
    """A server died during its draw. Its visitors don't hold up anybody else, and the bets are paid when its lock is over."""
    with world(program) as (box, start), ThreadPoolExecutor(24) as pool:
        one = start()
        round_ = stake(one)
        later(box, 61)
        box.put("roulette:lock:" + round_, "1", 30)
        jobs = [pool.submit(page, one, i % 3 + 1) for i in range(24)]
        time.sleep(.1)
        status, _, seconds = one.ask("GET", "/api/v1/turns", player(2))
        assert status == 200 and seconds < 2, (status, seconds)
        answers = [job.result() for job in jobs]
        assert settled(round_) is None, "drawn without the lock"
        assert {(status, body["error"]["code"]) for status, body, _ in answers} == {(409, "LOCK_CONTENTION")}
        start(**CLOCK)
        later(box, 31)
        eventually(lambda: settled(round_) is not None)
        print(f"  others waited {seconds:.2f} s", flush=True)


def unheard(program):
    """Redis breaks before it hears of the result. Everybody finds it in the row, and nobody draws again."""
    with world(program) as (box, start):
        one, other = start(), start()
        round_ = stake(one, other)
        later(box, 61)
        box.plan("EVAL", "close")
        status, first, _ = page(one)
        assert (status, first["phase"]) == (200, "result") and CURRENT in box.keys and RESOLVED not in box.keys, (first, box.keys)
        second = page(other, 2)[1]
        assert (second["roundId"], second["result"]) == (round_, settled(round_)) == (first["roundId"], first["result"]), (first, second)
        later(box, 10)
        fresh = page(other, 2)[1]
        assert fresh["phase"] == "betting" and fresh["roundId"] != round_, fresh


def forgotten(program):
    """Redis loses everything. The bets of the old round are paid all the same, but not shown on the new table."""
    with world(program) as (box, start):
        one = start()
        round_ = stake(one)
        box.drop()
        new = page(one)[1]["roundId"]
        assert new != round_
        later(box, 61)
        start(**CLOCK)
        eventually(lambda: settled(round_) is not None)
        assert RESOLVED not in box.keys and json.loads(box.keys[CURRENT])["roundId"] == new, box.keys


def away(program):
    """Without Redis the wheel waits, and everything else goes on."""
    with world(program) as (box, start):
        one = start()
        stake(one)
        box.close()
        for ask in (lambda: page(one)[:2], lambda: bet(one, 1)):
            begun = time.monotonic()
            status, body = ask()
            assert (status, body["error"]["code"]) == (503, "BUSY") and time.monotonic() - begun < 2, (status, body)
        assert one.ask("POST", "/api/v1/casino/exchange", player(1), {"turns": 10})[0] == 200
        assert sql("SELECT count(*) FROM roulette_rounds") == [["1"]]
        box.open()
        eventually(lambda: page(one)[0] == 200)


def signing(program):
    """Wrong passwords count on all servers together, in Redis, and without it in the table."""
    with world(program) as (box, start):
        both = start(), start()

        def login(turn, password):
            return both[turn % 2].ask("POST", "/api/v1/auth/login", None, {"email": "shared@example.invalid", "password": password},
                                      headers={"x-forwarded-for": f"198.51.100.{turn}"})[0]
        good = "Sample-Only-4567"
        status, body, _ = both[0].ask("POST", "/api/v1/auth/register", None,
                                      {"username": "SharedOne", "email": "shared@example.invalid", "password": good})
        assert status == 201, body
        for turn in (0, 10):
            assert [login(turn + i, "Wrong-Only-4567") for i in range(5)] == [401] * 5
            assert [login(turn + i, good) for i in (5, 6)] == [423, 423], turn
            assert sql("SELECT count(*) FROM rattle.attempts") == [["1" if turn else "0"]]
            box.drop()
            sql("DELETE FROM rattle.attempts")
            if turn:
                break
            assert login(7, good) == 200
            assert (login(8, "Wrong-Only-4567"), login(9, good)) == (401, 200)
            eventually(lambda: not box.keys)
            box.close()


def chatting(program):
    """Whoever has just spoken on one website waits on every other one too."""
    with world(program) as (box, start):
        one = start()
        seat, key = signed_in(one, player(1)), f"chat:rl:{player(1)}:world"

        def say(text, answer):
            assert polling(one, seat, said("chat:send", channelType="world", channelId="world", message=text)) == "ok"
            listen(one, seat, lambda heard: answer in heard)
        # The wait of an original. The memory of this server counts too, so the next words come later.
        box.put(key, "1", 2)
        say("Too early", "RATE_LIMITED")
        time.sleep(2.1)
        say("In time", "In time")
        assert 1 < box.ends[key] - time.time() <= 2 and sql("SELECT count(*) FROM chat_messages") == [["1"]]
        time.sleep(2.1)
        box.close()
        say("Without Redis", "Without Redis")


def practice(program):
    """A practice fight on one website makes the player wait on all of them."""
    mouse, key = "49b2bb4e-feef-4000-8000-000000000100", f"training:cooldown:{player(1)}"
    with world(program) as (box, start):
        sql(f"""INSERT INTO zones(id,name,travel_cost,zone_type,is_starter) VALUES ('forest','Forest Edge',1,'wilderness',false)
                ON CONFLICT DO NOTHING;
                INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
                VALUES ('{mouse}','Field Mouse','forest',8,8,1,2,1,3,4) ON CONFLICT DO NOTHING;
                INSERT INTO player_bestiary(player_id,mob_template_id,kills,first_encountered_at)
                VALUES ('{player(1)}','{mouse}',1,now()) ON CONFLICT DO NOTHING; DELETE FROM rattle.cooldowns WHERE subject='{key}'""")
        one, other = start(), start()

        def fight(site):
            return site.ask("POST", "/api/v1/training/fight", player(1), {"mobTemplateId": mouse})[:2]
        # The wait of an original, which our table does not know.
        box.put(key, "1", 40)
        status, body = fight(one)
        assert (status, body["error"]["code"]) == (429, "TRAINING_COOLDOWN"), body
        assert 38 <= one.ask("GET", "/api/v1/training/cooldown", player(1))[1]["cooldownSeconds"] <= 40
        box.drop()
        status, body = fight(one)
        assert status == 200 and 58 < box.ends[key] - time.time() <= 60, (status, body)
        # Without Redis our own servers still know it.
        box.close()
        assert fight(other)[0] == 429


def crowns(program):
    """Nobody decides about the week without Redis, and no category gets crowns twice, even if Redis has forgotten the first ones."""
    # 1 January 1970 was a Thursday.
    monday = (time.time_ns() // 1_000_000 - 4 * 86_400_000) // WEEK * WEEK + 4 * 86_400_000
    ran = "leaderboard:weekly_job_ran:" + time.strftime("%Y-%m-%d", time.gmtime(monday / 1000))
    mark = "leaderboard:weekly_snapshot:permanent"

    def finished():
        return sql("SELECT count(*)>0 AND count(*)=count(earned) FROM rattle.week_jobs") == [["t"]]
    with world(program, range(1, 6)) as (box, start):
        sql("DELETE FROM player_crowns; DELETE FROM rattle.week_jobs; DELETE FROM rattle.week_scores; DELETE FROM rattle.cooldowns")
        box.put(ran, "1", 600)
        first = start(**CLOCK)
        eventually(finished, 60)
        assert first.stop() == 0 and sql("SELECT count(*) FROM player_crowns") == [["0"]]
        # A week passes, and five players gain something.
        sql(f"""DELETE FROM rattle.week_jobs; UPDATE rattle.week_scores SET monday=monday-{WEEK};
                UPDATE players SET character_xp=character_xp+1000*right(id,1)::int,character_level=character_level+right(id,1)::int
                WHERE id IN ({ids(map(player, range(1, 6)))})""")
        box.drop()
        box.put(mark, "start scores of an original", 600)
        box.plan("GET", "close")
        second = start(**CLOCK)
        eventually(lambda: box.heard("GET"))
        time.sleep(1)
        assert sql("SELECT count(*) FROM rattle.week_jobs") == [["0"]] and mark in box.keys
        assert second.stop() == 0
        # Somebody has given one of the crowns, and nothing in Redis says so.
        sql(f"""INSERT INTO player_crowns(id,player_id,category,realm_id,rank,week_start,awarded_at) VALUES ('theirs','{player(1)}',
                'character_level','permanent',1,TIMESTAMP 'epoch'+{(monday - WEEK) // 86_400_000}*INTERVAL '1 day',now())""")
        start(**CLOCK)
        eventually(finished, 60)
        got = sql("""SELECT category,rank,player_id FROM player_crowns WHERE category IN ('character_level','character_xp')
                     AND realm_id='permanent' ORDER BY 1,2""")
        assert got == [["character_level", "1", player(1)], *[["character_xp", str(i + 1), player(5 - i)] for i in range(3)]], got
        eventually(lambda: not box.keys)


TESTS = openers, draw, lost, stranger, late, stuck, unheard, forgotten, away, signing, chatting, practice, crowns


if __name__ == "__main__":
    run_tests(TESTS)
