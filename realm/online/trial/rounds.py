"""Real-database trials for shared/events and parts/rounds.

    rounds.py SERVER [NAME...]
"""
from __future__ import annotations

import subprocess
import sys

from concurrent.futures import ThreadPoolExecutor
from check import Proxy, receipts, server, sql, token
import rows


def events(_program):
    names = rows.tables()
    rows.load(names)
    player_id = sql("SELECT id FROM players ORDER BY id LIMIT 1;")[0][0]
    zone_id = sql("SELECT id FROM zones WHERE zone_type = 'wild' ORDER BY id LIMIT 1;")[0][0]
    # Point the player at a nonexistent encounter site so check_activity must clear it.
    sql(f"UPDATE players SET active_encounter_site_id = '00000000-0000-4000-8000-00000000dead' WHERE id = '{player_id}';")
    run = subprocess.run(["./bin/events_trial", player_id, zone_id], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stderr
    stale = sql(f"SELECT active_encounter_site_id FROM players WHERE id = '{player_id}';")[0][0]
    assert stale == "", f"expected cleared site lockout, got {stale!r}"
    chat_count = int(sql("SELECT count(*) FROM chat_messages;")[0][0])
    assert chat_count == 4, f"expected 4 system messages (2 spawn + 2 expire), got {chat_count}"
    print("  events service passed spawn, caps, effects, cancel, expire, messages and lockout cleanup")


def shop(program):
    rows.load(rows.tables())
    sql("""INSERT INTO item_templates(id,name,item_type,slot,tier,base_stats,required_level,max_durability,stackable,set_id)
        VALUES(gen_random_uuid()::text,'Vanguard Cuirass','armor','chest',1,'{"defence":18,"maxHp":50}',1,100,false,'vanguard');""")
    actors = sql("SELECT id,account_id FROM players WHERE NOT is_bot ORDER BY id LIMIT 2")
    assert len(actors) == 2
    a, b = (actor[0] for actor in actors)
    sql(f"""UPDATE players SET expedition_tokens=120,
        current_zone_id=(SELECT id FROM zones WHERE zone_type='town' LIMIT 1) WHERE id IN ('{a}','{b}');""")
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=4) as s:
        for player, account in actors:
            s.tokens[player] = token(player, accountId=account)

        def buy(who):
            status, body, _ = s.ask("POST", "/api/v1/expedition/shop/purchase", who, {"itemId": "vanguard_chest"})
            if status != 200:
                assert status == 400 and body["error"]["code"] == "INSUFFICIENT_TOKENS", (status, body)
            else:
                assert body["tokensRemaining"] == 0 and body["item"]["isSoulbound"]
            return status

        with ThreadPoolExecutor(6) as pool:
            outcomes = list(pool.map(buy, [a, b, a, b, a, b]))
        assert outcomes.count(200) == 2
        for who in (a, b):
            totals = sql(f"""SELECT p.expedition_tokens,count(i.id) FROM players p
                LEFT JOIN items i ON p.id=i.owner_id AND i.is_soulbound
                WHERE p.id='{who}' GROUP BY p.id;""")
            assert totals == [["0", "1"]], totals
        for cut in ("before", "after"):
            sql(f"UPDATE players SET expedition_tokens=120 WHERE id='{a}';")
            before = receipts()
            count = int(sql(f"SELECT count(*) FROM items WHERE owner_id='{a}';")[0][0])
            proxy.plan = cut
            assert buy(a) == 200 and proxy.plan is None
            assert receipts() == before + 1
            assert int(sql(f"SELECT count(*) FROM items WHERE owner_id='{a}';")[0][0]) == count + 1
            assert sql(f"SELECT expedition_tokens FROM players WHERE id='{a}';") == [["0"]]
    print("  shop passed simultaneous purchases and lost COMMIT before and after")


TESTS = {"events": events, "shop": shop}


def main():
    program = sys.argv[1]
    selected = sys.argv[2:] or list(TESTS)
    for name in selected:
        print(f"trial {name}")
        TESTS[name](program)


if __name__ == "__main__":
    main()
