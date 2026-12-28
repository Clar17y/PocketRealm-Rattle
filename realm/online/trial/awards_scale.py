"""Check 28 boards, season end (end), or two complete Monday jobs (weekly)."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import subprocess
import sys
from time import monotonic

from check import Session, player, server, sql, token, waits

MONDAY = 1_781_481_600_000
SKILLS = ("melee ranged magic mining foraging woodcutting refining tanning weaving weaponsmithing "
          "armorsmithing leatherworking tailoring alchemy").split()
EXPECTED = {
    "character_level": 17, "character_xp": 2417, "total_skill_level": 105,
    "total_kills": 731, "boss_damage": 52, "casino_profit": 39, "casino_wagered": 70,
    "pvp_rating": 1211, "pvp_best_rating": 1259, "pvp_wins": 13, "pvp_win_streak": 3,
    "guild_level": 4, "guild_renown": 77, "guild_members": 2,
    **{"skill_"+name: i for i, name in enumerate(SKILLS, 1)},
}


def populate(n, ending):
    sql(f"""
        INSERT INTO accounts(id,email,password_hash)
        SELECT 'account-'||i,'player'||i||'@example.invalid','disabled' FROM generate_series(1001,{n}) i;
        UPDATE players SET character_level=17,character_xp=2417;
        INSERT INTO players(id,username,account_id,character_level,character_xp)
        SELECT '49b2bb4e-beef-4000-8000-'||lpad(i::text,12,'0'),'Trial'||i,'account-'||i,17,2417
        FROM generate_series(1001,{n}) i;
    """)
    # Load independent tables in parallel. Bound the size of each SQL call.
    batches = []
    for first in range(1, n+1, 2500):
        batches.append(f"""
        INSERT INTO player_skills(id,player_id,skill_type,level,xp)
        SELECT id||skill,id,skill,n,n*100 FROM players CROSS JOIN
            unnest(string_to_array('{" ".join(SKILLS)}',' ')) WITH ORDINALITY skills(skill,n)
        WHERE id BETWEEN '{player(first)}' AND '{player(first+2499)}';
        """)
    batches.append("""
        INSERT INTO pvp_ratings(id,player_id,rating,best_rating,wins,win_streak,updated_at)
        SELECT id,id,1211,1259,13,3,now() FROM players;
    """)
    sql("""
        INSERT INTO zones(id,name,description,zone_type,travel_cost,is_starter) VALUES('z','Meadow','desc','wild',100,true);
        INSERT INTO mob_templates(id,name,zone_id,level,hp,accuracy,defence,magic_defence,evasion,
                                  damage_min,damage_max,xp_reward,encounter_weight,spell_pattern)
        VALUES('mob','Mouse','z',1,10,1,1,1,1,1,2,5,10,'[]');
        INSERT INTO world_events(id,type,title,description,effect_type,effect_value) VALUES('e','boss','Test','Test','boss',1);
        INSERT INTO boss_encounters(id,event_id,mob_template_id,current_hp,max_hp,base_hp) VALUES('b','e','mob',1,1,1);
    """)
    batches.append("""
        INSERT INTO player_bestiary(player_id,mob_template_id,kills) SELECT id,'mob',731 FROM players;
        INSERT INTO boss_participants(id,encounter_id,player_id,round_number,turns_committed,total_damage,current_hp)
        SELECT id||n,'b',id,n,200,damage,90 FROM players CROSS JOIN (VALUES (1,15),(2,37)) r(n,damage);
    """)
    batches.append("""
        INSERT INTO roulette_rounds(id) VALUES('r');
        INSERT INTO roulette_bets(id,round_id,player_id,bet_type,bet_value,amount,payout)
        SELECT id||amount,'r',id,'red','red',amount,payout FROM players CROSS JOIN (VALUES (50,109),(20,0),(80,NULL)) b(amount,payout);
    """)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(sql, batches))
    assert sql("SELECT count(*) FROM players") == [[str(n)]]
    if ending:
        return
    sql(f"""
        INSERT INTO guilds(id,name,tag,leader_id,level,xp,treasury_turns,renown)
        VALUES('g','Test','TST','{player(1)}',4,0,1000,77);
        INSERT INTO guild_members(guild_id,player_id,role) VALUES('g','{player(1)}','leader'),('g','{player(2)}','member');
        INSERT INTO player_crowns(id,player_id,category,realm_id,rank,week_start)
        SELECT id,id,'character_level','permanent',1,'2026-06-01' FROM players;
        ANALYZE;
    """)


def clock(now, events):
    start = monotonic()
    subprocess.run(["bin/awards_trial", str(now), str(events)], check=True)
    print("weekly job", now, round(monotonic()-start, 3), "s", flush=True)


def simultaneous(s):
    # Force overlap even when a category takes just a few milliseconds.
    gate = Barrier(9)
    def ranking(i):
        gate.wait(timeout=3)
        return s.ask("GET", "/api/v1/leaderboard/"+("crowns", "public-summary", "character_level")[i%3])
    def ordinary():
        status, body, elapsed = s.ask("GET", "/api/v1/turns", player(4))
        assert status == 200, (status, body)
        return elapsed
    ordinary()
    alone = ordinary()
    with ThreadPoolExecutor(9) as pool:
        lock = Session()
        try:
            lock.ask("BEGIN; LOCK TABLE player_crowns IN ACCESS EXCLUSIVE MODE;")
            reads = [pool.submit(ranking, i) for i in range(8)]
            gate.wait(timeout=3)
            waits()
            busy = pool.submit(ordinary).result(timeout=1)
            waiting = sql("SELECT count(*) FROM pg_locks WHERE relation='player_crowns'::regclass AND NOT granted")
            assert waiting == [["1"]], waiting
            assert busy < alone+0.1, (alone, busy)
        finally:
            lock.close()
        assert [read.result()[0] for read in reads] == [200]*8
    print("8 ranking reads, one worker waiting, ordinary action alone / busy ms", 1000*alone, 1000*busy)


def measure(s, n, weekly):
    def get(path, viewer=None):
        st, body, elapsed = s.ask("GET", "/api/v1/leaderboard/"+path, viewer)
        assert st == 200, (path, st, body)
        print(path, round(elapsed*1000, 1), "ms", flush=True)
        return body

    print(n, "characters", flush=True)
    cats = get("categories")
    assert {c["slug"] for g in cats["groups"] for c in g["categories"]} == EXPECTED.keys()
    for slug, score in EXPECTED.items():
        page = get(slug, player(n//2))
        guild = slug.startswith("guild_")
        assert page["totalPlayers"] == (1 if guild else n), (slug, page)
        assert [e["score"] for e in page["entries"]] == [score]*(1 if guild else 25), (slug, page)
        if not guild:
            assert page["myRank"]["rank"] == n//2+1 and page["myRank"]["score"] == score, page
    public = get("character_xp")
    assert public["myRank"] is None and all("playerId" not in e and "isAdmin" not in e for e in public["entries"])
    for slug in ("character_xp", "crowns"):
        mid = get(slug+"?around_me=true", player(n//4))
        assert len(mid["entries"]) == 25 and mid["totalPlayers"] == n
        assert mid["entries"][12]["rank"] == mid["myRank"]["rank"], mid
    if weekly:
        clock(MONDAY, 0)
        assert sql("SELECT count(*) FROM rattle.week_scores") == [[str(n*25+3)]]
    else:
        # Replay the five baselines these HTTP requests consume. Keep the two full
        # Monday jobs in the separate weekly stress run.
        sql(f"""
            INSERT INTO rattle.week_scores(monday,realm,category,id,points,bot)
            SELECT {MONDAY},'permanent',category,id,points,false FROM players CROSS JOIN
                (VALUES ('character_level',2417),('character_xp',2417),('total_kills',731),
                        ('pvp_rating',1211),('casino_profit',39)) b(category,points);
        """)
    sql("UPDATE players SET character_xp=character_xp+1")
    assert get("character_level?period=weekly")["totalPlayers"] == n
    summary = get("public-summary")
    assert len(summary["crownCollectors"]) == 3 and summary["weeklyLeaders"][0]["score"] == 1, summary
    if n == 1000:
        # The comparison clock has not moved. Without kept pages neither response may be stale.
        sql(f"UPDATE players SET character_xp=2419 WHERE id='{player(1)}'")
        assert get("character_xp")["entries"][0]["score"] == 2419
        assert get("public-summary")["weeklyLeaders"][0]["score"] == 2
        sql(f"UPDATE players SET character_xp=2418 WHERE id='{player(1)}'")
        simultaneous(s)
    if weekly:
        clock(MONDAY+604_800_000, 1)
        assert sql("SELECT count(*) FROM player_crowns WHERE week_start='2026-06-15'") == [["10"]]


def as_admin(s):
    """The administrator of the seasons here. The account needs the role too."""
    s.tokens[player(97)] = token(player(97), accountId="account-97")


def short_season(member):
    """A season that ends right now, with an administrator to end it and the member that `member` adds."""
    sql(f"""
        INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES('short','Short','active',now()-interval '1 day',now());
        UPDATE accounts SET role='admin' WHERE id='account-97';
        {member}
    """)


def end_season(program, n):
    sql("""
        INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('big','Final','active',now()-interval '1 day',now());
        UPDATE accounts SET role='admin' WHERE id='account-97';
        UPDATE players SET season_id='big';
        ANALYZE;
        CREATE FUNCTION slow_board() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN PERFORM pg_sleep(0.25); RETURN NULL; END $$;
        CREATE TRIGGER hold_board BEFORE INSERT ON rattle.season_board FOR EACH STATEMENT EXECUTE FUNCTION slow_board();
    """)
    remaining = 25
    path = "/api/v1/admin/seasons/big/"
    for portion in range(26):
        with server(program) as s:
            as_admin(s)
            s.tokens[player(1)] = token(player(1), accountId="account-1", seasonId="big")
            if portion:
                status, body, _ = s.ask("POST", "/api/v1/casino/exchange", player(1), {"turns": 10})
                assert status in (403, 503) and body["error"]["code"] in ("SEASON_ENDED", "SEASON_STATE_UNAVAILABLE"), body
                assert s.ask("POST", path+"evaluate-rewards", player(97))[0] == 400
            st, reply, elapsed = s.ask("POST", path+"end", player(97))
            assert st == 200, (st, reply)
            left = reply.get("categoriesRemaining", 0)
            print("end", portion, "remaining", left, "seconds", elapsed, flush=True)
            assert 0 <= left < remaining, reply
            assert sql("SELECT status FROM seasons WHERE id='big'") == [["ending" if left else "ended"]]
            assert sql("""SELECT count(DISTINCT category),count(*) FROM rattle.season_board
                          WHERE season_id='big' AND place>0""") == [[str(25-left), str(n*(25-left))]]
            if not portion:
                assert left, "fixture did not force a second request"
                sql("DROP TRIGGER hold_board ON rattle.season_board; UPDATE players SET character_level=18")
            if not left:
                break
            remaining = left
    assert left == 0
    assert sql("SELECT min(score),max(score) FROM rattle.season_board WHERE category='character_level'") == [["17","17"]]
    assert sql("SELECT count(*) FROM activity_logs WHERE result->>'action'='end_season'") == [["1"]]


if __name__ == "__main__":
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
    mode = sys.argv[3] if len(sys.argv) > 3 else "pages"
    assert mode in ("pages", "weekly", "end"), mode
    try:
        populate(n, mode == "end")
    except subprocess.TimeoutExpired:
        raise RuntimeError("scale fixture setup exceeded the SQL timeout") from None
    program = str(Path(sys.argv[1]).absolute().with_name("standstill"))
    if mode == "end":
        end_season(program, n)
    else:
        # Measure calculations, not kept pages.
        with server(program, RANKING_SECONDS=0) as app:
            measure(app, n, mode == "weekly")
