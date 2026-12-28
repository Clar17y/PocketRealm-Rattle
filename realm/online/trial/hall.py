"""Closed database trials for service tax and part hall.

Covers what recordings do not show:
- direct transaction checks of the tax service
- one player firing simultaneous guild creations and project contributions
- multiple players racing upgrades, project turns (player + guild), and taxed rests with sum checks
- lost database connections during COMMIT (before, after, late) for the most expensive actions:
  guild founding (50,000 player turns) and specialization respec (500,000 treasury turns)
- two requests that meet at one guild through two servers, in both orders

    hall.py SERVER [NAME...]
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import re
import subprocess
import sys

from check import (Proxy, Session, ids, player, put, put_many, receipts, run_tests, server, sql, standstill, turns, turns_many,
                   waits, warm_visit)
from settle import deadlocks

NOW = "TIMESTAMP '2026-06-17 12:00:00'"
OLD = "TIMESTAMP '2026-06-10 12:00:00'"
GUILD = "11111111-1111-4111-8111-111111111111"


def cleanup_guild(guild_id: str, players: list[str] = ()):
    sql(f"""
        DELETE FROM guild_logs WHERE guild_id = '{guild_id}';
        DELETE FROM guild_upgrades WHERE guild_id = '{guild_id}';
        DELETE FROM guild_project_contributions WHERE project_id IN (SELECT id FROM guild_projects WHERE guild_id = '{guild_id}');
        DELETE FROM guild_projects WHERE guild_id = '{guild_id}';
        DELETE FROM guild_contracts WHERE guild_id = '{guild_id}';
        DELETE FROM guild_join_requests WHERE guild_id = '{guild_id}';
        DELETE FROM guild_members WHERE guild_id = '{guild_id}';
        DELETE FROM guilds WHERE id = '{guild_id}';
    """)
    if players:
        sql(f"""
            DELETE FROM player_achievements WHERE player_id IN ({ids(players)});
            DELETE FROM activity_logs WHERE player_id IN ({ids(players)});
        """)


def test_tax_service(standstill: str):
    alice, bob, carol, dave = player(1), player(2), player(3), player(4)
    put_many([alice, bob, carol, dave], 10_000, 0, NOW)
    cleanup_guild(GUILD, [alice, bob, carol])
    sql(f"""
        INSERT INTO guilds (id, name, tag, leader_id, level, xp, tax_rate, specialization, treasury_turns, created_at)
        VALUES ('{GUILD}', 'Tax Trial', 'TAX', '{alice}', 10, 0, 10, 'warfare', 0, {OLD});
        INSERT INTO guild_members (guild_id, player_id, role, joined_at, last_active_at)
        VALUES
            ('{GUILD}', '{alice}', 'leader', {OLD}, {NOW}),
            ('{GUILD}', '{bob}', 'officer', {OLD}, {NOW}),
            ('{GUILD}', '{carol}', 'member', {OLD}, {OLD});
        INSERT INTO guild_upgrades (id, guild_id, upgrade_type, tier, activated_at, expires_at, activated_by)
        VALUES
            ('22222222-2222-4222-8222-222222222221', '{GUILD}', 'xp_boost', 1, {NOW}, {NOW} + INTERVAL '2 hours', '{alice}'),
            ('22222222-2222-4222-8222-222222222222', '{GUILD}', 'gathering_yield', 10, {NOW}, {NOW} + INTERVAL '2 hours', '{alice}'),
            ('22222222-2222-4222-8222-222222222223', '{GUILD}', 'iron_skin', 1, {OLD}, {OLD} + INTERVAL '2 hours', '{alice}');
        INSERT INTO guild_projects (id, guild_id, project_key, turns_contributed, materials_progress, status, started_at, completed_at)
        VALUES
            ('33333333-3333-4333-8333-333333333331', '{GUILD}', 'war_room', 150000, '{{}}'::jsonb, 'completed', {OLD}, {OLD}),
            ('33333333-3333-4333-8333-333333333332', '{GUILD}', 'guild_forge', 150000, '{{}}'::jsonb, 'completed', {OLD}, {OLD}),
            ('33333333-3333-4333-8333-333333333333', '{GUILD}', 'advanced_forge', 500000, '{{}}'::jsonb, 'completed', {OLD}, {OLD});
    """)
    try:
        bin_trial = Path("bin/tax_trial")
        subprocess.run([str(bin_trial)], check=True, timeout=60)
        logs = sql(f"SELECT event_type, message FROM guild_logs WHERE guild_id = '{GUILD}' ORDER BY created_at;")
        assert ["trial_event", "Trial log"] in logs, logs
        print("ok tax_trial direct against real tables")

        sql(f"""
            UPDATE guilds SET level = 10, treasury_turns = 349998, tax_rate = 10 WHERE id = '{GUILD}';
            UPDATE guild_members SET total_turns_contributed = 0, weekly_turns_contributed = 0, last_active_at = {OLD}
            WHERE player_id = '{carol}';
            UPDATE players SET current_hp = 10, last_hp_regen_at = {NOW}, is_recovering = false,
                current_stamina = 10, last_stamina_regen_at = {NOW},
                current_mana = 10, last_mana_regen_at = {NOW} WHERE id = '{carol}';
        """)
        put(carol, 500, 0, NOW)
        with server(standstill, WORKERS=4) as s:
            check_guild_views(s, alice, bob, dave)
            check_strange_ids(s, alice, carol)
            status, body, _ = s.ask("POST", "/api/v1/hp/rest", carol, {"turns": 100})
            assert status == 200, (status, body)
            assert sql(f"SELECT treasury_turns FROM guilds WHERE id = '{GUILD}';") == [["350000"]]
            assert sql(f"SELECT total_turns_contributed, weekly_turns_contributed FROM guild_members WHERE player_id = '{carol}';") == [["2", "2"]]
            assert sql(f"SELECT last_active_at FROM guild_members WHERE player_id = '{carol}';") == [["2026-06-17 12:00:00"]]
        print("ok service tax through HTTP server against real tables")
    finally:
        cleanup_guild(GUILD, [alice, bob, carol])


def check_guild_views(s, member, officer, outsider):
    base = f"/api/v1/guild/{GUILD}"
    for query in ("_", "%25"):
        status, body, _ = s.ask("GET", "/api/v1/guild/search?query=" + query, member)
        assert status == 200 and body["total"] == 0, body
    for path, rows in (("/api/v1/guild/search", "guilds"), (base + "/log", "entries")):
        first = s.ask("GET", path, member)[1]
        assert first["page"] == 1 and first[rows], first
        for page in (2**32, 10**16):
            status, body, _ = s.ask("GET", f"{path}?page={page}", member)
            assert (status, body) == (200, {rows: [], "total": first["total"], "page": page}), (path, status, body)
    project = base + "/projects/33333333-3333-4333-8333-333333333331/contribute/materials"
    status, body, _ = s.ask("POST", project, outsider, {"templateId": GUILD, "quantity": 3_000_000_000})
    assert status == 403 and body["error"]["code"] == "NOT_IN_GUILD", body
    for who, path, expected, code in [
        (outsider, f"{base}/log?page=0", 403, "NOT_IN_GUILD"),
        (member, f"{base}/log?page=0", 400, "VALIDATION_ERROR"),
        (member, "/api/v1/guild/other/log?page=0", 403, "NOT_IN_GUILD"),
        (member, "/api/v1/guild/other/log?page=1", 403, "NOT_IN_GUILD"),
        (outsider, f"{base}/contracts", 403, "NOT_IN_GUILD"),
    ]:
        status, body, _ = s.ask("GET", path, who)
        assert (status, body["error"]["code"]) == (expected, code), (path, status, body)
    print("ok guild log checks membership before invalid pages")

    # Two officers of the original can activate the same kind at once. It then shows the older of the two rows.
    older = "22222222-2222-4222-8222-222222222220"
    sql(f"""INSERT INTO guild_upgrades (id, guild_id, upgrade_type, tier, activated_at, expires_at, activated_by)
            VALUES ('{older}', '{GUILD}', 'xp_boost', 2, {NOW} - INTERVAL '1 hour', {NOW} + INTERVAL '1 hour', '{member}');""")
    status, body, _ = s.ask("GET", base + "/upgrades", member)
    assert status == 200 and len(body["active"]) == 3 and body["active"][-1]["id"] == older, (status, body)
    shown = {kind["key"]: kind["activeUpgrade"] for kind in body["available"]}
    assert shown["xp_boost"]["id"] == older and shown["gathering_yield"]["tier"] == 10 and shown["iron_skin"] is None, shown
    sql(f"DELETE FROM guild_upgrades WHERE id = '{older}';")
    print("ok the older of two live upgrades of the same kind is shown")

    sql(f"""INSERT INTO guild_contracts(id, guild_id, contract_key, target_value, week_started_at, expires_at)
            VALUES(gen_random_uuid()::text, '{GUILD}', 'kill_count', 10, '2026-06-08', '2026-06-15');""")
    path = f"{base}/contracts"
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(s.ask, "GET", path, who) for who in (member, officer)]
        offers = []
        for job in jobs:
            status, body, _ = job.result()
            assert status == 200 and len(body["contracts"]) == 3, (status, body)
            offers.append(sorted(body["contracts"], key=lambda c: c["contractKey"]))
    assert offers[0] == offers[1]
    assert sql(f"SELECT status, count(*) FROM guild_contracts WHERE guild_id = '{GUILD}' GROUP BY status ORDER BY status;") == [
        ["active", "3"], ["expired", "1"],
    ]
    assert sql(f"SELECT count(*) FROM guild_logs WHERE guild_id = '{GUILD}' AND event_type = 'contracts_generated';") == [["1"]]
    before = receipts()
    status, body, _ = s.ask("GET", path, member)
    assert status == 200 and body["contracts"] == offers[0], (status, body)
    assert receipts() == before
    print("ok concurrent weekly generation, expiry and read without a write receipt")


def check_strange_ids(s, leader, member):
    # The database refuses a text with a zero character. The rights of the sender are checked before it is asked.
    for who, method, path, status, code in [
        (member, "POST", f"{GUILD}/requests/x%00/accept", 403, "INSUFFICIENT_ROLE"),
        (leader, "POST", f"{GUILD}/requests/x%00/accept", 500, "INTERNAL_ERROR"),
        (leader, "DELETE", "x%00", 403, "WRONG_GUILD"),
        (leader, "POST", "x%00/leave", 400, "LEADER_CANNOT_LEAVE"),
        (member, "POST", "x%00/join", 400, "ALREADY_IN_GUILD"),
    ]:
        seen, body, _ = s.ask(method, f"/api/v1/guild/{path}", who)
        assert (seen, body["error"]["code"]) == (status, code), (path, seen, body)
    print("ok an ID that no row can have changes no refusal")


def test_one_player_simultaneous(standstill: str):
    who = player(601)
    sql(f"UPDATE players SET character_level = 25 WHERE id = '{who}';")
    put(who, 60_000, 0, NOW)
    created_id = None
    try:
        with server(standstill, WORKERS=4) as s, ThreadPoolExecutor(10) as pool:
            # 10 simultaneous guild creations by the same player: exactly 1 succeeds, 9 refused.
            jobs = [
                pool.submit(s.ask, "POST", "/api/v1/guild", who, {"name": f"SoloGuild{i}", "tag": f"SG{i}"})
                for i in range(10)
            ]
            results = [j.result() for j in jobs]
            ok = [r for r in results if r[0] == 201]
            bad = [r for r in results if r[0] == 400 and r[1]["error"]["code"] == "ALREADY_IN_GUILD"]
            assert len(ok) == 1 and len(bad) == 9, [(r[0], r[1]) for r in results]
            created_id = ok[0][1]["id"]
            assert turns(who) == 10_000, turns(who)

            # Start War Room, then fire 20 simultaneous player turn contributions of 100 each.
            st, proj, _ = s.ask("POST", f"/api/v1/guild/{created_id}/projects/start", who, {"projectKey": "war_room"})
            assert st == 201, (st, proj)
            pid = proj["id"]
            before = receipts()
            c_jobs = [
                pool.submit(
                    s.ask, "POST", f"/api/v1/guild/{created_id}/projects/{pid}/contribute/turns",
                    who, {"amount": 100, "source": "player"},
                )
                for _ in range(20)
            ]
            c_res = [j.result() for j in c_jobs]
            assert all(r[0] == 200 for r in c_res), [(r[0], r[1]) for r in c_res]
            assert turns(who) == 8_000, turns(who)
            assert sql(f"SELECT turns_contributed FROM guild_projects WHERE id = '{pid}';") == [["2000"]]
            assert sql(f"SELECT turns_contributed FROM guild_project_contributions WHERE project_id = '{pid}' AND player_id = '{who}';") == [["2000"]]
            assert receipts() == before + 20
            check_disband(s, pool, created_id, who)
        print("ok one player simultaneous creation and 20 project contributions")
    finally:
        if created_id:
            cleanup_guild(created_id, [who])


def check_disband(s, pool, gid, leader):
    sql(f"""INSERT INTO guild_expeditions(id,guild_id,tier,total_rooms,room_definitions,launched_by)
            VALUES ('pending','{gid}',1,1,'[]','{leader}')""")
    holder = Session()
    try:
        assert holder.ask("BEGIN; SELECT id FROM guild_expeditions WHERE id='pending' FOR UPDATE;") == ["pending"]
        job = pool.submit(s.ask, "DELETE", f"/api/v1/guild/{gid}", leader)
        waits()
        # A waiting cascade would already be holding the leader here.
        assert holder.ask(f"SELECT id FROM players WHERE id='{leader}' FOR UPDATE NOWAIT;") == [leader]
    finally:
        holder.close()
    assert job.result()[0] == 200
    assert sql("SELECT id FROM guild_expeditions WHERE id='pending'") == []
    print("ok disband waits for the expedition before locking its leader")


def test_many_players_simultaneous(standstill: str):
    members = [player(i) for i in range(602, 608)]
    leader = members[0]
    gid = "44444444-4444-4444-8444-444444444444"
    cleanup_guild(gid, members)
    put_many(members, 5_000, 0, NOW)
    roles = ",".join(f"('{gid}', '{m}', '{'leader' if m == leader else 'officer'}', {NOW}, {NOW})" for m in members)
    sql(f"""
        UPDATE players SET character_level = 25, current_hp = 10, last_hp_regen_at = {NOW}, is_recovering = false,
            current_stamina = 10, last_stamina_regen_at = {NOW}, current_mana = 10, last_mana_regen_at = {NOW}
            WHERE id IN ({ids(members)});
        INSERT INTO guilds (id, name, tag, leader_id, level, xp, tax_rate, treasury_turns, created_at)
        VALUES ('{gid}', 'Crowd Guild', 'CRWD', '{leader}', 1, 0, 10, 10000, {NOW});
        INSERT INTO guild_members (guild_id, player_id, role, joined_at, last_active_at) VALUES {roles};
    """)

    try:
        with server(standstill, WORKERS=6) as s, ThreadPoolExecutor(24) as pool:
            # 1. Four requests including a repeated key compete for two upgrades.
            keys = ["xp_boost", "gathering_yield", "iron_skin", "xp_boost"]
            u_jobs = [
                pool.submit(s.ask, "POST", f"/api/v1/guild/{gid}/upgrades/activate", members[i], {"upgradeKey": keys[i], "tier": 1})
                for i in range(4)
            ]
            u_res = [j.result() for j in u_jobs]
            ok_u = [r for r in u_res if r[0] == 200]
            assert len(ok_u) == 2, [(r[0], r[1]) for r in u_res]
            for status, body, _ in u_res:
                if status != 200:
                    assert status == 400 and body["error"]["code"] in ("INSUFFICIENT_TREASURY", "UPGRADE_ALREADY_ACTIVE"), body
            assert sql(f"SELECT treasury_turns FROM guilds WHERE id = '{gid}';") == [["0"]]
            assert sql(f"SELECT count(*) FROM guild_upgrades WHERE guild_id = '{gid}';") == [["2"]]

            # 2. Start War Room, set treasury to 1,000, race player turns + guild turns concurrently.
            st, proj, _ = s.ask("POST", f"/api/v1/guild/{gid}/projects/start", leader, {"projectKey": "war_room"})
            assert st == 201, (st, proj)
            pid = proj["id"]
            sql(f"UPDATE guilds SET treasury_turns = 1000 WHERE id = '{gid}';")

            p_jobs = [
                pool.submit(
                    s.ask, "POST", f"/api/v1/guild/{gid}/projects/{pid}/contribute/turns",
                    m, {"amount": 100, "source": "player"},
                )
                for m in members for _ in range(5)
            ]
            g_jobs = [
                pool.submit(
                    s.ask, "POST", f"/api/v1/guild/{gid}/projects/{pid}/contribute/turns",
                    members[i], {"amount": 400, "source": "guild"},
                )
                for i in range(4)
            ]
            p_res = [j.result() for j in p_jobs]
            g_res = [j.result() for j in g_jobs]
            assert all(r[0] == 200 for r in p_res), [(r[0], r[1]) for r in p_res]
            ok_g = [r for r in g_res if r[0] == 200]
            bad_g = [r for r in g_res if r[0] == 400 and r[1]["error"]["code"] == "INSUFFICIENT_GUILD_TURNS"]
            assert len(ok_g) == 2 and len(bad_g) == 2, [(r[0], r[1]) for r in g_res]

            # Check every single sum at the end!
            proj_total = int(sql(f"SELECT turns_contributed FROM guild_projects WHERE id = '{pid}';")[0][0])
            contrib_sum = int(sql(f"SELECT sum(turns_contributed) FROM guild_project_contributions WHERE project_id = '{pid}';")[0][0])
            treasury_left = int(sql(f"SELECT treasury_turns FROM guilds WHERE id = '{gid}';")[0][0])
            assert contrib_sum == len(members) * 500 == 3_000, contrib_sum
            assert treasury_left == 200, treasury_left
            assert proj_total == contrib_sum + 800 == 3_800, proj_total
            assert turns_many(members) == dict.fromkeys(members, 4_500)

            # 3. Six members rest concurrently under 10% guild tax: treasury delta == sum of member contributions.
            rest_jobs = [pool.submit(s.ask, "POST", "/api/v1/hp/rest", m, {"turns": 100}) for m in members]
            rest_res = [j.result() for j in rest_jobs]
            assert all(r[0] == 200 for r in rest_res), [(r[0], r[1]) for r in rest_res]
            contrib_total = int(sql(f"SELECT sum(total_turns_contributed) FROM guild_members WHERE guild_id = '{gid}';")[0][0])
            treasury_after = int(sql(f"SELECT treasury_turns FROM guilds WHERE id = '{gid}';")[0][0])
            assert contrib_total > 0 and treasury_after == 200 + contrib_total, (contrib_total, treasury_after)
            print("ok 6 players simultaneous upgrades, project turns and taxed rests, all sums exact")
            check_project_finish(s, pool, gid, pid, leader, members[1])
    finally:
        cleanup_guild(gid, members)


def check_project_finish(s, pool, gid, pid, member, officer):
    """Both sources offer more than i32::MAX for the last 37 turns. Only the winning source pays."""
    sql(f"""
        UPDATE guilds SET level = 10, xp = 0, treasury_turns = 37 WHERE id = '{gid}';
        UPDATE guild_projects SET turns_contributed = 149963, materials_progress = '{{"leather":750,"plank":500}}'
        WHERE id = '{pid}';
        UPDATE guild_project_contributions SET turns_contributed = 49963
        WHERE project_id = '{pid}' AND player_id = '{member}';
    """)
    before = turns(member)
    path = f"/api/v1/guild/{gid}/projects/{pid}/contribute/turns"
    jobs = [pool.submit(s.ask, "POST", path, who, {"amount": 3_000_000_000, "source": source})
            for who, source in [(member, "player"), (officer, "guild")]]
    results = [job.result() for job in jobs]
    assert sorted(status for status, _, _ in results) == [200, 404], results
    for status, body, _ in results:
        if status == 200:
            assert body["status"] == "completed" and body["turnsContributed"] == 150_000 and body["completedAt"], body
        else:
            assert body["error"]["code"] == "PROJECT_NOT_ACTIVE", body
    personal = 37 if results[0][0] == 200 else 0
    assert turns(member) == before - personal
    assert sql(f"""SELECT g.treasury_turns, g.xp, p.turns_contributed, p.status, c.turns_contributed
                   FROM guilds g JOIN guild_projects p ON p.guild_id = g.id
                   JOIN guild_project_contributions c ON c.project_id = p.id
                   WHERE p.id = '{pid}' AND c.player_id = '{member}';""") == [
        [str(personal), "500", "150000", "completed", str(49_963 + personal)]
    ]
    assert sql(f"SELECT count(*) FROM guild_logs WHERE guild_id = '{gid}' AND event_type = 'project_completed';") == [["1"]]
    print("ok competing War Room completion, one clipped debit, one XP award and one log")


def test_competing_acceptances(standstill: str):
    applicant = player(620)
    guilds = []
    try:
        with server(standstill, WORKERS=4) as s, ThreadPoolExecutor(2) as pool:
            jobs = []
            for i in (1, 2):
                leader = player(620 + i)
                gid = sql(f"""INSERT INTO guilds(id, name, tag, leader_id, recruitment_mode)
                    VALUES(gen_random_uuid()::text, 'Invite {i}', 'IV{i}', '{leader}', 'request_to_join') RETURNING id;""")[0][0]
                guilds.append((gid, leader))
                sql(f"INSERT INTO guild_members(guild_id, player_id, role) VALUES('{gid}', '{leader}', 'leader');")
                request = sql(f"""INSERT INTO guild_join_requests(id, guild_id, player_id)
                    VALUES(gen_random_uuid()::text, '{gid}', '{applicant}') RETURNING id;""")[0][0]
                jobs.append((leader, f"/api/v1/guild/{gid}/requests/{request}/accept"))
            before = receipts()
            pending = [pool.submit(s.ask, "POST", path, who) for who, path in jobs]
            responses = [job.result() for job in pending]
            assert sorted(r[0] for r in responses) == [200, 400], responses
            for (gid, _), (status, body, _) in zip(guilds, responses):
                if status == 400:
                    assert body["error"]["code"] == "ALREADY_IN_GUILD", body
                expected = ["accepted", "50", "1"] if status == 200 else ["rejected", "0", "0"]
                assert sql(f"""SELECT r.status, g.xp, count(m.player_id) FROM guild_join_requests r
                    JOIN guilds g ON g.id = r.guild_id
                    LEFT JOIN guild_members m ON m.guild_id = g.id AND m.player_id = r.player_id
                    WHERE r.guild_id = '{gid}' GROUP BY r.status, g.xp;""") == [expected]
            assert receipts() == before + 2
        print("ok competing acceptances save one membership, one XP award and the losing rejection")
    finally:
        for gid, leader in guilds:
            cleanup_guild(gid, [leader, applicant])


def test_lost_commit_expensive(standstill: str):
    # 1. Lost COMMIT on guild founding (50,000 player turns) for before, after, late.
    proxy = Proxy()
    created_ids = []
    founders = [player(610), player(611), player(612)]
    try:
        sql(f"UPDATE players SET character_level = 25 WHERE id IN ({ids(founders)});")
        put_many(founders, 50_000, 0, NOW)
        with server(standstill, proxy.url, WORKERS=2) as s:
            for idx, plan in enumerate(("before", "after", "late")):
                who = founders[idx]
                warm_visit(s, who)
                before = receipts()
                proxy.plan = plan
                status, body, _ = s.ask("POST", "/api/v1/guild", who, {"name": f"CommitGuild{idx}", "tag": f"CG{idx}"})
                assert proxy.plan is None, f"proxy did not cut on {plan}"
                assert status == 201 and body["name"] == f"CommitGuild{idx}", (plan, status, body)
                created_ids.append(body["id"])
                assert turns(who) == 0, (plan, turns(who))
                assert receipts() == before + 1, (plan, receipts() - before)
        print("ok lost COMMIT (before/after/late) on guild founding (50,000 turns)")

        # 2. Lost COMMIT on specialization respec (500,000 treasury turns — most expensive hall action).
        proxy2 = Proxy()
        with server(standstill, proxy2.url, WORKERS=2) as s:
            for idx, plan in enumerate(("before", "after", "late")):
                gid = created_ids[idx]
                who = founders[idx]
                sql(f"UPDATE guilds SET level = 10, specialization = 'warfare', treasury_turns = 500000 WHERE id = '{gid}';")
                warm_visit(s, who)
                before = receipts()
                proxy2.plan = plan
                status, body, _ = s.ask("POST", f"/api/v1/guild/{gid}/specialization/respec", who, {"path": "industry"})
                assert proxy2.plan is None, f"proxy did not cut on {plan}"
                assert status == 200 and body["specialization"] == "industry" and body["treasuryTurns"] == 0, (plan, status, body)
                assert sql(f"SELECT specialization, treasury_turns FROM guilds WHERE id = '{gid}';") == [["industry", "0"]]
                assert sql(f"SELECT count(*) FROM guild_logs WHERE guild_id = '{gid}' AND event_type = 'specialization_respec';") == [["1"]]
                assert receipts() == before + 1, (plan, receipts() - before)
        print("ok lost COMMIT (before/after/late) on specialization respec (500,000 treasury turns)")
    finally:
        for gid in created_ids:
            cleanup_guild(gid)
        cleanup_guild(GUILD, founders)


LEADER, OFFICER, MEMBER, GUEST, FRIEND, *OTHERS = CREW = [player(i) for i in range(701, 713)]
HOUSE, PROJECT, REQUEST, LEATHER, PLANKS = (f"77777777-7777-4777-8777-77777777777{n}" for n in range(5))
PATH = f"/api/v1/guild/{HOUSE}"
GIVE = f"{PATH}/projects/{PROJECT}/contribute"

# The door is open for the guest. The friend has also asked, so the officer can let the friend in.
ASKS = {
    "join": ("POST", PATH + "/join", GUEST),
    "friend joins": ("POST", PATH + "/join", FRIEND),
    "accept friend": ("POST", f"{PATH}/requests/{REQUEST}/accept", OFFICER),
    "leave": ("POST", PATH + "/leave", MEMBER),
    "kick": ("POST", PATH + "/kick", OFFICER, {"targetId": MEMBER}),
    "crown": ("POST", PATH + "/transfer", LEADER, {"targetId": MEMBER}),
    "crown officer": ("POST", PATH + "/transfer", LEADER, {"targetId": OFFICER}),
    "demote": ("POST", PATH + "/demote", LEADER, {"targetId": OFFICER}),
    "disband": ("DELETE", PATH, LEADER),
    "member disbands": ("DELETE", PATH, MEMBER),
    "boost": ("POST", PATH + "/upgrades/activate", OFFICER, {"upgradeKey": "xp_boost", "tier": 1}),
    "rest": ("POST", "/api/v1/hp/rest", MEMBER, {"turns": 100}),
    "turns": ("POST", GIVE + "/turns", MEMBER, {"amount": 100, "source": "player"}),
    "leather": ("POST", GIVE + "/materials", MEMBER, {"templateId": LEATHER, "quantity": 20}),
    "more leather": ("POST", GIVE + "/materials", OFFICER, {"templateId": LEATHER, "quantity": 20}),
    "planks": ("POST", GIVE + "/materials", OFFICER, {"templateId": PLANKS, "quantity": 20}),
}


def build(missing=(1_000, 100, 100), others=()):
    """A guild with a leader, an officer, a member and others. Its War Room is short of so many turns, leather and planks."""
    short_turns, short_leather, short_planks = missing
    cleanup_guild(HOUSE, CREW)
    put_many(CREW, 1_000, 0, NOW)
    roles = {LEADER: "leader", OFFICER: "officer", **dict.fromkeys([MEMBER, *others], "member")}
    seats = ",".join(f"('{HOUSE}','{who}','{role}',{OLD},{OLD})" for who, role in roles.items())
    goods = ",".join(f"('{kind}{who}','{kind}','{who}',40,{OLD})" for kind in (LEATHER, PLANKS) for who in (OFFICER, MEMBER))
    sql(f"""
        UPDATE players SET character_level=10,current_hp=10,current_stamina=10,current_mana=10,is_recovering=false,
            last_hp_regen_at={NOW},last_stamina_regen_at={NOW},last_mana_regen_at={NOW} WHERE id IN ({ids(CREW)});
        INSERT INTO item_templates(id,name,item_type,stackable) VALUES
            ('{LEATHER}','Rat Leather','material',true),('{PLANKS}','Oak Plank','material',true) ON CONFLICT DO NOTHING;
        DELETE FROM items WHERE owner_id IN ({ids(CREW)});
        INSERT INTO items(id,template_id,owner_id,quantity,created_at) VALUES {goods};
        INSERT INTO guilds(id,name,tag,leader_id,recruitment_mode,tax_rate,treasury_turns,created_at)
            VALUES('{HOUSE}','Race','RACE','{LEADER}','open',10,5000,{OLD});
        INSERT INTO guild_members(guild_id,player_id,role,joined_at,last_active_at) VALUES {seats};
        INSERT INTO guild_join_requests(id,guild_id,player_id) VALUES('{REQUEST}','{HOUSE}','{FRIEND}');
        INSERT INTO guild_projects(id,guild_id,project_key,turns_contributed,materials_progress,started_at)
            VALUES('{PROJECT}','{HOUSE}','war_room',{150_000 - short_turns},
                '{{"leather":{750 - short_leather},"plank":{500 - short_planks}}}',{OLD});""")


def stored():
    """Every row that the requests above can change."""
    crew = ids(CREW)
    rows = sql(f"""
        SELECT 'guild',leader_id,level,xp,treasury_turns FROM guilds WHERE id='{HOUSE}';
        SELECT 'member',player_id,role,total_turns_contributed,weekly_turns_contributed,last_active_at
            FROM guild_members WHERE guild_id='{HOUSE}' ORDER BY player_id;
        SELECT 'request',status FROM guild_join_requests WHERE guild_id='{HOUSE}';
        SELECT 'upgrade',upgrade_type,tier,activated_by FROM guild_upgrades WHERE guild_id='{HOUSE}';
        SELECT 'project',status,turns_contributed,materials_progress,completed_at FROM guild_projects WHERE guild_id='{HOUSE}';
        SELECT 'gift',player_id,turns_contributed,materials_contributed
            FROM guild_project_contributions WHERE project_id='{PROJECT}' ORDER BY player_id;
        SELECT 'log',event_type,message FROM guild_logs WHERE guild_id='{HOUSE}' ORDER BY event_type,message;
        SELECT 'bank',player_id,current_turns FROM turn_banks WHERE player_id IN ({crew}) ORDER BY player_id;
        SELECT 'item',id,quantity FROM items WHERE owner_id IN ({crew}) ORDER BY id;
        SELECT 'pools',id,current_hp,current_stamina,current_mana FROM players WHERE id IN ({crew}) ORDER BY id;
        SELECT 'badge',player_id,achievement_id FROM player_achievements WHERE player_id IN ({crew}) ORDER BY 2,3;
        SELECT 'diary',player_id,activity_type,turns_spent,result FROM activity_logs WHERE player_id IN ({crew}) ORDER BY 2,3,5;""")
    house, leaders = ([row[1] for row in rows if row[0] == kind and (kind == "guild" or row[2] == "leader")]
                      for kind in ("guild", "member"))
    assert house == leaders, ("a guild needs exactly one leader", rows)
    return rows


def queue(servers, asks):
    return [one.ask(*ask) for one, ask in zip(servers, asks)]


def meet(servers, asks, row=f"guilds WHERE id='{HOUSE}'"):
    """The first request waits for this row and the second one behind it."""
    gate = Session()
    with ThreadPoolExecutor(len(asks)) as pool:
        try:
            gate.ask(f"BEGIN; SELECT id FROM {row} FOR NO KEY UPDATE;")
            jobs = []
            for one, ask in zip(servers, asks):
                jobs.append(pool.submit(one.ask, *ask))
                waits(len(jobs))
            gate.ask("COMMIT;")
        finally:
            gate.close()
    return [job.result() for job in jobs]


@contextmanager
def races(standstill):
    """Two servers, so that only the database keeps the requests apart. They must leave what the same requests leave one
    after the other. The answers stand in the order in which the guild was free for them."""
    def race(first, second, *expected, **guild):
        for names, codes in zip([(first, second), (second, first)], expected):
            results = []
            for run in (queue, meet):
                build(**guild)
                before = receipts()
                answers = [(status, re.sub(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", "", json.dumps(body)))
                           for status, body, _ in run(servers, [ASKS[name] for name in names])]
                results.append((answers, receipts() - before, stored()))
            found = ["ok" if status == 200 else json.loads(body)["error"]["code"] for status, body in results[0][0]]
            assert found == codes.split(), (names, results[0][0])
            for queued, raced in zip(*results):
                assert raced == queued, (names, raced, queued)
            print(f"  {names[0]}, then {names[1]}: {', '.join(found)}")

    before = deadlocks()
    with server(standstill, WORKERS=2) as s, server(standstill, WORKERS=2) as t:
        servers = s, t
        yield race
    assert deadlocks() == before


def test_last_place(standstill: str):
    """Ten places. Nine or ten of them are taken."""
    nine, ten = OTHERS[:6], OTHERS
    with races(standstill) as race:
        race("join", "friend joins", "ok GUILD_FULL", "ok GUILD_FULL", others=nine)
        race("join", "accept friend", "ok GUILD_FULL", "ok GUILD_FULL", others=nine)
        race("join", "join", "ok ALREADY_IN_GUILD", others=nine)
        race("leave", "join", "ok ok", "GUILD_FULL ok", others=ten)


def test_member_races(standstill: str):
    """A kick or a new leader against another action of the same member."""
    with races(standstill) as race:
        race("kick", "turns", "ok NOT_IN_GUILD", "ok ok")
        race("kick", "leather", "ok NOT_IN_GUILD", "ok ok")
        race("kick", "rest", "ok ok", "ok ok")
        race("kick", "leave", "ok NOT_IN_GUILD", "ok NOT_IN_GUILD")
        race("crown", "kick", "ok CANNOT_KICK_LEADER", "ok NOT_IN_GUILD")
        race("crown", "leave", "ok LEADER_CANNOT_LEAVE", "ok NOT_IN_GUILD")
        race("crown", "turns", "ok ok", "ok ok")
        race("crown", "rest", "ok ok", "ok ok")
        race("crown", "crown officer", "ok NOT_LEADER", "ok NOT_LEADER")
        race("crown", "member disbands", "ok ok", "NOT_LEADER ok")
        race("demote", "boost", "ok INSUFFICIENT_ROLE", "ok ok")


def test_last_materials(standstill: str):
    """Everybody gives at most what is missing, and only one gift completes the War Room."""
    with races(standstill) as race:
        race("leather", "leather", "ok ok", missing=(0, 30, 0))
        race("leather", "more leather", "ok ok", "ok ok", missing=(0, 30, 0))
        race("leather", "more leather", "ok PROJECT_NOT_ACTIVE", "ok PROJECT_NOT_ACTIVE", missing=(0, 20, 0))
        race("leather", "more leather", "ok CATEGORY_COMPLETE", "ok CATEGORY_COMPLETE", missing=(0, 20, 20))
        race("leather", "planks", "ok ok", "ok ok", missing=(0, 20, 20))
        race("more leather", "turns", "ok ok", "ok ok", missing=(40, 20, 0))


def test_disband_races(standstill: str):
    """A guild ends while others act for it. Whoever comes later pays no tax and gives nothing."""
    with races(standstill) as race:
        race("disband", "rest", "ok ok", "ok ok")
        for action in ("turns", "leather", "leave", "kick", "boost", "crown", "accept friend"):
            race("disband", action, "ok NOT_IN_GUILD", "ok ok" if action != "crown" else "ok NOT_LEADER")
        race("disband", "join", "ok NOT_FOUND", "ok ok")


TESTS = (test_tax_service, test_one_player_simultaneous, test_many_players_simultaneous, test_competing_acceptances,
         test_lost_commit_expensive, test_last_place, test_member_races, test_last_materials, test_disband_races)


if __name__ == "__main__":
    sys.argv[1] = standstill(sys.argv[1])
    run_tests(TESTS)
