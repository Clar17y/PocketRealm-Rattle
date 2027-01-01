"""Extra measurements for the hosting guide. Run beside statements.py in a fresh trial database."""
from pathlib import Path

import office
from check import recording, server, sql, token
from rows import load, tables
from statements import Meter, newer, prepare


def report(label, meter):
    assert meter.total == meter.completed > 0, (label, meter.total, meter.completed)
    print(f"| {label} | {meter.total} | {meter.held} | {meter.rows} |", flush=True)
    return meter.total


def warm(app, who):
    # Complete the first visit and a second trip through the single worker before counting.
    for _ in range(2):
        assert app.ask("GET", "/api/v1/turns", who)[0] == 200


def merges(meter):
    office.seed()
    with server("./standstill", meter.url, WORKERS=1) as app:
        office.client(app)
        warm(app, office.ADMIN)
        totals = []
        for count in (1, 2, 3):
            key = f"near{count}"
            sql(f"""
                INSERT INTO seasons(id,name,status,starts_at,ends_at)
                VALUES ('{key}','Near {count}','ended',now()-interval '1 day',now());
                INSERT INTO players(id,account_id,season_id,username,gold)
                SELECT '{key}'||i,'account-'||i,'{key}','Near{count}User'||i,3 FROM generate_series(1,{count}) i;
            """)
            path = office.SEASONS + "/" + key
            office.post(app, path + "/evaluate-rewards")
            meter.reset()
            result = office.post(app, path + "/merge")
            assert result["merged"] == count and not result["errors"], result
            assert sql(f"SELECT count(*) FROM season_archives WHERE season_id='{key}'") == [[str(count)]]
            totals.append(report(f"merge {count}", meter))
        assert totals[2] - totals[1] == totals[1] - totals[0] > 0, totals


def rounds(meter):
    names = tables()
    actor = recording("players")["users"]["a"]
    who = actor["id"]
    load(names)
    newer(names)
    with server("./standstill", meter.url, WORKERS=1) as app:
        app.tokens[who] = token(who, accountId=actor["accountId"], username=actor["username"])
        warm(app, who)
        # The server looks for the tables of the templates until it has found them.
        assert app.ask("GET", "/api/v1/templates/active", who)[0] == 200
        # Where everybody has automatic renewal, each fighter also pays for the next round and gets a place in it.
        for count, again in ((40, False), (64, False), (40, True), (64, True)):
            request, _ = prepare(names, "boss 40", "bossfall", "finish-wolf-1-resolve", who)
            if count == 64:
                sql("""INSERT INTO boss_participants(id,encounter_id,player_id,round_number,turns_committed,current_hp)
                       SELECT p.id,b.id,p.id,1,200,100 FROM players p CROSS JOIN boss_encounters b
                       WHERE p.is_bot ORDER BY p.id COLLATE "C" LIMIT 24 OFFSET 38""")
            if again:
                sql("UPDATE boss_participants SET auto_sign_up=true; UPDATE turn_banks SET current_turns=1000")
            meter.reset()
            status, result, _ = app.ask(request["method"], request["url"], who, request.get("body"), headers=request["headers"])
            assert status == 200 and result["encounter"]["roundNumber"] == 1, status
            places = sql("SELECT round_number,count(*) FROM boss_participants GROUP BY 1 ORDER BY 1")
            assert places == [["1", str(count)]] + [["2", str(count)]] * again, places
            report(f"boss {count} renewed" if again else f"boss {count}", meter)
        request, _ = prepare(names, "expedition 5", "conquest", "clear-room-1", who)
        sql("""INSERT INTO guild_expedition_members(id,expedition_id,player_id,current_hp,max_hp,
                   current_stamina,max_stamina,current_mana,max_mana)
               SELECT p.id,e.id,p.id,504,504,160,160,110,110 FROM players p CROSS JOIN guild_expeditions e
               WHERE p.is_bot ORDER BY p.id COLLATE "C" LIMIT 59 OFFSET 3""")
        assert sql("SELECT count(*) FROM guild_expedition_members") == [["64"]]
        meter.reset()
        status, result, elapsed = app.ask(request["method"], request["url"], who, request.get("body"), headers=request["headers"])
        assert status == 200 and result["success"], (status, elapsed, meter.total)
        assert (result["currentRoom"], result["roundNumber"]) == (1, 0), "expected a clear on the first round"
        report("expedition 64", meter)


if __name__ == "__main__":
    assert sql("SELECT current_database()") == [["pocketrealm_parity"]]
    for measure in (merges, rounds):
        meter = Meter()
        meter.reset()
        measure(meter)
