"""What an action owes to a guild, in the closed box: alone, at the same moment and with a lost COMMIT.

    settle.py [CASE...]

Most cases give settle_trial one action per line. It runs them with the shared services through the server's own
transaction worker. The cases `mine` and `site` ask the running server.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
import random
import subprocess
import sys
import time

from check import DATABASE, Proxy, Session, ids, player, receipts, server, soon, sql, turns, waits, warm_visit
import world

NOW = 1_781_697_600_000
CLOCK, OLD = "TIMESTAMP '2026-06-17 12:00:00'", "TIMESTAMP '2026-06-10 12:00:00'"
KINDS = ("boss_rounds", "craft_items", "craft_rare", "exploration_turns", "gather_actions", "kill_count", "kill_family", "pvp_wins")


def owes(who: str, **dues) -> dict:
    return {"id": who, **dues}


def act(*players: dict, at: int = NOW) -> dict:
    return {"at": at, "players": players}


def trial(*actions: dict, workers: int = 1, url: str = DATABASE) -> list[dict]:
    text = "\n".join(json.dumps(action) for action in actions)
    done = subprocess.run(["./bin/settle_trial", str(workers)], input=text, capture_output=True, text=True, timeout=100,
                          env={**os.environ, "DATABASE_URL": url})
    assert done.returncode == 0, done.stderr
    return [json.loads(line) for line in done.stdout.splitlines()]


def events(answer: dict) -> list[tuple[str, str]]:
    """Who gets what, in order: the achievement or the line in the chat."""
    assert answer.get("status") == 200, answer
    return [(m["to"], m["data"]["id"] if m["event"] == "achievement_unlocked" else m["data"]["message"]) for m in answer["live"]]


def guild(name: str, *members: str, level=1, xp=0, treasury=0, tax=0, contracts=()) -> str:
    """The first member leads. A contract has its kind, its count and its goal."""
    key = f"settle-{name}"
    sql(f"""INSERT INTO guilds(id,name,tag,leader_id,level,xp,treasury_turns,tax_rate)
        VALUES('{key}','Settle {name}','{name[-4:].upper()}','{members[0]}',{level},{xp},{treasury},{tax});""" + "".join(f"""
        INSERT INTO guild_members(guild_id,player_id,role,joined_at,last_active_at) VALUES('{key}','{who}','member',{OLD},{OLD});"""
        for who in members) + "".join(f"""
        INSERT INTO guild_contracts(id,guild_id,contract_key,current_value,target_value,reward_guild_xp,reward_treasury_turns,
            reward_renown,week_started_at,expires_at)
        VALUES(gen_random_uuid()::text,'{key}','{kind}',{current},{target},50,125,7,'2026-06-15','2026-06-22');"""
        for kind, current, target in contracts))
    return key


def zone(*people: str) -> None:
    sql(f"""INSERT INTO zones(id,name,zone_type,travel_cost) VALUES('settle-zone','Settle zone','wild',1) ON CONFLICT DO NOTHING;
            UPDATE players SET current_zone_id='settle-zone' WHERE id IN ({ids(people)});""")


def line(who: str, title: str) -> tuple[str, str]:
    return "chat:zone:settle-zone", f"Trial{int(who[-12:])} earned the achievement {title}."


def numbers(key: str) -> list[int]:
    """Level, experience, treasury and renown."""
    return [int(n) for n in sql(f"SELECT level,xp,treasury_turns,renown FROM guilds WHERE id='{key}'")[0]]


def contracts(key: str) -> dict[str, tuple[int, str]]:
    return {kind: (int(count), status) for kind, count, status in
            sql(f"SELECT contract_key,current_value,status FROM guild_contracts WHERE guild_id='{key}'")}


def log(key: str) -> list[list]:
    found = sql(f"SELECT event_type,message,coalesce(metadata::text,'null') FROM guild_logs WHERE guild_id='{key}' ORDER BY ctid")
    return [[event, text, json.loads(metadata)] for event, text, metadata in found]


def paid(key: str) -> list[list[str]]:
    return sql(f"""SELECT total_turns_contributed,weekly_turns_contributed,last_active_at FROM guild_members
        WHERE guild_id='{key}' ORDER BY player_id COLLATE "C\"""")


def unlocked(*people: str) -> list[list[str]]:
    names = ",".join(f"'{who}'" for who in people)
    return sql(f"SELECT player_id,achievement_id FROM player_achievements WHERE player_id IN ({names}) ORDER BY ctid")


def deadlocks() -> int:
    return int(sql("SELECT deadlocks FROM pg_stat_database WHERE datname=current_database()")[0][0])


def done(kind: str, title: str) -> list:
    return ["contract_completed", f'Contract "{title}" completed! +50 Guild XP, +125 treasury turns, +7 renown',
            {"contractKey": kind, "rewardXp": 50, "rewardTreasury": 125, "rewardRenown": 7}]


def finish():
    """The recording contracts/finish-gathering. The first member speaks, and within a minute the second one finishes."""
    b, a = player(621), player(622)
    zone(a, b)
    key = guild("ways", a, b, contracts=[(kind, 0, 2 if kind == "gather_actions" else 1000) for kind in KINDS])
    mined = {"counters": [["totalGatheringActions", 10]], "contracts": [["gather_actions", 1]]}
    one, = trial(act(owes(a, **mined)))
    assert events(one) == [(a, "gather_total_10"), line(a, "Prospector")], one
    assert (numbers(key), contracts(key)["gather_actions"], log(key)) == ([1, 0, 0, 0], (1, "active"), [])
    two, = trial(act(owes(b, contracts=[["gather_actions", 1]]), at=NOW + 59_000))
    assert events(two) == [(b, "guild_contracts_1"), line(b, "Contract Worker"), (a, "guild_contracts_1")], two
    end = (numbers(key), contracts(key), log(key))
    assert end[0] == [1, 50, 125, 7] and end[2] == [done("gather_actions", "Resource Gatherer")], end
    assert end[1] == {kind: (2, "completed") if kind == "gather_actions" else (0, "active") for kind in KINDS}, end
    three, = trial(act(owes(a, contracts=[["gather_actions", 1]]), at=NOW + 59_000))
    assert events(three) == [] and (numbers(key), contracts(key), log(key)) == end, three
    assert unlocked(a, b) == [[a, "gather_total_10"], [b, "guild_contracts_1"], [a, "guild_contracts_1"]]
    assert sql(f"""SELECT player_id,turns_spent,result FROM activity_logs WHERE player_id IN ('{a}','{b}') ORDER BY ctid""") == [
        [a, "0", '{"title": "Prospector", "achievementId": "gather_total_10"}'],
        [b, "0", '{"title": "Contract Worker", "achievementId": "guild_contracts_1"}'],
        [a, "0", '{"title": "Contract Worker", "achievementId": "guild_contracts_1"}']]
    assert sql("SELECT actor_player_id,subject_name,expires_at-created_at FROM chat_activities ORDER BY ctid") == [
        [a, "Prospector", "2 days"], [b, "Contract Worker", "2 days"]]
    print("ok finish-gathering: one reward, both members unlock it, one stays silent within the minute")


def refused_news():
    """A failed chat activity cannot unsend the private unlock or cancel the guild settlement."""
    from rounds import refuse_insert

    who = player(663)
    zone(who)
    key = guild("mute", who, contracts=[("pvp_wins", 0, 1)])
    before = sql("SELECT count(*) FROM chat_messages")
    with refuse_insert("chat_activities"):
        answer, = trial(act(owes(who, contracts=[["pvp_wins", 1]])))
    assert events(answer) == [(who, "guild_contracts_1")], answer
    assert unlocked(who) == [[who, "guild_contracts_1"]] and numbers(key) == [1, 50, 125, 7]
    assert sql("SELECT count(*) FROM chat_messages") == before
    assert sql(f"SELECT count(*) FROM rattle.cooldowns WHERE subject='chat_activity:{who}:achievement'") == [["0"]]


def rise():
    """The second of three kills finishes a contract, and its reward raises the guild."""
    a, b, c = player(633), player(632), player(631)
    key = guild("rise", a, b, c, level=4, xp=1200, contracts=[("kill_count", 998, 1000), ("kill_family", 0, 1000)])
    answer, = trial(act(owes(a, xp=3, contracts=[["kill_count", 1], ["kill_family", 1]] * 3)))
    # Level 4 needs 1,212 points.
    assert numbers(key) == [5, 41, 125, 7], numbers(key)
    assert contracts(key) == {"kill_count": (1000, "completed"), "kill_family": (3, "active")}, contracts(key)
    assert log(key) == [done("kill_count", "Mob Slayer"), ["guild_level_up", "Guild reached level 5", None]], log(key)
    assert events(answer) == [(who, badge) for who in (c, b, a) for badge in ("guild_level_5", "guild_contracts_1")], answer
    print("ok a finished contract raises the guild, everybody gets both achievements, later kills don't count")


def vault():
    """The treasury has room for two turns. The first payer gets the credit, the second one loses the tax."""
    a, b = player(635), player(636)
    key = guild("vault", a, b, level=10, treasury=349_998, tax=10)
    answer, = trial(act(owes(a, turns=57), owes(b, turns=57)))
    assert events(answer) == [] and numbers(key) == [10, 0, 350_000, 0], numbers(key)
    assert paid(key) == [["2", "2", "2026-06-17 12:00:00"], ["0", "0", "2026-06-10 12:00:00"]], paid(key)
    trial(act(owes(a, turns=9)), act(owes(b, turns=57)))
    assert numbers(key) == [10, 0, 350_000, 0] and paid(key)[0][0] == "2" and log(key) == []
    print("ok a full treasury takes what fits, and a tax below one turn writes nothing")


def alone():
    """Without a guild there is nothing to write and nothing to say."""
    who = player(637)
    zone(who)
    answer, = trial(act(owes(who, turns=100, xp=1, contracts=[[kind, 5] for kind in KINDS])))
    assert answer == {"status": 200, "live": []} and unlocked(who) == [], answer
    print("ok no guild")


def fifth():
    """A new member brings 50 points and lets everybody check the size of the guild."""
    people = [player(n) for n in range(641, 646)]
    key = guild("fifth", *people)
    answer, = trial(act(owes(people[-1], xp=50, joined=True)))
    assert numbers(key) == [1, 50, 0, 0] and events(answer) == [(who, "guild_members_5") for who in people], answer
    print("ok the fifth member")


def same():
    """Both members wait for the guild. The second one has to see the count of the first one."""
    a, b = player(647), player(648)
    key = guild("same", a, b, tax=10, contracts=[("kill_count", 1, 3)])
    other = Session()
    other.ask(f"BEGIN; SELECT id FROM guilds WHERE id='{key}' FOR NO KEY UPDATE;")
    kill = {"turns": 50, "xp": 1, "contracts": [["kill_count", 1]]}
    with ThreadPoolExecutor(1) as pool:
        both = pool.submit(trial, act(owes(a, **kill)), act(owes(b, **kill)), workers=2)
        waits(2)
        other.ask("COMMIT;")
        other.close()
        answers = both.result()
    assert numbers(key) == [1, 52, 135, 7] and contracts(key) == {"kill_count": (3, "completed")}, (numbers(key), contracts(key))
    assert log(key) == [done("kill_count", "Mob Slayer")] and [row[0] for row in paid(key)] == ["5", "5"], log(key)
    assert sorted(len(events(answer)) for answer in answers) == [0, 2], answers
    print("ok two members at the same moment: no count, point or turn is lost")


def crowd():
    """Twelve members with five actions each on eight connections."""
    people = [player(n) for n in range(651, 663)]
    key = guild("crowd", *people, tax=10, contracts=[("gather_actions", 0, 45), ("kill_count", 0, 10_000)])
    actions = [act(owes(who, turns=40, xp=2, contracts=[["gather_actions", 1], ["kill_count", 3]])) for who in people * 5]
    random.Random(7).shuffle(actions)
    before, start = receipts(), time.monotonic()
    answers = trial(*actions, workers=8)
    # Sixty times 2 points and 4 turns, once 50 points and 125 turns. Level 1 needs 100 points.
    assert numbers(key) == [2, 70, 365, 7], numbers(key)
    assert contracts(key) == {"gather_actions": (45, "completed"), "kill_count": (180, "active")}, contracts(key)
    assert [row[0] for row in paid(key)] == ["20"] * 12 and receipts() == before + 60
    assert sorted(entry[0] for entry in log(key)) == ["contract_completed", "guild_level_up"], log(key)
    assert sorted(len(events(answer)) for answer in answers) == [0] * 59 + [12] and len(unlocked(*people)) == 12
    print(f"ok sixty actions of twelve members in {time.monotonic() - start:.1f} s, all sums right")


def cross():
    """A member's own action has just spoken and waits for the guild. Whoever has the guild announces for this member too."""
    a, b = player(671), player(672)
    zone(a, b)
    key = guild("cross", a, b, contracts=[("pvp_wins", 0, 1)])
    before = deadlocks()
    other = Session()
    # The winner's settlement stops at this row, with the guild in its hands.
    other.ask(f"BEGIN; INSERT INTO player_achievements(player_id,achievement_id) VALUES('{b}','guild_contracts_1');")
    with ThreadPoolExecutor(2) as pool:
        winner = pool.submit(trial, act(owes(b, contracts=[["pvp_wins", 1]])))
        waits(1)
        own = pool.submit(trial, act(owes(a, counters=[["totalBetsPlaced", 1]], xp=1)))
        waits(2)
        other.ask("ROLLBACK;")
        other.close()
        (won,), (bet,) = winner.result(), own.result()
    assert events(won) == [(a, "guild_contracts_1"), (b, "guild_contracts_1"), line(b, "Contract Worker")], won
    assert events(bet) == [(a, "casino_first_bet"), line(a, "Feeling Lucky")], bet
    assert numbers(key) == [1, 51, 125, 7] and deadlocks() == before
    print("ok an announcement never waits for the member who is waiting for the guild")


def lost():
    """The connection breaks before the COMMIT, after it and long before it arrives."""
    for i, plan in enumerate(("before", "after", "late")):
        who = player(681 + i)
        key = guild(f"lost{i}", who, tax=10, contracts=[("craft_items", 1, 3)])
        proxy, before = Proxy(), receipts()
        proxy.plan = plan
        answer, = trial(act(owes(who, turns=50, xp=1, contracts=[["craft_items", 2]])), url=proxy.url)
        assert proxy.plan is None, "nothing was cut"
        assert numbers(key) == [1, 51, 130, 7] and contracts(key) == {"craft_items": (3, "completed")}, (plan, numbers(key))
        assert log(key) == [done("craft_items", "Master Crafter")] and paid(key)[0][0] == "5", plan
        assert events(answer) == [(who, "guild_contracts_1")] and unlocked(who) == [[who, "guild_contracts_1"]], (plan, answer)
        assert receipts() == before + 1, plan
        print(f"ok lost COMMIT ({plan}): one settlement, one receipt, one message")


def left():
    """A tax for a guild without this player is never lost silently, and an unknown contract is a mistake."""
    who = player(690)
    key, before = guild("left", who, tax=10), receipts()
    answers = trial(act(owes(who, guild="settle-gone", turns=100)), act(owes(who, xp=5, contracts=[["zone_travel", 1]])))
    assert answers == [{"failure": "Busy replan"}, {"failure": "Broken row"}], answers
    assert numbers(key) == [1, 0, 0, 0] and receipts() == before
    print("ok another guild's tax and an unknown contract change nothing")


def removed():
    """A member is removed, or the guild ends, while an action of this member waits for the guild. The action starts over and
    owes this guild nothing."""
    def fight(n, tax, gone):
        a, b = player(n), player(n + 1)
        key = guild(f"removed{n}", a, b, tax=tax, contracts=[("kill_count", 0, 1)])
        other = Session()
        other.ask(f"BEGIN; SELECT id FROM guilds WHERE id='{key}' FOR NO KEY UPDATE;")
        with ThreadPoolExecutor(1) as pool:
            action = pool.submit(trial, act(owes(b, turns=100, xp=1, contracts=[["kill_count", 1]])))
            waits()
            other.ask(f"DELETE FROM {gone.format(b=b, key=key)}; COMMIT;")
            other.close()
            answer, = action.result()
        return key, events(answer), contracts(key), log(key), unlocked(a, b)

    kicked, ended = "guild_members WHERE player_id='{b}'", "guilds WHERE id='{key}'"
    for n, tax in ((713, 10), (715, 0)):
        key, *rest = fight(n, tax, kicked)
        assert numbers(key) == [1, 0, 0, 0] and rest == [[], {"kill_count": (0, "active")}, [], []], (tax, numbers(key), rest)
    for n, tax in ((717, 10), (719, 0)):
        _, *rest = fight(n, tax, ended)
        assert rest == [[], {}, [], []], (tax, rest)
    print("ok a member removed at the same moment, or a guild that ends: nothing for the old guild")


def moved():
    """A member changes the guild while an action of this member waits for the old one. The points go to the new guild, and
    only behind its lock, because somebody else changes it at the same moment."""
    who = player(721)
    old, new = guild("moved-from", who, player(722)), guild("moved-to", player(723))
    here, there = Session(), Session()
    here.ask(f"BEGIN; SELECT id FROM guilds WHERE id='{old}' FOR NO KEY UPDATE;")
    there.ask(f"BEGIN; UPDATE guilds SET xp=xp+7 WHERE id='{new}';")
    with ThreadPoolExecutor(1) as pool:
        action = pool.submit(trial, act(owes(who, xp=5)))
        waits()
        pid, = there.ask("SELECT pg_backend_pid();")
        here.ask(f"UPDATE guild_members SET guild_id='{new}' WHERE player_id='{who}'; COMMIT;")
        soon(f"SELECT count(*) FROM pg_stat_activity WHERE {int(pid)}=ANY(pg_blocking_pids(pid))", [["1"]])
        there.ask("COMMIT;")
        answer, = action.result()
    here.close()
    there.close()
    assert events(answer) == [] and (numbers(old), numbers(new)) == ([1, 0, 0, 0], [1, 12, 0, 0]), (answer, numbers(old), numbers(new))
    print("ok a member who changed the guild at the same moment: the points for the new guild, and no lost ones")


def party():
    """Players of two guilds in one action, and at the same moment two others with the guilds in the opposite order."""
    a, b, c, d, e = (player(n) for n in range(691, 696))
    goals = [("boss_rounds", 0, 1000)]
    east, west = guild("east", a, d, tax=10, contracts=goals), guild("west", b, c, tax=10, contracts=goals)
    before = deadlocks()
    fight = {"turns": 30, "xp": 10, "contracts": [["boss_rounds", 1]]}
    there, back = act(owes(a, **fight), owes(b, **fight)), act(owes(c, **fight), owes(d, **fight))
    assert all(answer == {"status": 200, "live": []} for answer in trial(*[there, back] * 20, workers=2))
    # Forty times 10 points. Level 1 needs 100 and level 2 needs 348.
    for key in (east, west):
        assert numbers(key) == [2, 300, 120, 0] and contracts(key) == {"boss_rounds": (40, "active")}, (key, numbers(key))
    assert deadlocks() == before
    trial(act(*[owes(who, **fight) for who in (d, e, a)]))
    assert numbers(east) == [2, 310, 126, 0] and contracts(east) == {"boss_rounds": (42, "active")}, numbers(east)
    assert numbers(west) == [2, 300, 120, 0]
    print("ok a party of two guilds: points once per guild, tax and contracts per player, no deadlock")


def expeditions():
    east, west = guild("room", player(711)), guild("raid", player(712))
    before = deadlocks()
    clear = {"at": NOW, "expeditions": [[west, 25], [east, 100], [east, 125]]}
    reverse = {"at": NOW, "expeditions": [[east, 25], [west, 100]]}
    assert trial(clear) == [{"status": 200, "live": []}]
    assert numbers(east) == [1, 225, 0, 0] and not log(east)
    assert all(r == {"status": 200, "live": []} for r in trial(*[clear, reverse] * 4, workers=2))
    assert numbers(east) == [1, 1225, 0, 0] and numbers(west) == [1, 525, 0, 0]
    assert deadlocks() == before
    assert trial({"at": NOW, "expeditions": [[east, 25], ["zzz-missing", 25]]}) == [{"failure": "Broken row"}]
    assert numbers(east) == [1, 1225, 0, 0] and not log(east)
    print("ok room and completion XP, no level change, ordered guild locks, rollback on missing guild")


def mine():
    """The whole route: two members at the same moment, then a broken connection at COMMIT."""
    world.meadow()
    a, b = world.A, world.B
    key = guild("mine", a, b, tax=10, contracts=[("gather_actions", 0, 1000)])

    def dig(one, who):
        return one.ask("POST", "/api/v1/gathering/mine", who, {"playerNodeId": player(220 if who == a else 221), "turns": 60})

    with server("./standstill", WORKERS=4) as one:
        results = world.together(one, dig)
    proxy = Proxy()
    with server("./standstill", proxy.url, WORKERS=2) as one:
        # Otherwise the cut hits the COMMIT of the player's first visit.
        warm_visit(one, a)
        for plan in ("before", "after"):
            before, proxy.plan = receipts(), plan
            status, data, _ = dig(one, a)
            assert status == 200 and proxy.plan is None and receipts() == before + 1, (plan, status, data)
            results.append(data)
    actions, tax = sum(r["results"]["actions"] for r in results), sum(r["tax"]["amount"] for r in results)
    assert contracts(key) == {"gather_actions": (actions, "active")} and numbers(key) == [1, 0, tax, 0], (actions, tax, numbers(key))
    assert sum(int(row[0]) for row in paid(key)) == tax > 0
    assert turns(a) + turns(b) == 20_000 - sum(r["turns"]["spent"] for r in results)
    print(f"ok six times mining: {actions} actions and {tax} turns of tax, each exactly once")


def site():
    """A cleared site over HTTP. Its victims count for the contracts, but the guild gets no point for them.

    The fight looks its monsters up in the game's own list, so this zone and this mouse have their real names."""
    who, wood, mouse, nest = player(696), *(f"49b2bb4e-feed-4000-8000-{n:012}" for n in (1, 2, 3))
    key = guild("site", who, tax=10, contracts=[("kill_count", 0, 1000), ("kill_family", 4, 5)])
    mobs = [{"slot": n, "room": 1, "mobTemplateId": mouse, "role": "trash", "status": "alive", "prefix": None} for n in (0, 1)]
    sql(f"""
        INSERT INTO zones(id,name,zone_type,travel_cost) VALUES('{wood}','Forest Edge','wilderness',1);
        INSERT INTO mob_families(id,name,site_noun_small,site_noun_medium,site_noun_large)
            VALUES('settle-rodents','Rodents','Nest','Nest','Nest');
        INSERT INTO mob_templates(id,name,zone_id,hp,accuracy,defence,evasion,damage_min,damage_max,xp_reward)
            VALUES('{mouse}','Field Mouse','{wood}',8,8,1,2,1,3,4);
        INSERT INTO player_skills(id,player_id,skill_type,last_xp_reset_at) VALUES('settle-melee','{who}','melee',{CLOCK});
        UPDATE players SET current_zone_id='{wood}',attributes='{{"strength":40}}',last_hp_regen_at={CLOCK} WHERE id='{who}';
        INSERT INTO encounter_sites(id,player_id,zone_id,mob_family_id,name,size,mobs,discovered_at,total_rooms)
            VALUES('{nest}','{who}','{wood}','settle-rodents','Nest','small','{json.dumps({"mobs": mobs})}',{CLOCK},1);""")
    with server("./standstill", WORKERS=2) as one:
        status, data, _ = one.ask("POST", f"/api/v1/combat/sites/{nest}/auto-resolve", who, {})
    assert status == 200 and data["outcome"] == "site_cleared", (status, data)
    assert contracts(key) == {"kill_count": (2, "active"), "kill_family": (6, "completed")}, contracts(key)
    assert numbers(key) == [1, 50, 125, 7] and log(key) == [done("kill_family", "Family Hunter")], (numbers(key), log(key))
    assert [who, "guild_contracts_1"] in unlocked(who) and paid(key)[0][0] == "0"
    print("ok a cleared site: two victims for each contract, one reward, no point and no tax")


if __name__ == "__main__":
    cases = {case.__name__: case for case in (finish, rise, vault, alone, fifth, same, crowd, cross, lost, left, removed, moved, party,
                                              expeditions, refused_news, mine, site)}
    for name in sys.argv[1:] or cases:
        cases[name]()
