"""The wheel, the week and the sign-ins of a world that several servers share, with moments that no player can produce.

    shared_world.py SERVER [NAME...]

Only for the closed box: servers on one database, a small Redis, and a proxy that cuts connections at their COMMIT.
Nobody waits for a round here. `later` moves the rows and keys back, so for the servers the time has passed.
"""
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
import json
import time
from typing import NamedTuple

from check import DATABASE, Proxy, Session, eventually, ids, listen, player, polling, run_tests, said, server, signed_in, sql, started, token, waits
from link import Redis, bulk
from outside import certified

WHEEL = "/api/v1/casino/roulette/"
CURRENT, RESOLVED, PHASE = "roulette:current_round", "roulette:resolved_round", "roulette:last_phase"
STAKES = ("red", "red", 100), ("black", "black", 100), ("straight", "0", 10)
RED = {1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36}
PEOPLE = 1, 2, 3
CLOCK = {"ONLINE_TRIAL": 0}
GOOD, WRONG = "Sample-Only-4567", "Wrong-Only-4567"
WEEK = 604_800_000
MARK = "leaderboard:weekly_snapshot:permanent"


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
            return b":%d\r\n" % (round(self.ends[rest[0]] - time.time()) if rest[0] in self.ends else -1 if rest[0] in self.keys else -2)
        if name == "EVAL" and rest[0].startswith("local n="):
            script, _, key, life = rest
            more = "INCR" in script
            if not more and key not in self.keys:
                return bulk(None)
            self.keys[key] = str(int(self.keys.get(key, 0)) + more)
            if more and self.keys[key] == "1" or "'TTL'" in script and key not in self.ends:
                self.ends[key] = time.time() + int(life)
            return b":%s\r\n" % self.keys[key].encode() if more else bulk(self.keys[key])
        if name == "EVAL" and rest[1] == "3":
            _, _, current, resolved, phase, *args = rest
            if len(args) == 4:
                table, shown, last, requested = args
                same = self.keys.get(current) == table if current in self.keys else shown and self.keys.get(resolved) == shown
                if not same or self.keys.get(phase, "") != last:
                    return b":0\r\n"
                self.put(phase, requested, 70)
                return b":1\r\n"
            table, shown = args
            if self.keys.get(current) != table:
                return b":0\r\n"
            self.drop(current)
            self.put(resolved, shown, 5)
            self.put(phase, "result", 70)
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
    """Cover every number, so even a string of zeros tests the credits."""
    answers = [bet(servers[i % len(servers)], i, *one) for i in PEOPLE for one in STAKES]
    assert all(status == 200 for status, _ in answers), answers
    round_, = {body["roundId"] for _, body in answers}
    return round_


def owed(kind, value, amount, result):
    if kind == "straight":
        return 36 * amount * (result == int(value))
    return 2 * amount * (result != 0 and (kind == "red") == (result in RED))


def settled(round_, bets=9):
    """The number, if there is one. Then every bet must be paid exactly once: the payouts are right, and the gold of everybody
    is what all their bets have left of 10,000. One statement, so no draw comes in between."""
    rows = sql(f"""SELECT coalesce(r.result,-1),b.bet_type,b.bet_value,b.amount,coalesce(b.payout,-1),
        p.gold-10000=(SELECT sum(coalesce(o.payout,0)-o.amount) FROM roulette_bets o WHERE o.player_id=p.id)
        FROM roulette_rounds r JOIN roulette_bets b ON b.round_id=r.id JOIN players p ON p.id=b.player_id WHERE r.id='{round_}'""")
    result = int(rows[0][0])
    assert len(rows) == bets and all(right == "t" and int(payout) == (-1 if result < 0 else owed(kind, value, int(amount), result))
                                     for _, kind, value, amount, payout, right in rows), rows
    return None if result < 0 else result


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
        later(box, 61)
        start(**CLOCK)
        eventually(lambda: settled(round_, 20) is not None)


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
    with world(program, range(1, 5)) as (box, start), ThreadPoolExecutor(1) as pool, closing(Session()) as other:
        one = start()
        round_ = stake(one)
        other.ask(f"""BEGIN; UPDATE players SET gold=gold-100 WHERE id='{player(4)}';
                      INSERT INTO roulette_bets(id,round_id,player_id,bet_type,bet_value,amount)
                      VALUES ('other','{round_}','{player(4)}','red','red',100);""")
        later(box, 61)
        job = pool.submit(page, one)
        waits()
        other.ask("COMMIT;")
        status, body, _ = job.result()
        assert status == 200 and settled(round_, 10) == body["result"], (status, body)


def ahead(program):
    """The clock of another server is almost a second faster, and it has announced the next phase. The phase does not go back."""
    with world(program) as (box, start):
        one = start()
        page(one)
        later(box, 49.2 - time.time() + json.loads(box.keys[CURRENT])["startedAt"] / 1000)
        box.put(PHASE, "spinning", 70)
        known = len(box.heard("EVAL"))
        body = page(one)[1]
        # Whoever changes the phase announces it, so silence towards Redis is silence towards the players.
        assert body["phase"] == "betting" and box.keys[PHASE] == "spinning", ("the phase went back", body["phase"], box.keys[PHASE])
        # Only in the last second of spinning does the one-second look ahead stop matching it.
        later(box, 59.2 - time.time() + json.loads(box.keys[CURRENT])["startedAt"] / 1000)
        assert page(one)[1]["phase"] == "spinning" and len(box.heard("EVAL")) == known, "repeated phase announcement"


def overtaken(program):
    """A visitor reads no phase, another announces spinning while the visitor still fetches bets."""
    with world(program) as (box, start), ThreadPoolExecutor(1) as pool, closing(Session()) as peer:
        one = start()
        stake(one)
        box.drop(PHASE)
        peer.ask("BEGIN; LOCK TABLE roulette_bets IN ACCESS EXCLUSIVE MODE;")
        job = pool.submit(page, one)
        waits()
        box.put(PHASE, "spinning", 70)
        peer.ask("COMMIT;")
        assert job.result()[0] == 200
        assert box.keys[PHASE] == "spinning", "slow page reversed the phase"


def late(program):
    """A bet at 54.5 seconds cannot leave five seconds to commit with a one-second clock difference."""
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
            time.sleep(begun + 2.4 * number - time.monotonic())
            assert not job.done(), job.result()
            holder.ask("COMMIT;")
        status, body = job.result()
        assert status == 400 and body["error"]["code"] == "BETTING_CLOSED", ("late bet saved", status, body)
        assert settled(round_) is None
        later(box, 10)
        number = page(one)[1]["result"]
        assert number is not None and settled(round_) == number, number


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


def absent(program):
    """Nobody is there for most of a day. Then every unpaid round of this day is paid, one with each tick, the oldest first."""
    with world(program) as (box, start):
        one, rounds = start(), []
        # In the end they are 25, 23, 13 and 3 hours old.
        for hours in 2, 10, 10, 3:
            rounds.append(stake(one))
            box.drop()
            later(box, hours * 3600)
        too_old, *rounds = rounds
        start(**CLOCK)
        eventually(lambda: all(settled(round_) is not None for round_ in rounds), message="an old round stays unpaid")
        paid = sql("SELECT id,extract(epoch FROM resolved_at) FROM roulette_rounds WHERE result IS NOT NULL ORDER BY resolved_at")
        assert [round_ for round_, _ in paid] == rounds, "not the oldest first"
        assert all(float(after[1]) - float(before[1]) > .5 for before, after in zip(paid, paid[1:])), paid
        assert settled(too_old) is None and RESOLVED not in box.keys


def away(program):
    """Without Redis the wheel waits, and everything else goes on."""
    with world(program, range(1, 5)) as (box, start):
        one = start()
        round_ = stake(one)
        box.close()
        for ask in (lambda: page(one)[:2], lambda: bet(one, 1)):
            begun = time.monotonic()
            status, body = ask()
            assert (status, body["error"]["code"]) == (503, "BUSY") and time.monotonic() - begun < 2, (status, body)
        assert one.ask("POST", "/api/v1/casino/exchange", player(4), {"turns": 10})[0] == 200
        assert sql("SELECT count(*) FROM roulette_rounds") == [["1"]]
        box.open()
        eventually(lambda: page(one)[0] == 200)
        later(box, 61)
        start(**CLOCK)
        eventually(lambda: settled(round_) is not None)


def bank_time(program, credit):
    with world(program) as (_, start):
        one, who = start(), player(2 if credit else 1)
        if credit:
            sql(f"INSERT INTO player_achievements(player_id,achievement_id,unlocked_at) VALUES ('{who}','explore_zones_3',now())")
        stamp = "(extract(epoch FROM last_regen_at)*1000)::bigint"
        [[last]] = sql(f"""UPDATE turn_banks SET current_turns=1000,regen_progress=0,last_regen_at=now()+interval '900 ms'
                          WHERE player_id='{who}' RETURNING {stamp}""")
        if credit:
            status, body, _ = one.ask("POST", "/api/v1/achievements/explore_zones_3/claim", who)
        else:
            status, body, _ = one.ask("POST", "/api/v1/casino/exchange", who, {"turns": 10})
        assert status == 200, body
        [[turns, saved]] = sql(f"SELECT current_turns,{stamp} FROM turn_banks WHERE player_id='{who}'")
        assert turns == ("2000" if credit else "990") and int(saved) >= int(last), ("bank went back", turns, int(saved) - int(last))


def rewind(program):
    """A clock 900 ms behind spends without moving the bank's starting time back."""
    bank_time(program, False)


def fast_clock(program):
    """A clock that ran hours ahead costs at most one more second after a spend."""
    with world(program) as (_, start):
        one, who = start(), player(1)
        sql(f"""UPDATE turn_banks SET current_turns=1000,regen_progress=0,last_regen_at=now()+interval '2 hours'
                WHERE player_id='{who}'""")
        assert one.ask("POST", "/api/v1/casino/exchange", who, {"turns": 10})[0] == 200
        assert sql(f"""SELECT current_turns FROM turn_banks WHERE player_id='{who}'
                       AND last_regen_at <= now()+interval '1 second'""") == [["990"]], "bank still hours ahead"


def credit(program):
    """The same clock credits a reward without reusing a second."""
    bank_time(program, True)


def replaced(one, table, target, path, who, body, error):
    """Another transaction replaces the target while this server still sees its old ID."""
    with ThreadPoolExecutor(1) as pool, closing(Session()) as peer:
        assert peer.ask(f"BEGIN; UPDATE {table} SET id=gen_random_uuid()::text WHERE id='{target}' RETURNING 1;") == ["1"]
        job = pool.submit(one.ask, "POST", path, who, body)
        waits()
        peer.ask("COMMIT;")
        status, answer, _ = job.result()
        assert status == 400 and answer["error"]["code"] == error, ("replaced twice", table, status, answer)


def daily(program):
    """The losing reroll neither adds a fourth daily nor uses the player's allowance."""
    with world(program, [610]) as (_, start):
        one, who = start(), player(610)
        sql(f"UPDATE players SET character_level=20 WHERE id='{who}'")
        status, board, _ = one.ask("GET", "/api/v1/quests", who)
        assert status == 200, board
        targets = [q["id"] for q in board["quests"] if q["cadence"] == "daily"]
        assert len(targets) == 3, board
        replaced(one, "player_quests", targets[0], f"/api/v1/quests/{targets[0]}/reroll", who, None, "QUEST_NOT_ACTIVE")
        assert sql(f"SELECT rerolls_used FROM player_quest_state WHERE player_id='{who}'") == [["0"]]
        assert one.ask("POST", f"/api/v1/quests/{targets[1]}/reroll", who)[0] == 200
        assert sql(f"SELECT count(*) FROM player_quests WHERE player_id='{who}' AND cadence='daily'") == [["3"]]


def contract(program):
    """A lost contract rolls back both the shop debit and the purchase record."""
    with world(program, [611]) as (_, start):
        one, who, item = start(), player(611), player(710)
        sql(f"""INSERT INTO guilds(id,name,tag,leader_id) VALUES ('reroll','Reroll','RRL','{who}');
                INSERT INTO guild_members(guild_id,player_id,role) VALUES ('reroll','{who}','leader');
                INSERT INTO player_quest_state(id,player_id,last_daily_reset,last_weekly_reset,quest_tokens)
                  VALUES ('buyer','{who}',now(),now(),40);
                INSERT INTO shop_items(id,key,name,description,cost,category,enabled,sort_order)
                  VALUES ('{item}','guild_contract_reroll','Reroll','New contract',20,'guild',true,1);
                INSERT INTO guild_contracts(id,guild_id,contract_key,target_value,status,reward_guild_xp,
                  reward_treasury_turns,reward_renown,week_started_at,expires_at)
                  SELECT id,'reroll',key,10,'active',500,5000,0,now(),now()+interval '7 days' FROM
                  (VALUES ('{player(711)}','kill_count'),('{player(712)}','craft_count'),('{player(713)}','gather_count')) c(id,key)""")
        path = "/api/v1/shop/purchase/" + item
        replaced(one, "guild_contracts", player(711), path, who, {"targetContractId": player(711)}, "INVALID_CONTRACT")
        assert sql("SELECT quest_tokens FROM player_quest_state WHERE id='buyer'") == [["40"]]
        assert sql(f"SELECT count(*) FROM player_shop_purchases WHERE player_id='{who}'") == [["0"]]
        status, answer, _ = one.ask("POST", path, who, {"targetContractId": player(712)})
        assert status == 200 and answer["newBalance"] == 20, answer
        assert sql("SELECT count(*) FROM guild_contracts WHERE guild_id='reroll'") == [["3"]]


def activation(program):
    """An original has read the empty active set and changed a different season, but has not committed."""
    with world(program, [97]) as (_, start), closing(Session()) as peer:
        one = start()
        sql("""UPDATE accounts SET role='admin' WHERE id='account-97';
               INSERT INTO seasons(id,name,status,starts_at,ends_at)
                 SELECT s,s,'upcoming',now(),now()+interval '1 day' FROM unnest(ARRAY['spring','summer']) s;
               INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
                 VALUES ('rat','Rat','town',8,8,1,2,1,3,4);
               INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,turn_cost,xp_reward,materials)
                 VALUES ('make','weaponsmithing',1,'starter_wayfinder_buckler',1,5,'[]')""")
        for name in ("spring", "summer"):
            status, answer, _ = one.ask("POST", f"/api/v1/admin/seasons/{name}/bootstrap", player(97))
            assert status == 200, answer
        assert not peer.ask("BEGIN ISOLATION LEVEL SERIALIZABLE; SELECT id FROM seasons WHERE status='active';")
        peer.ask("UPDATE seasons SET status='active' WHERE id='spring';")
        status, answer, _ = one.ask("POST", "/api/v1/admin/seasons/summer/activate", player(97))
        assert status == 200, answer
        result = peer.ask("\\set ON_ERROR_STOP off\nCOMMIT;\n\\echo :SQLSTATE")
        active = sql("SELECT id FROM seasons WHERE status='active'")
        sql("UPDATE seasons SET status='ended' WHERE status='active'")
        assert active == [["summer"]] and result[-1] == "40001", ("competing activations", active, result)


def register(one, name):
    status, body, _ = one.ask("POST", "/api/v1/auth/register", None, {"username": name, "email": name + "@example.invalid", "password": GOOD})
    assert status == 201, body
    return sql(f"SELECT account_id FROM players WHERE id='{body['player']['id']}'")[0][0]


def sign_in(one, turn, name, password):
    return one.ask("POST", "/api/v1/auth/login", None, {"email": name + "@example.invalid", "password": password},
                   headers={"x-forwarded-for": f"198.51.100.{turn}"})[0]


def signing(program):
    """Wrong passwords count on all servers together, in Redis, and without it in the table."""
    with world(program) as (box, start):
        both = start(), start()
        register(both[0], "sharedone")

        def login(turn, password):
            return sign_in(both[turn % 2], turn, "sharedone", password)
        for turn in (0, 10):
            assert [login(turn + i, WRONG) for i in range(5)] == [401] * 5
            assert [login(turn + i, GOOD) for i in (5, 6)] == [423, 423], turn
            assert sql("SELECT count(*) FROM rattle.attempts") == [["1" if turn else "0"]]
            box.drop()
            sql("DELETE FROM rattle.attempts")
            if turn:
                break
            assert login(7, GOOD) == 200
            assert (login(8, WRONG), login(9, GOOD)) == (401, 200)
            eventually(lambda: not box.keys)
            box.close()


def endless(program):
    """An original has stopped before it gave a count its end. Whoever asks here next gives it one, so nobody is locked out for good."""
    with world(program) as (box, start), certified() as path:
        one = start(RESEND_API_KEY="re_local_fixture", RESEND_URL="https://127.0.0.1:1/emails", SSL_CERT_FILE=path / "issuer.crt")
        key = "login:lockout:" + register(one, "sharedtwo")
        for turn, (password, answer) in enumerate(((GOOD, 423), (WRONG, 401))):
            box.drop()
            box.keys[key] = "5"
            assert sign_in(one, turn, "sharedtwo", password) == answer
            assert 890 < box.ends.get(key, 0) - time.time() <= 900, ("no end after", answer)
        later(box, 901)
        assert sign_in(one, 9, "sharedtwo", GOOD) == 200
        sql("UPDATE accounts SET email_verified=true WHERE email='sharedtwo@example.invalid'")
        letters = "password-reset:email:sharedtwo@example.invalid"
        box.keys[letters] = "3"
        assert one.ask("POST", "/api/v1/auth/forgot-password", None, {"email": "sharedtwo@example.invalid"})[0] == 200
        eventually(lambda: box.keys[letters] == "4")
        assert 3590 < box.ends.get(letters, 0) - time.time() <= 3600, "no end of the letters"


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


def finished():
    return sql("SELECT count(*)>0 AND count(*)=count(earned) FROM rattle.week_jobs") == [["t"]]


def work(start):
    """One server does its part of this Monday and stops."""
    one = start(**CLOCK)
    eventually(finished, 60)
    assert one.stop() == 0


class Week(NamedTuple):
    monday: int
    last_week: str
    ran: str
    lock: str


def first_scores(box, start):
    # Four timed jobs must fit before rollover. After it the original has fifteen minutes to go first.
    now = time.time_ns() // 1_000_000
    monday = now - (now - 4 * 86_400_000) % WEEK
    if monday + WEEK - now < 300_000:
        monday += WEEK
    if now < monday + 901_000:
        pause = (monday + 901_000 - now) / 1000
        print(f"  waiting {pause:.1f} seconds for Monday's job", flush=True)
        time.sleep(pause)
    last_week = f"TIMESTAMP 'epoch'+{(monday - WEEK) // 86_400_000}*INTERVAL '1 day'"
    day = time.strftime("%Y-%m-%d", time.gmtime(monday / 1000))
    ran, lock = (f"leaderboard:weekly_job_{key}:{day}" for key in ("ran", "lock"))
    sql("DELETE FROM player_crowns; DELETE FROM rattle.week_jobs; DELETE FROM rattle.week_scores; DELETE FROM rattle.cooldowns")
    box.put(ran, "1", 600)
    work(start)
    assert sql("SELECT count(*) FROM player_crowns") == [["0"]]
    return Week(monday, last_week, ran, lock)


def week_later(box, week):
    """A week passes, and five players gain something. This Monday comes again, and older crowns move out of its way."""
    box.drop(week.ran)
    sql(f"""DELETE FROM rattle.week_jobs; DELETE FROM rattle.cooldowns WHERE subject LIKE 'awards:crowns%';
            DELETE FROM rattle.week_scores WHERE monday<{week.monday};
            UPDATE rattle.week_scores SET monday=monday-{WEEK};
            UPDATE player_crowns SET week_start=week_start-interval '7 days'*(SELECT 10+count(DISTINCT week_start) FROM player_crowns)
            WHERE week_start>={week.last_week};
            UPDATE players SET character_xp=character_xp+1000*right(id,1)::int,character_level=character_level+right(id,1)::int
            WHERE id IN ({ids(map(player, range(1, 6)))})""")


def their_crown(week):
    sql(f"""INSERT INTO player_crowns(id,player_id,category,realm_id,rank,week_start,awarded_at) VALUES ('theirs','{player(1)}',
            'character_level','permanent',1,{week.last_week},now())""")


def mondays(program):
    """This server gives the crowns alone, and so the original has no marks on the next Monday. It runs first and gives none, and
    this server gives them again. After that the original has its new marks, and the crowns are its own."""
    def given():
        """The crowns for experience, the last week first."""
        weeks = {}
        for week, rank, who in sql("""SELECT week_start,rank,player_id FROM player_crowns WHERE category='character_xp' AND realm_id='permanent'
                                      ORDER BY 1 DESC,2"""):
            weeks.setdefault(week, []).append((rank, who))
        return list(weeks.values())
    want = [(str(i + 1), player(5 - i)) for i in range(3)]
    with world(program, range(1, 6)) as (box, start):
        week = first_scores(box, start)
        week_later(box, week)
        box.put(MARK, "start scores of an original", 600)
        work(start)
        assert given() == [want] and MARK not in box.keys, given()
        week_later(box, week)
        box.put(week.ran, "1", 600)
        box.put(MARK, "its new start scores", 600)
        work(start)
        assert given() == [want, want], ("not once in each week", given())
        assert MARK in box.keys and week.lock not in box.keys, box.keys
        week_later(box, week)
        box.put(week.ran, "1", 600)
        their_crown(week)
        work(start)
        assert given() == [want, want] and sql("SELECT count(*) FROM player_crowns WHERE week_start>now()-interval '30 days'") == [["1"]]
        assert MARK in box.keys, box.keys


def crowns(program):
    """Nobody decides about the week without Redis, and no category gets crowns twice, even if Redis has forgotten the first ones."""
    with world(program, range(1, 6)) as (box, start):
        week = first_scores(box, start)
        week_later(box, week)
        box.put(MARK, "start scores of an original", 600)
        box.plan("GET", "close")
        second = start(**CLOCK)
        eventually(lambda: box.heard("GET"))
        time.sleep(1)
        assert sql("SELECT count(*) FROM rattle.week_jobs") == [["0"]] and MARK in box.keys
        assert second.stop() == 0
        # Somebody has given one of the crowns, and nothing in Redis says so.
        their_crown(week)
        start(**CLOCK)
        eventually(finished, 60)
        got = sql("""SELECT category,rank,player_id FROM player_crowns WHERE category IN ('character_level','character_xp')
                     AND realm_id='permanent' ORDER BY 1,2""")
        assert got == [["character_level", "1", player(1)], *[["character_xp", str(i + 1), player(5 - i)] for i in range(3)]], got
        eventually(lambda: not box.keys)


def mixed_week(program, interrupt):
    with world(program, range(1, 6)) as (box, start):
        sql(f"""INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('winter','Winter','active',now(),now()+interval '1 day')
                ON CONFLICT (id) DO UPDATE SET status='active';
                UPDATE players SET season_id='winter' WHERE id='{player(5)}'""")
        try:
            week = first_scores(box, start)
            week_later(box, week)
            their_crown(week)
            box.put(week.ran, "1", 600)
            box.put(MARK, "new permanent scores", 600)
            if interrupt:
                # Hold the seasonal winner while the first server saves the plan and starts paying.
                with closing(Session()) as peer:
                    peer.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(5)}' FOR UPDATE;")
                    with started(program, SHARED_WORLD=1, REDIS_URL=box.url, ALLOW_INSECURE_REDIS=1, **CLOCK):
                        waits()
                        assert sql("SELECT 1 FROM rattle.week_jobs WHERE realm='winter' AND category='character_xp' AND earned IS NULL") == [["1"]]
                        assert week.lock not in box.keys
                    # Leaving started kills that server before the winner is released.
                box.drop(week.ran)
            work(start)
            got = sql(f"""SELECT realm_id,category,player_id FROM player_crowns WHERE week_start={week.last_week}
                          AND category IN ('character_level','character_xp') ORDER BY 1,2""")
            assert got == [["permanent", "character_level", player(1)], ["winter", "character_level", player(5)],
                           ["winter", "character_xp", player(5)]], ("crowns by realm", got)
            assert MARK in box.keys and week.lock not in box.keys
        finally:
            sql(f"""UPDATE players SET season_id=NULL WHERE id='{player(5)}';
                    UPDATE seasons SET status='ended' WHERE id='winter'""")


def seasonal(program):
    """An original crowned the permanent realm but had no mark for the season."""
    mixed_week(program, False)


def interrupted_week(program):
    """The realm decision must survive both the deciding server and the Redis completion flag."""
    mixed_week(program, True)


TESTS = (openers, draw, lost, stranger, ahead, overtaken, late, stuck, unheard, forgotten, absent, away, signing, endless, chatting,
         practice, rewind, credit, fast_clock, daily, contract, activation, crowns, mondays, seasonal, interrupted_week)


if __name__ == "__main__":
    run_tests(TESTS)
