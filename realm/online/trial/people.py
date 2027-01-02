"""Concurrency, recovery and parity trials for the people part (friends, blocks, mail, chat, Arena).

    people.py SERVER [NAME...]
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import subprocess
import uuid

from gear import SCORE, armed, ring
from hall import NOW, meet
from check import Proxy, Server, Session, player, put_many, receipts, run_tests, server, sql, standstill, token, turns, warm_visit


def setup_active_players() -> None:
    sql(
        "UPDATE accounts SET active_player_id = p.id "
        "FROM players p WHERE p.account_id = accounts.id;"
    )


def auth_headers(i: int, role: str = "player") -> dict[str, str]:
    pid = player(i)
    tok = token(pid, accountId=f"account-{i}", username=f"Trial{i}", role=role)
    return {"authorization": "Bearer " + tok}


def call(s: Server, method: str, path: str, i: int, body=None, role: str = "player"):
    return s.ask(method, path, None, body, headers=auth_headers(i, role))


def reset_social(indices: list[int]) -> None:
    accs = ",".join(f"'account-{i}'" for i in indices)
    pids = ",".join(f"'{player(i)}'" for i in indices)
    sql(
        f"DELETE FROM friend_mails WHERE sender_id IN ({accs}) OR recipient_id IN ({accs});"
        f"DELETE FROM friendships WHERE sender_id IN ({accs}) OR receiver_id IN ({accs});"
        f"DELETE FROM player_blocks WHERE blocker_id IN ({accs}) OR blocked_id IN ({accs});"
        f"UPDATE players SET gold = 1000 WHERE id IN ({pids});"
    )


def mutual_requests(program: str) -> None:
    """Two players request each other simultaneously: exactly one pending row, never two."""
    setup_active_players()
    a, b = 101, 102
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(4) as pool:
        for _ in range(20):
            reset_social([a, b])
            f1 = pool.submit(call, s, "POST", "/api/v1/friends/request", a, {"targetId": player(b)})
            f2 = pool.submit(call, s, "POST", "/api/v1/friends/request", b, {"targetId": player(a)})
            r1, r2 = f1.result(), f2.result()
            statuses = sorted([r1[0], r2[0]])
            assert statuses == [200, 400], (r1, r2)
            failed = r1 if r1[0] == 400 else r2
            assert failed[1]["error"]["code"] == "ALREADY_PENDING", failed
            count = int(
                sql(
                    "SELECT count(*) FROM friendships "
                    "WHERE (sender_id = 'account-101' AND receiver_id = 'account-102') "
                    "   OR (sender_id = 'account-102' AND receiver_id = 'account-101');"
                )[0][0]
            )
            assert count == 1, f"expected 1 friendship row, got {count}"


def mail_vs_block(program: str) -> None:
    """One player mails while the other blocks at the same moment: never lost gold or mail after block."""
    setup_active_players()
    a, b = 103, 104
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(4) as pool:
        mail_won = 0
        block_won = 0
        for _ in range(20):
            reset_social([a, b])
            sql(
                f"UPDATE players SET gold = 100 WHERE id = '{player(a)}';"
                f"INSERT INTO friendships (id, sender_id, receiver_id, status, created_at, accepted_at) "
                f"VALUES ('{uuid.uuid4()}', 'account-{a}', 'account-{b}', 'accepted', now(), now());"
            )
            f_mail = pool.submit(
                call, s, "POST", "/api/v1/friends/mail", a,
                {"recipientId": player(b), "subject": "Race", "body": "Hello before block"},
            )
            f_block = pool.submit(call, s, "POST", "/api/v1/friends/block", b, {"targetId": player(a)})
            r_mail, r_block = f_mail.result(), f_block.result()
            assert r_block[0] == 200 and r_block[1] == {"success": True}, r_block

            gold = int(sql(f"SELECT gold FROM players WHERE id = '{player(a)}';")[0][0])
            mails = int(sql(f"SELECT count(*) FROM friend_mails WHERE sender_id = 'account-{a}';")[0][0])
            friends = int(
                sql(
                    f"SELECT count(*) FROM friendships "
                    f"WHERE (sender_id = 'account-{a}' AND receiver_id = 'account-{b}') "
                    f"   OR (sender_id = 'account-{b}' AND receiver_id = 'account-{a}');"
                )[0][0]
            )
            blocks = int(
                sql(
                    f"SELECT count(*) FROM player_blocks "
                    f"WHERE blocker_id = 'account-{b}' AND blocked_id = 'account-{a}';"
                )[0][0]
            )
            assert friends == 0 and blocks == 1, (friends, blocks)
            if r_mail[0] == 200:
                mail_won += 1
                assert gold == 75 and mails == 1, (gold, mails, r_mail)
            else:
                block_won += 1
                assert r_mail[0] == 400 and r_mail[1]["error"]["code"] in ("NOT_FRIENDS", "BLOCKED"), r_mail
                assert gold == 100 and mails == 0, (gold, mails, r_mail)
        print(f"  mail_vs_block: mail_first={mail_won}, block_first={block_won}")


def double_unfriend(program: str) -> None:
    """Both friends delete the same friendship simultaneously: one 200, one 404, zero rows left."""
    setup_active_players()
    a, b = 105, 106
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(4) as pool:
        for _ in range(20):
            reset_social([a, b])
            fid = str(uuid.uuid4())
            sql(
                f"INSERT INTO friendships (id, sender_id, receiver_id, status, created_at, accepted_at) "
                f"VALUES ('{fid}', 'account-{a}', 'account-{b}', 'accepted', now(), now());"
            )
            f1 = pool.submit(call, s, "DELETE", f"/api/v1/friends/{fid}", a)
            f2 = pool.submit(call, s, "DELETE", f"/api/v1/friends/{fid}", b)
            r1, r2 = f1.result(), f2.result()
            statuses = sorted([r1[0], r2[0]])
            assert statuses == [200, 404], (r1, r2)
            left = int(sql(f"SELECT count(*) FROM friendships WHERE id = '{fid}';")[0][0])
            assert left == 0, left


def double_mail_delete(program: str) -> None:
    """One-sided deletion hides mail from one side only; simultaneous deletion hard-deletes cleanly."""
    setup_active_players()
    a, b = 107, 108
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(4) as pool:
        reset_social([a, b])
        sql(
            f"INSERT INTO friendships (id, sender_id, receiver_id, status, created_at, accepted_at) "
            f"VALUES ('{uuid.uuid4()}', 'account-{a}', 'account-{b}', 'accepted', now(), now());"
        )
        st, sent_body, _ = call(
            s, "POST", "/api/v1/friends/mail", a,
            {"recipientId": player(b), "subject": "One-sided", "body": "Keep on inbox"},
        )
        assert st == 200, sent_body
        mid = sent_body["mail"]["id"]

        # Sender deletes: hidden from sender, still unread in recipient inbox
        assert call(s, "DELETE", f"/api/v1/friends/mail/{mid}", a)[0] == 200
        assert call(s, "GET", "/api/v1/friends/mail/sent?page=1", a)[1]["total"] == 0
        assert call(s, "GET", "/api/v1/friends/mail/unread-count", b)[1]["count"] == 1
        st, read_body, _ = call(s, "GET", f"/api/v1/friends/mail/{mid}", b)
        assert st == 200 and read_body["mail"]["isRead"] is True
        assert call(s, "GET", "/api/v1/friends/mail/unread-count", b)[1]["count"] == 0
        assert call(s, "DELETE", f"/api/v1/friends/mail/{mid}", b)[0] == 200
        assert int(sql(f"SELECT count(*) FROM friend_mails WHERE id = '{mid}';")[0][0]) == 0

        # Simultaneous delete by sender and recipient
        for _ in range(20):
            mid = str(uuid.uuid4())
            sql(
                f"INSERT INTO friend_mails (id, sender_id, recipient_id, subject, body, gold_cost) "
                f"VALUES ('{mid}', 'account-{a}', 'account-{b}', 'Both', 'Delete at once', 25);"
            )
            f1 = pool.submit(call, s, "DELETE", f"/api/v1/friends/mail/{mid}", a)
            f2 = pool.submit(call, s, "DELETE", f"/api/v1/friends/mail/{mid}", b)
            r1, r2 = f1.result(), f2.result()
            assert r1[0] == 200 and r2[0] == 200, (r1, r2)
            assert int(sql(f"SELECT count(*) FROM friend_mails WHERE id = '{mid}';")[0][0]) == 0


def mail_limits(program: str) -> None:
    """One delivery fills both folders beyond their limits. Only the relevant side gets pruned."""
    setup_active_players()
    a, b = 118, 119
    reset_social([a, b])
    sql(
        "INSERT INTO friendships (id,sender_id,receiver_id,status,created_at,accepted_at) "
        f"VALUES (gen_random_uuid()::text,'account-{a}','account-{b}','accepted',now(),now());"
        "INSERT INTO friend_mails (id,sender_id,recipient_id,subject,body,is_system,created_at) "
        f"SELECT gen_random_uuid()::text,'account-{a}','account-{b}',n::text,'test',n<=50,"
        "now() - (101-n)*interval '1 minute' FROM generate_series(1,100) n;"
    )
    root = "/api/v1/friends/mail"
    with server(program) as s:
        status, body, _ = call(s, "POST", root, a, {"recipientId": player(b), "subject": "Newest", "body": "Hello"})
        assert status == 200 and body["mail"]["goldCost"] == 25, body
        assert call(s, "GET", root + "/unread-count", b)[1]["count"] == 100
        for owner, folder, total in [(a, "sent", 50), (b, "inbox", 100)]:
            page = root + "/" + folder + "?page="
            result = call(s, "GET", page + "1", owner)[1]
            assert result["total"] == total and len(result["mails"]) == 20, result
            assert result["mails"][0]["subject"] == "Newest"
            assert call(s, "GET", page + "100000001", owner)[1] == {"mails": [], "total": total}
        flags = sql(
            "SELECT subject,is_deleted_by_sender,is_deleted_by_recipient FROM friend_mails "
            f"WHERE sender_id='account-{a}' AND subject IN ('1','51') ORDER BY subject;"
        )
        assert flags == [["1", "f", "t"], ["51", "t", "f"]], flags


def last_postage(program: str) -> None:
    """Two simultaneous sends with 25 gold: one succeeds, one fails INSUFFICIENT_GOLD, gold stays 0."""
    setup_active_players()
    a, b = 109, 110
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(4) as pool:
        for _ in range(15):
            reset_social([a, b])
            sql(
                f"UPDATE players SET gold = 25 WHERE id = '{player(a)}';"
                f"INSERT INTO friendships (id, sender_id, receiver_id, status, created_at, accepted_at) "
                f"VALUES ('{uuid.uuid4()}', 'account-{a}', 'account-{b}', 'accepted', now(), now());"
            )
            f1 = pool.submit(
                call, s, "POST", "/api/v1/friends/mail", a,
                {"recipientId": player(b), "subject": "One", "body": "First"},
            )
            f2 = pool.submit(
                call, s, "POST", "/api/v1/friends/mail", a,
                {"recipientId": player(b), "subject": "Two", "body": "Second"},
            )
            r1, r2 = f1.result(), f2.result()
            assert sorted([r1[0], r2[0]]) == [200, 400], (r1, r2)
            failed = r1 if r1[0] == 400 else r2
            assert failed[1]["error"]["code"] == "INSUFFICIENT_GOLD", failed
            gold = int(sql(f"SELECT gold FROM players WHERE id = '{player(a)}';")[0][0])
            mails = int(sql(f"SELECT count(*) FROM friend_mails WHERE sender_id = 'account-{a}';")[0][0])
            assert gold == 0 and mails == 1, (gold, mails)


def lost_commit(program: str) -> None:
    """Connection cut at COMMIT for mail and friend request: never lost or doubled."""
    setup_active_players()
    a, b = 111, 112
    proxy = Proxy()
    with server(program, proxy.url, WORKERS=2) as s:
        warm_visit(s, player(a), player(b), fixed=False)
        for plan in ("before", "after", "late"):
            reset_social([a, b])
            before = receipts()
            proxy.plan = plan
            st, body, _ = call(s, "POST", "/api/v1/friends/request", a, {"targetId": player(b)})
            assert proxy.plan is None, f"proxy did not cut on {plan}"
            assert st == 200 and body.get("friendshipId"), (plan, st, body)
            rows = int(sql(f"SELECT count(*) FROM friendships WHERE sender_id = 'account-{a}';")[0][0])
            assert rows == 1 and receipts() == before + 1, (plan, rows, receipts() - before)

            fid = body["friendshipId"]
            assert call(s, "POST", f"/api/v1/friends/requests/{fid}/accept", b)[0] == 200
            sql(f"UPDATE players SET gold = 100 WHERE id = '{player(a)}';")
            before_mail = receipts()
            proxy.plan = plan
            st, body, _ = call(
                s, "POST", "/api/v1/friends/mail", a,
                {"recipientId": player(b), "subject": f"Cut {plan}", "body": "Exactly once"},
            )
            assert proxy.plan is None, f"proxy did not cut mail on {plan}"
            assert st == 200 and body["mail"]["goldCost"] == 25, (plan, st, body)
            gold = int(sql(f"SELECT gold FROM players WHERE id = '{player(a)}';")[0][0])
            mails = int(sql(f"SELECT count(*) FROM friend_mails WHERE sender_id = 'account-{a}';")[0][0])
            assert gold == 75 and mails == 1 and receipts() == before_mail + 1, (plan, gold, mails)


def friendly_duels(program: str) -> None:
    """A duel costs 200 turns and sends the friend one letter. It meets too few turns, a second duel, a duel in return,
    the end of the friendship and a lost COMMIT. As in every registration the accounts have other IDs than their players."""
    setup_active_players()
    a, b = pair = player(141), player(142)
    home = {a: "account-141", b: "account-142"}
    path = f"/api/v1/friends/{uuid.uuid4()}"
    duel, back, part = ("POST", path + "/spar", a), ("POST", path + "/spar", b), ("DELETE", path, b)
    armed(a)
    names = dict(sql(f"SELECT id,username FROM players WHERE id IN ('{a}','{b}')"))
    gear = {a: {"main_hand": "Mithril Blade", "gloves": "Ratcatcher's Gloves", "head": "Sharpshooter Hood"}, b: {}}

    def fight(servers, asks, amount, codes, left):
        put_many(pair, amount, 0, NOW)
        sql(f"""DELETE FROM friend_mails WHERE sender_id IN ('{home[a]}','{home[b]}');
            DELETE FROM skill_point_allocations WHERE player_id IN ('{a}','{b}');
            INSERT INTO friendships(id,sender_id,receiver_id,status,accepted_at)
                VALUES('{path[-36:]}','{home[a]}','{home[b]}','accepted',now()) ON CONFLICT DO NOTHING;""")
        before = receipts()
        answers = meet(servers, asks, f"players WHERE id='{a}'")
        assert [status if status == 200 else body["error"]["code"] for status, body, _ in answers] == codes, answers
        assert [turns(who) for who in pair] == left and receipts() == before + codes.count(200), (codes, left)
        duels = [(who, b if who == a else a, body) for (_, _, who), (_, body, _) in zip(asks, answers) if "winnerId" in body]
        for who, other, body in duels:
            assert list(body)[3:5] == ["defenderName", "defenderGear"] and body["winnerId"] in (None, who, other), list(body)
            assert (body["defenderName"], body["defenderGear"]) == (names[other], gear[other]), (other, body["defenderGear"])
        # Every letter tells of the fight in the answer. A refused duel leaves nothing, not even the first row of the skill points.
        won = [[home[who], home[other], "t" if body["winnerId"] == who else "f"] for who, other, body in duels]
        assert sql(f"""SELECT sender_id,recipient_id,body LIKE '% beat you %' FROM friend_mails
            WHERE sender_id IN ('{home[a]}','{home[b]}') AND subject='Friendly Spar Result' AND is_system ORDER BY sender_id;""") == won, won
        assert sql(f"SELECT count(*) FROM skill_point_allocations WHERE player_id IN ('{a}','{b}')") == [["2" if won else "0"]], won

    program, proxy = standstill(program), Proxy()
    with server(program, WORKERS=2) as s, server(program, WORKERS=2) as t:
        fight([s], [duel], 199, ["INSUFFICIENT_TURNS"], [199, 199])
        fight([s, t], [duel, duel], 399, [200, "INSUFFICIENT_TURNS"], [199, 399])
        fight([s, t], [duel, back], 200, [200, 200], [0, 0])
        fight([s, t], [duel, part], 200, [200, 200], [0, 200])
        fight([s, t], [part, duel], 200, [200, "NOT_FOUND"], [200, 200])
    with server(program, proxy.url, WORKERS=2) as s:
        warm_visit(s, a)
        for plan in ("before", "after", "late"):
            proxy.plan = plan
            fight([s], [duel], 500, [200], [300, 500])
            assert proxy.plan is None, f"nothing was cut {plan} the COMMIT"


def duel_partners(program: str) -> None:
    """A friendship is between two accounts, so a duel is against the character that the friend plays at that moment."""
    setup_active_players()
    a, b, c = 143, 144, 145
    winter = str(uuid.uuid4())
    reset_social([a, b, c])
    path, waiting, foreign = [f"/api/v1/friends/{uuid.uuid4()}" for _ in range(3)]
    sql(f"""
        INSERT INTO seasons(id,name,status,starts_at,ends_at) VALUES ('frost','Frost','active',now()-interval '1 day',now()+interval '1 day');
        INSERT INTO friendships(id,sender_id,receiver_id,status) VALUES ('{path[-36:]}','account-{a}','account-{b}','accepted'),
            ('{waiting[-36:]}','account-{c}','account-{a}','pending'),('{foreign[-36:]}','account-{b}','account-{c}','accepted');
        INSERT INTO player_blocks(id,blocker_id,blocked_id) VALUES ('{uuid.uuid4()}','account-{b}','account-{a}');
        UPDATE players SET is_recovering=true WHERE id='{player(a)}';
        INSERT INTO item_templates(id,name,item_type,slot,max_durability) VALUES ('frost','Frost Helm','armor','head',50);
        INSERT INTO items(id,template_id,owner_id,current_durability) VALUES ('frost','frost','{player(b)}',0);
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{player(b)}','head','frost'),('{player(b)}','belt',NULL);
    """)
    put_many([player(a)], 199, 0, NOW)
    gate, keeper = Session(), Session()
    with server(standstill(program), WORKERS=2) as s, ThreadPoolExecutor(1) as pool:
        def duel(where=path, who=a):
            status, body, _ = call(s, "POST", where + "/spar", who)
            if status == 200:
                return body["defenderName"], body["defenderGear"]
            return status, body["error"]["code"], body["error"]["message"]

        gone = 404, "NOT_FOUND", "Friendship not found"
        for where, who in ((f"/api/v1/friends/{uuid.uuid4()}", a), (waiting, a), (waiting, c), (foreign, a), (path, c)):
            assert duel(where, who) == gone, (where, who)
        # Every refusal hides the next one.
        found = duel()
        assert found == (400, "IS_RECOVERING", "Cannot spar while recovering"), ("recovering", found)
        sql(f"UPDATE players SET is_recovering=false WHERE id='{player(a)}'")
        found = duel()
        assert found == (400, "BLOCKED", "Cannot spar with this player"), ("blocked", found)
        # The block of the attacker does not count.
        sql(f"UPDATE player_blocks SET blocker_id='account-{a}',blocked_id='account-{b}' WHERE blocker_id='account-{b}'")
        found = duel()
        assert found[:2] == (400, "INSUFFICIENT_TURNS"), ("too few turns", found)
        put_many([player(a)], 1000, 0, NOW)
        sql(f"UPDATE accounts SET active_player_id=NULL WHERE id='account-{b}'")
        found = duel()
        assert found == gone and turns(player(a)) == 1000, ("no active character", found)
        # A broken item is still worn, and an empty slot has no name.
        sql(f"UPDATE accounts SET active_player_id='{player(b)}' WHERE id='account-{b}'")
        found = duel()
        assert found == (f"Trial{b}", {"head": "Frost Helm"}), ("a broken item", found)
        # While the duel waits, the friend begins a season. The new character was not among the players of the plan, so the duel
        # begins again and has to wait for that one too.
        try:
            gate.ask(f"BEGIN; SELECT id FROM players WHERE id='{player(a)}' FOR NO KEY UPDATE;")
            job = pool.submit(duel)
            gate.blocks()
            sql(f"""INSERT INTO players(id,account_id,username,season_id) VALUES ('{winter}','account-{b}','Winter','frost');
                UPDATE accounts SET active_player_id='{winter}' WHERE id='account-{b}';""")
            keeper.ask(f"BEGIN; SELECT id FROM players WHERE id='{winter}' FOR NO KEY UPDATE;")
            gate.ask("COMMIT;")
            keeper.blocks()
            keeper.ask("COMMIT;")
        finally:
            gate.close()
            keeper.close()
        found = job.result()
        assert found == ("Winter", {}) and turns(player(a)) == 600, ("the new character", found)
        # One account has one postbox for all its characters.
        letters = sql(f"SELECT recipient_id FROM friend_mails WHERE subject='Friendly Spar Result' AND sender_id='account-{a}'")
        assert letters == [[f"account-{b}"]] * 2, letters


def chat_history_and_npc_reactions(program: str) -> None:
    """Chat history auth/filtering/titles and NPC activity reactions including expiry and races."""
    setup_active_players()
    a, b = 113, 114
    zone_a = str(uuid.uuid4())
    zone_other = str(uuid.uuid4())
    guild_a = str(uuid.uuid4())
    m_player = str(uuid.uuid4())
    m_act_live = str(uuid.uuid4())
    m_act_exp = str(uuid.uuid4())
    act_ach = str(uuid.uuid4())
    act_exp = str(uuid.uuid4())
    act_loot = str(uuid.uuid4())

    sql(
        f"DELETE FROM player_npc_activity_reactions WHERE player_id IN ('{player(a)}','{player(b)}');"
        f"DELETE FROM chat_activities WHERE id IN ('{act_ach}','{act_exp}','{act_loot}');"
        f"DELETE FROM chat_messages WHERE channel_id IN ('world','zone:{zone_a}','guild:{guild_a}');"
        f"DELETE FROM guild_members WHERE player_id = '{player(a)}';"
        f"DELETE FROM guilds WHERE id = '{guild_a}';"
        f"INSERT INTO zones (id, name, zone_type, difficulty, travel_cost, turns_to_explore) "
        f"VALUES ('{zone_a}', 'Trial Zone', 'wild', 1, 100, 1000) ON CONFLICT (id) DO NOTHING;"
        f"UPDATE players SET current_zone_id = '{zone_a}', active_title = 'support_pocketrealm_title' WHERE id = '{player(a)}';"
        f"UPDATE players SET current_zone_id = '{zone_a}', active_title = NULL WHERE id = '{player(b)}';"
        f"INSERT INTO guilds (id, name, tag, leader_id) VALUES ('{guild_a}', 'TrialGuild', 'TRL', '{player(a)}');"
        f"INSERT INTO guild_members (guild_id, player_id, role) VALUES ('{guild_a}', '{player(a)}', 'leader');"
        "INSERT INTO chat_messages (id, channel_type, channel_id, player_id, username, message, message_type, created_at) VALUES "
        f"('{m_player}', 'world', 'world', '{player(a)}', 'Trial{a}', 'Hello world', 'player', "
        "now() AT TIME ZONE 'UTC' - INTERVAL '10 seconds'),"
        f"('{m_act_live}', 'world', 'world', '00000000-0000-0000-0000-000000000000', 'System', "
        "'Live activity', 'activity', now() AT TIME ZONE 'UTC' - INTERVAL '5 seconds'),"
        f"('{m_act_exp}', 'world', 'world', '00000000-0000-0000-0000-000000000000', 'System', "
        "'Expired activity', 'activity', now() AT TIME ZONE 'UTC' - INTERVAL '2 seconds'),"
        + ",".join(f"('{uuid.uuid4()}', 'zone', 'zone:{zone_a}', '{player(a)}', 'Trial{a}', '{line}', 'player', "
                   "now() AT TIME ZONE 'UTC')" for line in ("first", "second")) + ";"
        "INSERT INTO chat_activities (id, chat_message_id, event_type, scope, zone_id, actor_player_id, "
        "actor_username, subject_name, subject_rarity, message, metadata, expires_at, created_at) VALUES "
        f"('{act_ach}', '{m_act_live}', 'achievement', 'zone', '{zone_a}', '{player(a)}', 'Trial{a}', "
        f"'Dedicated', NULL, 'Trial{a} earned the achievement Dedicated.', '{{}}'::jsonb, "
        "now() AT TIME ZONE 'UTC' + INTERVAL '1 hour', now() AT TIME ZONE 'UTC' - INTERVAL '5 seconds'),"
        f"('{act_exp}', '{m_act_exp}', 'achievement', 'zone', '{zone_a}', '{player(a)}', 'Trial{a}', "
        "'Old', NULL, 'Old', '{}'::jsonb, "
        "now() AT TIME ZONE 'UTC' - INTERVAL '1 minute', now() AT TIME ZONE 'UTC' - INTERVAL '2 hours'),"
        f"('{act_loot}', NULL, 'rare_loot', 'zone', '{zone_a}', '{player(a)}', 'Trial{a}', "
        f"'Iron Sword', 'epic', 'Trial{a} found an Epic Iron Sword.', '{{}}'::jsonb, "
        "now() AT TIME ZONE 'UTC' + INTERVAL '1 hour', now() AT TIME ZONE 'UTC' - INTERVAL '1 second');"
    )

    with server(program, WORKERS=4) as s, ThreadPoolExecutor(4) as pool:
        # World history includes live activity + player message with title, excludes expired activity
        st, body, _ = call(s, "GET", "/api/v1/chat/history?channelType=world&channelId=world", a)
        assert st == 200, body
        ids = [m["id"] for m in body["messages"]]
        assert m_player in ids and m_act_live in ids and m_act_exp not in ids, body
        pmsg = [m for m in body["messages"] if m["id"] == m_player][0]
        assert list(pmsg) == ["id", "channelType", "channelId", "playerId", "username", "title", "titleTier", "titleStyle",
                              "message", "messageType", "createdAt"], list(pmsg)
        assert pmsg["title"] == "Champion" and pmsg["titleTier"] == 5 and pmsg["titleStyle"] == "rainbow", pmsg

        # Filter non_activity excludes activity
        st, body, _ = call(s, "GET", "/api/v1/chat/history?channelType=world&channelId=world&messageType=non_activity", a)
        assert st == 200 and all(m["messageType"] != "activity" for m in body["messages"]), body

        # Scoped channel auth
        # The two lines of this zone have the same time.
        st, body, _ = call(s, "GET", f"/api/v1/chat/history?channelType=zone&channelId=zone:{zone_a}", a)
        assert st == 200 and [m["message"] for m in body["messages"]] == ["first", "second"], body
        assert call(s, "GET", f"/api/v1/chat/history?channelType=zone&channelId=zone:{zone_other}", a)[0] == 403
        assert call(s, "GET", f"/api/v1/chat/history?channelType=guild&channelId=guild:{guild_a}", a)[0] == 200
        assert call(s, "GET", f"/api/v1/chat/history?channelType=guild&channelId=guild:{guild_a}", b)[0] == 403

        # preferOwn on millbrook-general-store: bystander b gets null, owner a gets line
        st_b, body_b, _ = call(s, "GET", "/api/v1/chat/activity/npc-reaction?npcKey=millbrook-general-store", b)
        assert st_b == 200 and body_b == {"reaction": None}, body_b
        st_a, body_a, _ = call(s, "GET", "/api/v1/chat/activity/npc-reaction?npcKey=millbrook-general-store", a)
        assert st_a == 200 and body_a["reaction"]["activityId"] == act_loot, body_a
        assert "Epic Iron Sword" in body_a["reaction"]["line"], body_a

        # Concurrent NPC reaction by b on millbrook-quest-board: exactly one gets it, one gets null
        f1 = pool.submit(call, s, "GET", "/api/v1/chat/activity/npc-reaction?npcKey=millbrook-quest-board", b)
        f2 = pool.submit(call, s, "GET", "/api/v1/chat/activity/npc-reaction?npcKey=millbrook-quest-board", b)
        r1, r2 = f1.result(), f2.result()
        got = [r[1]["reaction"] for r in (r1, r2) if r[0] == 200 and r[1]["reaction"] is not None]
        nulls = [r[1]["reaction"] for r in (r1, r2) if r[0] == 200 and r[1]["reaction"] is None]
        assert len(got) == 1 and len(nulls) == 1, (r1, r2)
        assert got[0]["activityId"] == act_ach and got[0]["eventType"] == "achievement", got[0]
        rows = int(
            sql(
                f"SELECT count(*) FROM player_npc_activity_reactions "
                f"WHERE player_id = '{player(b)}' AND npc_key = 'millbrook-quest-board' AND activity_id = '{act_ach}';"
            )[0][0]
        )
        assert rows == 1, rows


def live_actions(program: str) -> None:
    """Check the part's board actions independently of the application's socket adapter."""
    setup_active_players()
    actor = player(191)
    sql(
        "INSERT INTO zones (id,name,travel_cost) VALUES ('here','Live Trial',1);"
        "INSERT INTO chat_messages(id,channel_type,channel_id,player_id,username,message,message_type,created_at) "
        f"VALUES (gen_random_uuid()::text,'zone','zone:away','{actor}','Trial191','Elsewhere','player','2026-06-17 12:00');"
        f"UPDATE players SET current_zone_id='here',active_title='support_pocketrealm_title' WHERE id='{actor}';"
        f"INSERT INTO guilds (id,name,tag,leader_id) VALUES ('here','Chat Trial','CHAT','{actor}');"
        f"INSERT INTO guild_members (guild_id,player_id,role) VALUES ('here','{actor}','leader');"
        "INSERT INTO friendships (id,sender_id,receiver_id,status,accepted_at) "
        "VALUES (gen_random_uuid()::text,'account-191','account-192','accepted',now());"
    )
    subprocess.run(["./bin/people_trial"], check=True, timeout=60)
    rows = sql(f"SELECT channel_id,count(*) FROM chat_messages WHERE player_id='{actor}' GROUP BY channel_id ORDER BY channel_id;")
    assert rows == [["guild:here", "1"], ["world", "2"], ["zone:away", "1"], ["zone:here", "2"]], rows


def guild_credit(program: str) -> None:
    """Every win earns credit: a defence, one over another player and one over a bot. The damage of each side counts for its quests."""
    weak, strong, bot = 193, 194, 195
    sql("INSERT INTO zones (id,name,travel_cost,zone_type) VALUES ('arena-town','Arena Town',1,'town');")
    for who, hp, level in [(weak, 1, 1), (strong, 100, 90)]:
        pid = player(who)
        sql(
            f"UPDATE players SET current_zone_id='arena-town',character_level=20,current_hp={hp},"
            f"last_hp_regen_at='2026-06-17 12:00' WHERE id='{pid}';"
            "INSERT INTO player_skills (id,player_id,skill_type,level) "
            f"VALUES (gen_random_uuid()::text,'{pid}','melee',{level});"
            f"INSERT INTO guilds (id,name,tag,leader_id) VALUES ('g{who}','Arena {who}','T{who}','{pid}');"
            f"INSERT INTO guild_members (guild_id,player_id,role) VALUES ('g{who}','{pid}','leader');"
            "INSERT INTO guild_contracts (id,guild_id,contract_key,target_value,week_started_at,expires_at) "
            f"VALUES (gen_random_uuid()::text,'g{who}','pvp_wins',10,'2026-06-15','2026-06-22');"
            "INSERT INTO player_quests (id,player_id,quest_key,cadence,target_value,reward_amount,status,assigned_at,expires_at) "
            f"SELECT gen_random_uuid()::text,'{pid}',quest,'daily',100000,1,'active','2026-06-17','2026-06-18' FROM unnest(ARRAY['pvp_damage','pvp_wins']) quest;"
        )
    quests = {who: [0, 0] for who in (weak, strong)}
    sql(f"UPDATE players SET is_bot=true,character_level=20,current_zone_id='arena-town' WHERE id='{player(bot)}';")
    with server(standstill(program)) as s:
        for n, (actor, target) in enumerate([(weak, strong), (strong, weak), (strong, bot)], 1):
            headers = auth_headers(actor)
            headers["x-request-id"] = f"49b2bb4e-0000-4000-8000-{n:012}"
            status, result, _ = s.ask("POST", "/api/v1/pvp/challenge", None, {"targetId": player(target)}, headers=headers)
            assert status == 200 and result["winnerId"] == player(strong), (status, str(result)[:300])
            counters = sql("SELECT current_value FROM guild_contracts WHERE guild_id IN ('g193','g194') ORDER BY guild_id;")
            assert counters == [["0"], [str(n)]], counters
            assert sql(f"SELECT wins FROM pvp_ratings WHERE player_id='{player(strong)}'") == [[str(n)]]
            for who, side in ((actor, "combatantA"), (target, "combatantB")):
                if who != bot:
                    quests[who][0] += sum(blow.get("damage", 0) for blow in result["combat"]["log"] if blow["actor"] == side)
                    quests[who][1] += who == strong
            stored = {who: [int(value) for value, in sql(f"SELECT current_value FROM player_quests WHERE player_id='{player(who)}' ORDER BY quest_key")]
                      for who in quests}
            assert stored == quests, ("quests", n, stored, quests)


def unarmed(program: str) -> None:
    """The Arena shows melee style but charges Light Attack to the strongest skill."""
    sql("INSERT INTO zones (id,name,travel_cost,zone_type) VALUES ('bare-town','Bare Town',1,'town');")
    with server(standstill(program)) as s:
        for i, skill in enumerate(("ranged", "magic"), 196):
            actor, bot = player(i), player(i + 2)
            sql(f"""
                UPDATE players SET current_zone_id='bare-town',character_level=20,current_hp=100,
                    current_stamina=100,is_bot=(id='{bot}') WHERE id IN ('{actor}','{bot}');
                INSERT INTO player_skills(id,player_id,skill_type,level) VALUES ('bare-{i}','{actor}','{skill}',40);
            """)
            # The attacker acts first and rolls a one. That miss still costs ten stamina.
            headers = {**auth_headers(i), "x-request-id": player(3832)}
            status, result, _ = s.ask("POST", "/api/v1/pvp/challenge", None, {"targetId": bot}, headers=headers)
            assert status == 200 and result["attackerStyle"] == "melee", (status, result.get("error"))
            combat = result["combat"]
            attacks = [e for e in combat["log"] if e["actor"] == "combatantA" and e["action"] == "attack" and "roll" in e]
            damage = sum(e.get("damage", 0) for e in attacks)
            assert attacks[0]["roll"] == 1 and damage > 0
            match = result["matchId"]
            saved = json.loads(sql(f"SELECT combat_log::text FROM pvp_matches WHERE id='{match}'")[0][0])
            history = call(s, "GET", "/api/v1/pvp/history/" + match, i)[1]["combatLog"]
            for log in (combat, saved, history):
                for field, amount in (("damageByScalingStat", damage), ("resourceCostByScalingStat", 10 * len(attacks))):
                    expected = dict.fromkeys(("melee", "ranged", "magic"), 0)
                    expected[skill] = amount
                    assert log[field] == expected, (skill, field, log[field], expected)


def ladder(program: str) -> None:
    """Include both outer bounds, then stop widening as soon as ten opponents qualify."""
    owner = 120
    ratings = [4000, 2499, 2500, 5500, 5501]
    ids = [player(owner + n) for n in range(70)]
    players = ",".join(f"'{pid}'" for pid in ids)

    def add(first, values):
        rows = ",".join(f"(gen_random_uuid()::text,'{ids[i]}',{r},now())" for i, r in enumerate(values, first))
        sql("INSERT INTO pvp_ratings (id,player_id,rating,updated_at) VALUES " + rows + ";")

    sql(f"UPDATE players SET character_level=20 WHERE id IN ({players});")
    add(0, ratings)
    with server(program) as s:
        def listed():
            status, data, _ = call(s, "GET", "/api/v1/pvp/ladder", owner)
            assert status == 200, data
            return [x["rating"] for x in data["opponents"]]

        assert listed() == [5500, 2500]
        # More than 64 candidates. Nine are initially close, two more enter at the first step.
        add(5, [4001] * 9 + [2950, 5050] + [5051] * 54)
        assert listed() == [5050] + [4001] * 9 + [2950]


def arena(program: str) -> None:
    """Two challenges to one defender. Preserve both results, debits, privacy and cooldowns."""
    a, b, c = 115, 116, 117
    town = str(uuid.uuid4())
    ids = ",".join(f"'{player(i)}'" for i in (a, b, c))
    sql(
        f"INSERT INTO zones (id, name, zone_type, difficulty, travel_cost, turns_to_explore) "
        f"VALUES ('{town}', 'Trial Town', 'town', 1, 10, 1000);"
        f"UPDATE players SET current_zone_id='{town}', character_level=20, current_hp=100, is_recovering=false "
        f"WHERE id IN ({ids});"
        f"UPDATE turn_banks SET current_turns=10000,last_regen_at=TIMESTAMP '2100-01-01' WHERE player_id IN ({ids});"
    )
    ring(player(c))
    armed(player(c))
    sql(f"""UPDATE items SET current_durability=0 WHERE id='twice';
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES ('{player(c)}','belt',NULL);""")
    # The first attacker has an ordinary craft, the second has a working boss stone.
    sql(f"""
        INSERT INTO player_skills(id,player_id,skill_type,level,xp) VALUES
            ('melee-a','{player(a)}','melee',5,1000),('melee-b','{player(b)}','melee',8,5000);
        INSERT INTO item_templates(id,name,item_type,required_skill,required_level,max_durability,base_stats) VALUES
            ('tin','Tin Sword','weapon','melee',5,90,'{{"attack":8}}'),
            ('wolf','Wolfsbane Blade','weapon','melee',8,110,'{{"attack":13,"accuracy":4,"critChance":0.03}}');
        INSERT INTO items(id,template_id,owner_id,rarity,quantity,in_stash,bonus_stats) VALUES
            ('plain','tin','{player(a)}','common',1,false,NULL),
            ('stone','wolf','{player(b)}','common',1,false,'{{"attack":2,"accuracy":2,"armor":1,"health":3}}');
        INSERT INTO player_equipment(player_id,slot,item_id) VALUES
            ('{player(a)}','main_hand','plain'),('{player(b)}','main_hand','stone');
    """)
    path = "/api/v1/pvp"
    with server(program, WORKERS=4) as s, ThreadPoolExecutor(2) as pool:
        for i in (a, b, c):
            status, rating, _ = call(s, "GET", path + "/rating", i)
            assert status == 200 and rating["rating"] == 1000, (status, rating)
        jobs = [pool.submit(call, s, "POST", path + "/challenge", i, {"targetId": player(c)}) for i in (a, b)]
        results = [job.result() for job in jobs]
        for status, body, _ in results:
            assert status == 200 and body["turnsSpent"] == 500, (status, str(body)[:250])
            # Everything that the defender wears, also the broken ring, but not the empty belt.
            assert body["defenderGear"] == {"ring": "Copper Ring", "main_hand": "Mithril Blade", "gloves": "Ratcatcher's Gloves",
                                            "head": "Sharpshooter Hood"}, body["defenderGear"]
            assert list(body)[14:16] == ["defenderStyle", "defenderGear"], list(body)
        first, second = [r[1]["matchId"] for r in results]
        assert first != second
        counts = sql(f"SELECT count(*),sum(turns_spent) FROM pvp_matches WHERE defender_id='{player(c)}';")
        assert counts == [["2", "1000"]], counts
        balances = sql(f"SELECT current_turns FROM turn_banks WHERE player_id IN ({ids}) ORDER BY current_turns;")
        assert balances == [["9500"], ["9500"], ["10000"]], balances
        status, rating, _ = call(s, "GET", path + "/rating", c)
        assert status == 200 and sum(rating[k] for k in ("wins", "losses", "draws")) == 2, rating
        expected = 1000 + sum(r[1]["defenderRatingChange"] for r in results)
        assert rating["rating"] == expected, (rating, expected)
        status, error, _ = call(s, "POST", path + "/challenge", a, {"targetId": player(c)}, role="admin")
        assert status == 400 and error["error"]["code"] == "ON_COOLDOWN", error
        assert call(s, "GET", path + "/history/" + first, b)[0] == 403
        combat = results[0][1]["combat"]
        # The defender strikes with his Melee 10, although his blade asks for 30, and with everything that he wears.
        assert {e["attackerHitScore"] for e in combat["log"] if e["actor"] == "combatantB" and "attackerHitScore" in e} == {SCORE}
        stored = sql(f"SELECT combat_log::text FROM pvp_matches WHERE id='{first}';")[0][0]
        history = call(s, "GET", path + "/history/" + first, c)[1]["combatLog"]
        rounded = json.loads(json.dumps(combat), parse_float=lambda n: float(format(float(n), ".15e")))
        assert json.loads(stored) == rounded
        assert history == rounded

    # A fresh server per phase keeps this one client within the ten-request Arena limit.
    with server(program) as s:
        notices = path + "/notifications"

        def count():
            status, body, _ = call(s, "GET", notices + "/count", c)
            assert status == 200, (status, body)
            return body["count"]

        for who, body, expected in [(a, {"matchIds": [first]}, 2), (c, {"matchIds": []}, 2),
                                    (c, {"matchIds": [first]}, 1), (c, {}, 0)]:
            assert call(s, "POST", notices + "/read", who, body)[0] == 200
            assert count() == expected

    with server(program) as s:
        status, report, _ = call(s, "POST", path + "/scout", a, {"targetId": player(c)})
        assert status == 200 and report["combatLevel"] == 20, report
        assert call(s, "GET", notices + "/scouts/count", c)[1]["count"] == 1
        assert call(s, "POST", notices + "/scouts/read", c, {"ids": []})[0] == 200
        assert call(s, "GET", notices + "/scouts/count", c)[1]["count"] == 0


TESTS = (
    mutual_requests,
    mail_vs_block,
    double_unfriend,
    double_mail_delete,
    mail_limits,
    last_postage,
    lost_commit,
    friendly_duels,
    duel_partners,
    chat_history_and_npc_reactions,
    arena,
    ladder,
    live_actions,
    guild_credit,
    unarmed,
)


if __name__ == "__main__":
    run_tests(TESTS)
