"""Closed database trial for projections, coupled debits and concurrent users."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

from check import player, put, receipts, server, sql, turns

NOW = "TIMESTAMP '2026-06-17 12:00:00'"
THEN = "TIMESTAMP '2000-01-01'"


def read(s, who, path):
    status, body, _ = s.ask("GET", "/api/v1/" + path, who)
    assert status == 200, (path, status, body)
    return body


def absence(s):
    who = player(501)
    put(who, 1, 99, THEN)
    sql(f"""UPDATE players SET current_hp=1,current_stamina=0,current_mana=0,
        last_hp_regen_at={THEN},last_stamina_regen_at={THEN},last_mana_regen_at={THEN} WHERE id='{who}'""")
    assert read(s, who, "turns")["currentTurns"] == 64_800
    assert read(s, who, "hp")["currentHp"] == 100
    pools = read(s, who, "resources")
    assert (pools["stamina"]["current"], pools["mana"]["current"]) == (103, 53)
    assert turns(who) == 1
    put(who, 100_000, 99, NOW)
    sql(f"UPDATE players SET current_hp=1000 WHERE id='{who}'")
    bank = read(s, who, "turns")
    assert bank["currentTurns"] == 64_800 and bank["timeToCapMs"] is None
    status, body, _ = s.ask("POST", "/api/v1/hp/rest", who, {"turns": 10})
    assert status == 400 and body["error"]["code"] == "FULLY_RESTED", body
    assert turns(who) == 100_000
    assert sql(f"SELECT current_hp,current_stamina,current_mana FROM players WHERE id='{who}'") == [["1000", "0", "0"]]
    print("ok long absence and over-cap reads, refusal leaves raw values intact")


def expiry(s):
    who = player(502)
    for offset, current in [(1, 102), (0, 101), (-1, 101)]:
        sql(f"UPDATE accounts SET premium_expires_at={NOW}+({offset})*INTERVAL '1 ms' WHERE id='account-502'")
        put(who, 100, 90, NOW + " - INTERVAL '1 second'")
        assert read(s, who, "turns")["currentTurns"] == current
        status, body, _ = s.spend(who, 1)
        assert status == 200 and body["previousTurns"] == current and turns(who) == current - 1, body
        part = 0 if offset > 0 else 90
        assert sql(f"SELECT regen_progress FROM turn_banks WHERE player_id='{who}'") == [[str(part)]]
    print("ok premium one millisecond before expiry, at expiry and afterwards")


def concurrent(s):
    a, b = player(503), player(505)
    put(a, 1_000, 0, NOW)
    put(b, 1_000, 0, NOW)
    before = receipts()
    jobs = [(a, i % 5 + 1) for i in range(60)] + [(b, 7)] * 8
    with ThreadPoolExecutor(24) as pool:
        replies = [pool.submit(s.spend, who, cost) for who, cost in jobs]
        seen = {a: [], b: []}
        for (who, cost), reply in zip(jobs, replies):
            status, body, _ = reply.result()
            assert status == 200 and body["spent"] == cost, body
            seen[who].append((body["previousTurns"], body["currentTurns"], cost))
    for who, chain in seen.items():
        balance = 1_000
        for old, new, cost in sorted(chain, reverse=True):
            assert old == balance and old - new == cost
            balance = new
        assert balance == turns(who) == read(s, who, "turns")["currentTurns"]
    assert receipts() == before + len(jobs)
    print("ok 60 and 8 concurrent debits, every receipt and both balances")


def recovery(s):
    who = player(507)
    put(who, 200, 0, NOW)
    sql(f"""UPDATE players SET current_hp=0,is_recovering=true,recovery_cost=75,last_hp_regen_at={THEN},
        current_stamina=0,current_mana=0,last_stamina_regen_at={NOW},last_mana_regen_at={NOW} WHERE id='{who}'""")
    assert read(s, who, "hp")["currentHp"] == 0
    with ThreadPoolExecutor(2) as pool:
        replies = [pool.submit(s.ask, "POST", "/api/v1/hp/recover", who, {}) for _ in range(2)]
        answers = sorted((r.result()[:2] for r in replies), key=lambda r: r[0])
    success, refusal = answers
    assert success[0] == 200 and success[1]["currentHp"] == 25, success
    assert refusal[0] == 400 and refusal[1]["error"]["code"] == "NOT_RECOVERING", refusal
    assert turns(who) == 125
    status, body, _ = s.ask("POST", "/api/v1/hp/rest", who, {"turns": 100})
    assert status == 200 and body["turnsSpent"] == 38 and turns(who) == 87, body
    assert sql(f"SELECT current_hp,current_stamina,current_mana FROM players WHERE id='{who}'") == [["100", "103", "53"]]
    assert sql(f"SELECT sum(turns_spent) FROM activity_logs WHERE player_id='{who}'") == [["113"]]
    print("ok one recovery, one refusal, all pools rested with one debit")


if __name__ == "__main__":
    with server(str(Path(sys.argv[1]).absolute().with_name("standstill"))) as service:
        absence(service)
        expiry(service)
        concurrent(service)
        recovery(service)
