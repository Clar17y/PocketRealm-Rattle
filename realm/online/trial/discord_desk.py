"""Discord community, ticket and notification trials on the disposable database."""
import json
import os
import tempfile
import time
from contextlib import closing

import outside
import rounds
import rows
from check import Proxy, Session, contend, eventually, logs, receipts, recording, run_tests, server, soon, sql, standstill

ON = dict(DISCORD_INTERNAL_API_KEY=outside.BOT_KEY)
GUILD, USER, OTHER = ("12345678901234567" + str(i) for i in range(3))
MEMBER = dict(discordGuildId=GUILD, discordUserId=USER)
EVENTS = "discord_notification_events"
PREFS = "discord_notification_preferences"
PROFILES = "discord_community_profiles"
TICKETS = "support/tickets/"
# The first grant has no profile row yet. Hold the same keys as xp.rt.
MESSAGE_LOCK = f"SELECT pg_advisory_xact_lock(71003,hashtext('{GUILD}:{USER}'))"
PROFILE_LOCK = f"SELECT pg_advisory_xact_lock(71004,hashtext('{GUILD}:{USER}'))"


def bot(s, path, body=None, expected=200):
    status, reply = outside.bot_request(s, path, body)
    assert status == expected, (path, status)
    return reply


def link(name="b", user=USER, kinds=()):
    actor = recording("players")["users"][name]
    sql(f"""INSERT INTO discord_account_links(id,discord_guild_id,discord_user_id,account_id,updated_at)
            VALUES(gen_random_uuid()::text,'{GUILD}','{user}','{actor["accountId"]}',now());""")
    for kind in kinds:
        sql(f"""INSERT INTO {PREFS}(id,discord_guild_id,discord_user_id,type,enabled,updated_at)
                VALUES(gen_random_uuid()::text,'{GUILD}','{user}','{kind}',true,now());""")


def events(kind):
    return [(who, json.loads(payload)) for who, payload in
            sql(f"SELECT discord_user_id,payload FROM {EVENTS} WHERE type='{kind}' ORDER BY discord_user_id")]


def messages(program):
    rows.load(rows.tables())
    message = dict(**MEMBER, channelId=OTHER, messageId=USER, messageFingerprint="a" * 64)
    with server(standstill(program), **ON) as s:
        def send(**patch):
            return bot(s, "xp/messages", {**message, **patch})["result"]
        first = send()
        assert first["eligible"] and 5 <= first["xpGranted"] <= 12
        sql(f"UPDATE {PROFILES} SET excluded_from_xp=true")
        assert send()["reason"] == "already_processed"
        assert send(messageId=OTHER)["reason"] == "excluded_from_xp"
        sql(f"""UPDATE {PROFILES} SET excluded_from_xp=false,xp=99,daily_xp=499;
                UPDATE discord_xp_events SET created_at=created_at-interval '600 seconds'""")
        assert send(messageId=OTHER)["reason"] == "duplicate_fingerprint"
        sql("UPDATE discord_xp_events SET created_at=created_at-interval '1 millisecond'")
        last = send(messageId=OTHER)
        assert (last["previousLevel"], last["newLevel"], last["xpGranted"]) == (1, 2, 1), "daily limit"
        change = dict(messageId=GUILD, messageFingerprint="b" * 64)
        assert send(**change)["reason"] == "daily_cap"
        sql(f"UPDATE {PROFILES} SET daily_xp_date=daily_xp_date-1")
        assert send(**change)["xpGranted"] >= 5
        role = dict(**MEMBER, profileId=first["profileId"], roleId=OTHER, level=9, syncedAt="2026-01-02T03:04:05.123456Z")
        bot(s, "xp/role-sync", {**role, "discordUserId": OTHER}, 404)
        assert bot(s, "xp/role-sync", role)["roleSync"]["lastRoleSyncAt"] == "2026-01-02T03:04:05.123Z"
        del role["syncedAt"]
        bot(s, "xp/role-sync", role)
        assert sql(f"SELECT level,last_role_sync_at=last_xp_granted_at FROM {PROFILES}") == [["2", "t"]]

    rows.load(rows.tables())
    with server(standstill(program), **ON) as s:
        def draw(suffix, **patch):
            headers = {"x-pocketrealm-bot-key": outside.BOT_KEY, "x-request-id": "49b2bb4e-0000-4000-8000-" + suffix}
            status, reply, _ = s.ask("POST", outside.DISCORD + "xp/messages", body={**message, **patch}, headers=headers)
            assert status == 200
            return reply["result"]

        first = draw("0000c5d60fe5")
        assert first["xpGranted"] == 6
        sql(f"UPDATE {PROFILES} SET daily_xp=494,daily_xp_date='2026-06-17'")
        balance = f"SELECT xp,daily_xp,(SELECT count(*) FROM discord_xp_events) FROM {PROFILES}"
        assert draw("000000000001", channelId=GUILD, messageId=OTHER)["reason"] == "duplicate_fingerprint"
        assert sql(balance) == [["6", "494", "1"]]
        assert draw("000026f5b720", messageId=GUILD, messageFingerprint="b" * 64)["xpGranted"] == 6
        assert sql(balance) == [["12", "500", "2"]]
        for fraction, millis in (("", "000"), (".12", "120")):
            at = "2026-06-17T12:00:05"
            role = dict(**MEMBER, profileId=first["profileId"], roleId=OTHER, level=1, syncedAt=at + fraction + "Z")
            assert bot(s, "xp/role-sync", role)["roleSync"]["lastRoleSyncAt"] == at + "." + millis + "Z"
            assert sql(f"SELECT last_role_sync_at=TIMESTAMP '{at}.{millis}' FROM {PROFILES}") == [["t"]]


def adjustments(program):
    rows.load(rows.tables())
    with server(program, **ON) as s:
        def adjust(amount, status=200):
            return bot(s, "xp/adjustments", dict(discordGuildId=GUILD, actorDiscordUserId=OTHER,
                       targetDiscordUserId=USER, amount=amount, reason="  prize  "), status)
        assert adjust(-1)["adjustment"]["profileId"] is None
        assert adjust(400)["adjustment"]["newLevel"] == 3
        replies = contend(PROFILE_LOCK, lambda: adjust(-300), lambda: adjust(-300))
        assert sorted(r["adjustment"]["newXp"] for r in replies) == [0, 100]
        audit = "discord_bot_audit_events"
        assert sql(f"""SELECT metadata->>'appliedAmount' FROM {audit}
                       WHERE metadata->>'amount'='-300' ORDER BY 1""") == [["-100"], ["-300"]]
        with rounds.refuse_insert(audit, "NEW.status='success'"):
            adjust(8, 500)
        assert sql(f"SELECT xp,daily_xp,level FROM {PROFILES}") == [["0", "0", "1"]]
        assert sql(f"SELECT error_code,metadata->>'reason' FROM {audit} WHERE status='failed'") == [
            ["DISCORD_STAFF_XP_ADJUST_FAILED", "prize"]]
        sql(f"UPDATE {PROFILES} SET xp=1600,level=1,daily_xp=17")
        debit = adjust(-600)["adjustment"]
        expected = dict(previousXp=1600, previousLevel=5, newXp=1000, newLevel=4)
        assert expected.items() <= debit.items()
        saved, = sql(f"SELECT metadata FROM {audit} WHERE status='success' AND metadata->>'amount'='-600'")
        assert dict(**expected, appliedAmount=-600).items() <= json.loads(saved[0]).items()
        adjust(4294967295, 500)
        assert sql(f"SELECT status,error_code FROM {audit} WHERE metadata->>'amount'='4294967295'") == [
            ["failed", "DISCORD_STAFF_XP_ADJUST_FAILED"]]
        assert sql(f"SELECT xp,level,daily_xp FROM {PROFILES}") == [["1000", "4", "17"]]
        assert not sql("SELECT id FROM discord_xp_events")


def race(program):
    rows.load(rows.tables())
    message = dict(**MEMBER, channelId=OTHER, messageId=USER, messageFingerprint="a" * 64)
    with server(program, WORKERS=4, **ON) as s:
        def send(data):
            return bot(s, "xp/messages", data)["result"]["reason"]
        answers = contend(MESSAGE_LOCK, lambda: send(message), lambda: send(message))
        assert sorted(answers) == ["already_processed", "granted"]
        sql(f"UPDATE {PROFILES} SET daily_xp=499")
        def last(key, char):
            return send({**message, "messageId": key, "messageFingerprint": char * 64})
        answers = contend(PROFILE_LOCK, lambda: last(OTHER, "b"), lambda: last(GUILD, "c"))
        assert sorted(answers) == ["daily_cap", "granted"]
        assert sql(f"SELECT daily_xp,(SELECT count(*) FROM discord_xp_events) FROM {PROFILES}") == [["500", "2"]]


REPORT = dict(**MEMBER, privacy="private", category="bug", area="combat", title="Note to a@b.invalid",
              description="The private description.", attachments=[dict(name="image", url="https://example.invalid/one")])


def tickets(program):
    rows.load(rows.tables())
    with server(program, WORKERS=4, **ON) as s:
        bot(s, "reports", REPORT, 404)
        link()
        public = bot(s, "reports", REPORT, 201)["ticket"]["publicId"]
        path = TICKETS + public + "/"
        view = bot(s, TICKETS + "unposted")["tickets"][0]
        assert view["title"] == "Note to [redacted-email]" and view["summary"].startswith("Private report body withheld.")
        bot(s, path + "action-context", expected=404)
        def claim(message):
            return outside.bot_request(s, path + "triage-message",
                                       dict(guildId=GUILD, triageChannelId=OTHER, triageMessageId=message))[0]
        lock = f"SELECT 1 FROM support_tickets WHERE public_id='{public}' FOR UPDATE"
        assert sorted(contend(lock, lambda: claim(USER), lambda: claim(OTHER))) == [200, 409]
        context = bot(s, path + "action-context")["ticket"]
        assert context["reporterDiscordUserId"] == USER and context["threadId"] is None
        assert claim(context["triageMessageId"]) == 200
        assert not bot(s, TICKETS + "unposted")["tickets"]
        actor = dict(actorDiscordUserId=OTHER)
        bot(s, path + "archive-thread", actor)
        thread = dict(threadId=OTHER, createdByDiscordUserId=USER)
        bot(s, path + "thread", thread)
        bot(s, path + "thread", {**thread, "threadId": USER}, 409)
        bot(s, path + "archive-thread", actor)
        assert sql("SELECT status,archived_at IS NOT NULL FROM support_ticket_discord_threads") == [["thread_created", "t"]]
        def reject():
            return outside.bot_request(s, path + "status", dict(status="rejected", **actor))[0]

        changes = f"""SELECT e.from_status,e.to_status FROM support_ticket_events e
            JOIN support_tickets t ON t.id=e.ticket_id
            WHERE t.public_id='{public}' AND e.event_type='status_changed' ORDER BY e.from_status"""
        assert contend(lock, reject, reject) == (200, 200)
        assert sql(changes) == [["new", "rejected"]]
        stamp = "2020-01-02 03:04:05.123"
        sql(f"UPDATE support_tickets SET closed_at='{stamp}' WHERE public_id='{public}'")
        for _ in range(2):
            bot(s, path + "status", dict(status="closed", **actor))
        assert sql("SELECT status,closed_at FROM support_tickets") == [["closed", stamp]]
        assert sql(changes) == [["new", "rejected"], ["rejected", "closed"]]
        bot(s, path + "status", dict(status="accepted", **actor))
        assert sql("SELECT status,closed_at IS NULL FROM support_tickets") == [["accepted", "t"]]
        assert sql("SELECT count(*) FROM support_ticket_events") == [["4"]]
        staff_pages(s, rounds.login(s)[-1])

    rows.load(rows.tables())
    link()
    sql("""INSERT INTO seasons(id,name,status,starts_at,ends_at)
           VALUES ('s1','Winter','active',now()-interval '1 day',now()+interval '1 day');
           UPDATE players SET season_id='s1' WHERE id IN
           (SELECT a.active_player_id FROM accounts a JOIN discord_account_links l ON l.account_id=a.id)""")
    with server(program, **ON) as s:
        report = dict(REPORT, expectedBehavior="Door opens", actualBehavior="Door jams", title=" ".join(["a@b.co"] * 6))
        public = bot(s, "reports", report, 201)["ticket"]["publicId"]
        assert sql(f"""SELECT expected_behavior,actual_behavior,season_id,realm_label FROM support_tickets
            WHERE public_id='{public}'""") == [["Door opens", "Door jams", "s1", "Winter"]]
        view, = bot(s, TICKETS + "unposted")["tickets"]
        assert view["publicId"] == public and view["realmLabel"] == "Winter"
        assert view["title"] == " ".join(["[redacted-email]"] * 6)[:77].rstrip() + "..."
        assert len(view["title"]) == 80 and view["summary"].startswith("Private report body withheld.")


def staff_pages(s, admin):
    # Even a short page would exceed the database reply limit with its unused attachments.
    path = "/api/v1/support/tickets"
    for first, last in ((1, 187), (188, 501)):
        sql(f"""INSERT INTO support_tickets(id,public_id,source,privacy,category,area,title,description,
                staff_notes,reporter_account_id,reporter_display_name,realm_label,attachment_metadata,created_at,updated_at)
            SELECT 'wide-'||i,'Report-'||i,'web','private','bug','other','Issue','private-body-'||i,
                'private-note-'||i,reporter_account_id,'Tester','World',jsonb_build_array(jsonb_build_object('name','image',
                'url','data:image/png;base64,'||repeat('A',90000))),timestamp '2020-01-01' + i * interval '1 second',now()
            FROM support_tickets CROSS JOIN generate_series({first},{last}) i WHERE status='accepted'""")
        if last > 500:
            sql("""UPDATE support_tickets SET description=rpad(description,4000,chr(30000)),
                staff_notes=rpad(staff_notes,4000,chr(30000)),expected_behavior=rpad('private-expected',2000,chr(30000)),
                actual_behavior=rpad('private-actual',2000,chr(30000)),reproduction_steps=rpad('private-steps',3000,chr(30000))
                WHERE status='new'""")
        limit = min(last, 500)
        status, data, _ = s.ask("GET", path + f"?limit={limit}", admin)
        assert status == 200 and data["hasMore"] == (last > limit), ('ticket page', status)
        expected = [f"Report-{i}" for i in range(1, limit + 1)]
        assert [item["id"] for item in data["tickets"]] == expected
        for i, item in enumerate(data["tickets"], 1):
            body, notes = f"private-body-{i}", f"private-note-{i}"
            if last > 500:
                body, notes = body.ljust(4000, chr(30000)), notes.ljust(4000, chr(30000))
                for label, size in (("Expected", 2000), ("Actual", 2000), ("Steps", 3000)):
                    body += f"\n\n{label}: " + ("private-" + label.lower()).ljust(size, chr(30000))
            assert item["body"] == body and item["staffNotes"] == notes
        connection, _ = s.send("GET", path + f"/export?limit={limit}", admin)
        with connection.getresponse() as reply:
            assert reply.status == 200 and (reply.headers.get("x-truncated") == "true") == (last > limit)
            records = [json.loads(line) for line in reply.read().splitlines()]
        connection.close()
        assert [row["id"] for row in records] == expected
        for row in records:
            assert row["body"] == "Private report body withheld. Review in staff support tools."
            assert "private-" not in json.dumps(row) and "staffNotes" not in row


def notices(program):
    rows.load(rows.tables())
    with server(program, **ON) as s:
        path = "notifications/preferences"
        read = path + "?guildId=" + GUILD + "&discordUserId=" + USER
        assert outside.bot_request(s, read)[0] == 404, "unlinked preferences"
        link()
        prefs = bot(s, read)["preferences"]
        assert len(prefs) == 7 and all(not item["enabled"] for item in prefs)
        for enabled in (True, False, True):
            bot(s, path, dict(**MEMBER, type="turns_capped", enabled=enabled))
            assert sql(f"SELECT armed FROM {PREFS}") == [["t" if enabled else "f"]]
            sql(f"UPDATE {PREFS} SET armed=false")
        a, b = [r[0] for r in sql(f"""INSERT INTO {EVENTS}(id,discord_guild_id,type,payload)
                     SELECT gen_random_uuid()::text,'{GUILD}','boss_appeared','{{}}' FROM generate_series(1,2) RETURNING id""")]
        def ack(delivered, failed):
            return bot(s, "notifications/ack", dict(deliveredIds=delivered, failedIds=failed))["result"]
        before = receipts()
        assert ack([], []) == dict(delivered=0, failed=0)
        assert receipts() == before, "empty acknowledgement used the board"
        bot(s, "notifications/ack", dict(deliveredIds=[]), 400)
        assert s.ask("POST", outside.DISCORD + "notifications/ack", body=dict(deliveredIds=[], failedIds=[]))[0] == 401
        pending = "notifications/pending"
        assert len(bot(s, pending + "?limit=1")["events"]) == 1
        assert len(bot(s, pending)["events"]) == 2
        assert ack([a, a], [b, b]) == dict(delivered=1, failed=1)
        for i in range(5):
            assert ack([a], [b]) == dict(delivered=0, failed=int(i < 4))
        assert not bot(s, pending)["events"]
        assert ack([b], []) == dict(delivered=1, failed=0)
        assert sql(f"SELECT attempts FROM {EVENTS} WHERE failed_at IS NOT NULL AND delivered_at IS NOT NULL") == [["5"]]
        batch = sql(f"""WITH added AS (INSERT INTO {EVENTS}(id,discord_guild_id,type,payload,created_at)
            SELECT gen_random_uuid()::text,'{GUILD}','boss_appeared','{{}}',now()+i*interval '1 ms'
            FROM generate_series(1,100) i RETURNING id,created_at)
            SELECT id FROM added ORDER BY created_at""")
        ids = [row[0] for row in batch]
        assert [e["id"] for e in bot(s, pending + "?limit=50")["events"]] == ids[:50]
        assert ack(ids, []) == dict(delivered=100, failed=0)
        assert not bot(s, pending)["events"]
        assert ack(ids, []) == dict(delivered=0, failed=0)
        assert sql(f"""SELECT count(*) FROM {EVENTS} WHERE id NOT IN ('{a}','{b}')
            AND delivered_at IS NOT NULL AND attempts=0""") == [["100"]]


def webhook(program):
    rows.load(rows.tables())
    link()
    proxy = Proxy()
    with outside.certified() as path, tempfile.TemporaryFile("w+") as log:
        with outside.service(path, 204, (400, b"private failure"), 503, "break", "hold", 204) as (box, settings):
            settings["DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL"] = box.url + "/trial/secret"
            with server(program, proxy.url, log=log, **settings, **ON) as s:
                with rounds.refuse_insert("support_ticket_events"):
                    bot(s, "reports", REPORT, 500)
                assert sql("SELECT count(*) FROM support_tickets") == [["0"]]
                ids = []
                for cut in ["before", "after", None, None, None, None]:
                    proxy.plan = cut
                    start = time.monotonic()
                    ids.append(bot(s, "reports", REPORT, 201)["ticket"]["publicId"])
                    assert time.monotonic() - start < 4 and proxy.plan is None
                deadline = time.monotonic() + 12
                while len(box.received) < len(ids):
                    assert time.monotonic() < deadline, len(box.received)
                    time.sleep(.02)
                assert len(box.received) == len(ids)
                for public, (method, target, _, body) in zip(ids, box.received):
                    assert method == "POST" and target == "/trial/secret"
                    embed = json.loads(body)["embeds"][0]
                    assert embed["title"] == public + ": Note to [redacted-email]"
                    assert embed["fields"][3]["value"] == "Reporter " + public
                    assert REPORT["description"].encode() not in body
                assert sql("SELECT count(*) FROM support_tickets WHERE discord_message_id IS NULL") == [["6"]]
        log.seek(0)
        lines = log.read()
        assert "private failure" not in lines and "/trial/secret" not in lines and REPORT["title"] not in lines
        assert lines.count("warning support triage delivery failed") == 4

    rows.load(rows.tables())
    ticket = dict(privacy="private", category="bug", area="other", title="A lost map", description="The map disappeared.")
    with outside.certified() as path, tempfile.TemporaryFile() as log, outside.service(path, 302, 204) as (box, settings):
        with server(program, log=log, DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL=box.url + "/reports", **settings) as s:
            actor = rounds.login(s)[0]
            ids = []
            for _ in range(2):
                status, body, _ = s.ask("POST", "/api/v1/support/tickets", actor, ticket)
                assert status == 201
                ids.append(body["ticket"]["publicId"])
            assert len(set(ids)) == 2 and sql("SELECT count(*) FROM support_tickets") == [["2"]]
            bot(s, TICKETS + "unposted", expected=404)
            eventually(lambda: len(box.received) >= 2)
        assert len(box.received) == 2 and logs(log).count("warning support triage delivery failed") == 1
        for public, (method, target, _, data) in zip(ids, box.received):
            assert (method, target) == ("POST", "/reports")
            assert json.loads(data)["embeds"][0]["title"] == public + ": A lost map"
            assert ticket["description"].encode() not in data


def delivery(program):
    rows.load(rows.tables())
    link()
    proxy = Proxy()
    with outside.certified() as path:
        with outside.service(path, 204, 204) as (box, settings):
            settings["DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL"] = box.url + "/reports"
            with server(program, proxy.url, **settings, **ON) as s:
                proxy.plan = "after"
                first = bot(s, "reports", REPORT, 201)["ticket"]["publicId"]
                assert proxy.plan is None and proxy.probes > 0
                second = bot(s, "reports", REPORT, 201)["ticket"]["publicId"]
                # A single worker processes these posts in order. The second is a barrier for the first.
                deadline = time.monotonic() + 8
                while True:
                    posted = [json.loads(r[3])["embeds"][0]["title"].split(":")[0] for r in box.received]
                    if second in posted:
                        break
                    assert time.monotonic() < deadline, "second ticket missing"
                    time.sleep(.02)
                assert first in posted, "lost notice after commit"
                assert posted.count(first) == 1, "ticket posted twice"


def overlapping_scans(program):
    """The older scan reaches the preference after a newer scan has fired."""
    rows.load(rows.tables())
    link("a", USER, ["turns_capped"])
    link("b", OTHER, ["turns_capped"])
    a = recording("players")["users"]["a"]["id"]
    sql(f"""UPDATE accounts SET is_premium=false;
        INSERT INTO {EVENTS}(id,discord_guild_id,type,payload,delivered_at)
        VALUES ('pause','{GUILD}','other','{{}}',now()-interval '31 days');
        CREATE FUNCTION rattle.pause_scan() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN PERFORM pg_advisory_xact_lock(71005); RETURN OLD; END $$;
        CREATE TRIGGER pause_scan BEFORE DELETE ON {EVENTS} FOR EACH ROW EXECUTE FUNCTION rattle.pause_scan()""")
    try:
        with closing(Session()) as holder, tempfile.TemporaryFile() as log:
            holder.ask("BEGIN; SELECT pg_advisory_xact_lock(71005);")
            with server(program, ONLINE_TRIAL=0, log=log, **ON):
                # The second scan skips the locked notice. Only its scan time is after the refill.
                eventually(lambda: sql("SELECT 1 FROM pg_locks WHERE objid=71005 AND NOT granted"))
                sql(f"""UPDATE turn_banks SET current_turns=CASE WHEN player_id='{a}' THEN 64799 ELSE 20 END,
                    regen_progress=0,last_regen_at=clock_timestamp()""")
                soon(f"SELECT now() >= last_regen_at+interval '1.1 seconds' FROM turn_banks WHERE player_id='{a}'", [["t"]])
                with server(program, ONLINE_TRIAL=0, **ON):
                    soon(f"SELECT armed FROM {PREFS} WHERE discord_user_id='{USER}'", [["f"]])
                # A second, empty bank must rearm, making completion observable even on a quiet scan.
                sql(f"UPDATE {PREFS} SET armed=false WHERE discord_user_id='{OTHER}'")
                holder.ask("COMMIT;")
                eventually(lambda: "discord-turns checked 2" in logs(log))
            assert "fired 0 rearmed 1 skipped 0" in logs(log), logs(log)
            assert sql(f"SELECT armed FROM {PREFS} ORDER BY discord_user_id") == [["f"], ["t"]]
            assert len(events("turns_capped")) == 1
    finally:
        sql(f"DROP TRIGGER pause_scan ON {EVENTS}; DROP FUNCTION rattle.pause_scan()")


def clocks(program):
    rows.load(rows.tables())
    link("a", USER, ["turns_capped"])
    link("b", OTHER, ["turns_capped"])
    a = recording("players")["users"]["a"]["id"]
    sql(f"""UPDATE accounts SET is_premium=false;
        UPDATE turn_banks SET current_turns=CASE WHEN player_id='{a}' THEN 64800 ELSE 20 END,last_regen_at=now();
        INSERT INTO {EVENTS}(id,discord_guild_id,type,payload,delivered_at)
        VALUES ('old','{GUILD}','other','{{}}',now()-interval '31 days'),('young','{GUILD}','other','{{}}',now()-interval '29 days')""")
    sql("INSERT INTO rattle.cooldowns VALUES ('desk-test', 0)")
    with server(program, ONLINE_TRIAL=0):
        soon("SELECT subject FROM rattle.cooldowns WHERE subject='desk-test'", [])
    assert sql(f"SELECT count(*) FROM {EVENTS}") == [["2"]]
    sql(f"""SET TIME ZONE 'UTC';
        INSERT INTO {EVENTS}(id,discord_guild_id,type,payload,created_at,delivered_at) VALUES
        ('pending','{GUILD}','boss_appeared','{{}}',now()-interval '31 days',NULL),
        ('near','{GUILD}','other','{{}}',now()-interval '31 days',now()-interval '29 days 23 hours'),
        ('held','{GUILD}','other','{{}}',now()-interval '31 days',now()-interval '31 days')""")
    # The second Champion expires during retention, before cleanup clears the premium flag.
    sql(f"""CREATE FUNCTION rattle.refill() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN UPDATE turn_banks SET current_turns=64800,last_regen_at=clock_timestamp() WHERE player_id<>'{a}';
        UPDATE accounts SET is_premium=true,premium_expires_at=clock_timestamp()+interval '100 milliseconds'
            WHERE active_player_id<>'{a}';
        PERFORM pg_sleep(1.2); RETURN OLD; END $$;
        CREATE TRIGGER refill BEFORE DELETE ON {EVENTS} FOR EACH ROW EXECUTE FUNCTION rattle.refill()""")
    try:
        with closing(Session()) as holder:
            assert holder.ask(f"BEGIN; SELECT id FROM {EVENTS} WHERE id='held' FOR UPDATE;") == ["held"]
            with server(program, ONLINE_TRIAL=0, **ON) as app:
                try:
                    soon(f"SELECT id FROM {EVENTS} WHERE id='old'", [])
                    soon(f"SELECT count(*) FROM {EVENTS} WHERE type='turns_capped'", [["2"]])
                    assert sql(f"SELECT id FROM {EVENTS} WHERE delivered_at IS NOT NULL ORDER BY 1") == [["held"], ["near"], ["young"]]
                    assert any(e["id"] == "pending" for e in bot(app, "notifications/pending")["events"]), "pending notice deleted"
                    soon(f"SELECT discord_user_id,armed FROM {PREFS} ORDER BY 1", [[USER, "f"], [OTHER, "f"]])
                    soon(f"SELECT last_fired_at < updated_at FROM {PREFS} WHERE discord_user_id='{USER}'", [["t"]])
                finally:
                    holder.ask("ROLLBACK;")
    finally:
        sql(f"DROP TRIGGER refill ON {EVENTS}; DROP FUNCTION rattle.refill()")
        sql(f"DELETE FROM {EVENTS} WHERE id IN ('held','near','pending')")
    assert sql(f"SELECT id FROM {EVENTS} WHERE delivered_at IS NOT NULL") == [["young"]]
    assert sql(f"SELECT dedup_key LIKE 'turns_capped:{a}:%:new' FROM {EVENTS} WHERE discord_user_id='{USER}'") == [["t"]]
    assert sorted(who for who, _ in events("turns_capped")) == [USER, OTHER]
    # A repeat after premium cleanup sees the same cap. Only the explicitly rearmed user fires.
    sql(f"UPDATE accounts SET is_premium=false; UPDATE {PREFS} SET armed=true WHERE discord_user_id='{OTHER}'")
    with server(program, ONLINE_TRIAL=0, **ON):
        soon(f"SELECT count(*) FROM {EVENTS} WHERE type='turns_capped'", [["3"]])
    assert [who for who, _ in events("turns_capped")] == [USER, OTHER, OTHER]
    assert all(p["currentTurns"] == p["bankCap"] == 64800 for who, p in events("turns_capped"))
    held_preference(program, a)


def held_preference(program, player):
    rows.load(rows.tables())
    link("a", USER, ["turns_capped"])
    sql(f"""UPDATE accounts SET is_premium=false;
        UPDATE turn_banks SET current_turns=64800,last_regen_at=TIMESTAMP '2026-06-17 12:00:00'
        WHERE player_id='{player}'""")
    with closing(Session()) as holder:
        pid, = holder.ask(f"BEGIN; SELECT pg_backend_pid() FROM {PREFS} FOR UPDATE;")
        with server(program, ONLINE_TRIAL=0, WORKERS=4, **ON):
            try:
                blocked = f"""SELECT pid,xact_start FROM pg_stat_activity
                    WHERE {int(pid)}=ANY(pg_blocking_pids(pid)) AND query LIKE '%FOR UPDATE OF n%'"""
                eventually(lambda: sql(blocked), seconds=5, message="no waiting preference check")
                (worker, start), = sql(blocked)
                holder.ask(f"UPDATE {PREFS} SET enabled=false; COMMIT;")
                soon(f"SELECT pid FROM pg_stat_activity WHERE pid={worker} AND xact_start='{start}'", [])
            finally:
                holder.ask("ROLLBACK;")
    assert not events("turns_capped")
    assert sql(f"SELECT enabled,armed,last_fired_at IS NULL FROM {PREFS}") == [["f", "t", "t"]]
    name = sql(f"SELECT username FROM players WHERE id='{player}'")[0][0]
    assert name != player
    previous = "new"
    keys = set()
    for _ in range(3):
        sql(f"UPDATE {PREFS} SET enabled=true,armed=true")
        with server(program, ONLINE_TRIAL=0, **ON):
            soon(f"SELECT armed FROM {PREFS}", [["f"]])
        keys.add(f"turns_capped:{player}:1781697600000:{previous}")
        assert {row[0] for row in sql(f"SELECT dedup_key FROM {EVENTS} WHERE type='turns_capped'")} == keys
        fired = sql(f"SELECT (extract(epoch FROM last_fired_at)*1000)::bigint FROM {PREFS}")[0][0]
        assert len(fired) == 13 and (previous == "new" or fired > previous)
        previous = fired
    assert events("turns_capped") == [(USER, dict(username=name, currentTurns=64800, bankCap=64800))] * 3


def episodes(program):
    """One sweep can both skip a bad preference and serve another one. A restart retries the failure."""
    rows.load(rows.tables())
    users = recording("players")["users"]
    third, fourth = "123456789012345673", "123456789012345674"
    for name, user in zip("abcd", (USER, OTHER, third, fourth)):
        link(name, user, ["turns_capped"])
    a, _, c, _ = (users[key]["id"] for key in "abcd")
    sql(f"""UPDATE accounts SET is_premium=true,premium_expires_at=CASE WHEN active_player_id='{a}'
            THEN TIMESTAMP '2100-01-01' ELSE TIMESTAMP '2001-01-01' END;
            UPDATE turn_banks SET current_turns=CASE WHEN player_id='{a}' THEN 95039 ELSE 64800 END,
                regen_progress=90,last_regen_at=now()-interval '5 seconds';
            DELETE FROM turn_banks WHERE player_id='{c}';
            UPDATE discord_account_links SET unlinked_at=now() WHERE discord_user_id='{fourth}'""")
    banks = "SELECT player_id,current_turns,regen_progress,last_regen_at FROM turn_banks ORDER BY player_id"
    before = sql(banks)
    state = f"SELECT discord_user_id,armed FROM {PREFS} ORDER BY 1"
    with tempfile.TemporaryFile("w+") as log, rounds.refuse_insert(EVENTS, f"NEW.discord_user_id='{USER}'"):
        with server(program, ONLINE_TRIAL=0, LOG_LEVEL="info", log=log, **ON):
            soon(state, [[USER, "t"], [OTHER, "f"], [third, "t"], [fourth, "t"]])
            stop = time.monotonic() + 5
            while True:
                lines = os.pread(log.fileno(), 65536, 0).decode()
                if "discord-turns 500" in lines and "discord-turns checked" in lines:
                    break
                assert time.monotonic() < stop, lines
                time.sleep(.05)
        assert "discord-turns checked 3 fired 1 rearmed 0 skipped 2" in lines, lines
    assert [(who, p["bankCap"]) for who, p in events("turns_capped")] == [(OTHER, 64800)]
    with server(program, ONLINE_TRIAL=0, **ON):
        soon(state, [[USER, "f"], [OTHER, "f"], [third, "t"], [fourth, "t"]])
    assert [(who, p["bankCap"]) for who, p in events("turns_capped")] == [(USER, 95040), (OTHER, 64800)]
    assert sql(banks) == before
    sql(f"UPDATE {PREFS} SET armed=true,last_fired_at=NULL WHERE discord_user_id='{USER}'")
    with server(program, ONLINE_TRIAL=0, **ON):
        soon(state, [[USER, "f"], [OTHER, "f"], [third, "t"], [fourth, "t"]])
    assert len(events("turns_capped")) == 2


def concurrent_receipts(program):
    rows.load(rows.tables())
    with server(program, **ON) as s:
        sent, failed = [r[0] for r in sql(f"""INSERT INTO {EVENTS}(id,discord_guild_id,type,payload,attempts)
            SELECT gen_random_uuid()::text,'{GUILD}','boss_appeared','{{}}',4 FROM generate_series(1,2) RETURNING id""")]
        def attempt():
            return bot(s, "notifications/ack", dict(deliveredIds=[sent], failedIds=[failed]))["result"]
        lock = f"SELECT 1 FROM {EVENTS} WHERE id IN ('{sent}','{failed}') FOR UPDATE"
        results = sorted(contend(lock, attempt, attempt), key=lambda r: r["delivered"])
        assert results == [dict(delivered=0, failed=0), dict(delivered=1, failed=1)]
        assert sql(f"SELECT attempts FROM {EVENTS} WHERE failed_at IS NOT NULL") == [["5"]]


def scout(program):
    rows.load(rows.tables())
    link(kinds=["pvp_scout", "pvp_attack"])
    sql("""UPDATE players SET current_zone_id=(SELECT id FROM zones WHERE zone_type='town' LIMIT 1),
           character_level=20,current_hp=100,is_recovering=false;
           UPDATE turn_banks SET current_turns=10000; UPDATE accounts SET active_player_id=NULL""")
    for settings in ({}, ON):
        with server(program, **settings) as s:
            a, b, _, _ = rounds.login(s)
            def visit():
                assert s.ask("POST", "/api/v1/pvp/scout", a, {"targetId": b})[0] == 200
            visit()
            assert events("pvp_scout") == ([(USER, {"scouterName": "Trial"})] if settings else []), "scout notice count"
            if settings:
                with rounds.refuse_insert(EVENTS):
                    visit()
                assert sql("SELECT count(*) FROM pvp_scout_logs") == [["3"]]
                sql(f"UPDATE players SET is_bot=true WHERE id='{b}'")
                status, body, _ = s.ask("POST", "/api/v1/pvp/challenge", a, {"targetId": b})
                assert status == 200 and events("pvp_attack") == [(USER, {"attackerName": body["attackerName"]})]
                # Whoever is beaten hears of it too, although the original forgets that.
                sql(f"""DELETE FROM {EVENTS}; DELETE FROM pvp_cooldowns; UPDATE player_skills SET level=90 WHERE player_id='{a}';
                        UPDATE players SET is_bot=false,is_recovering=false,last_hp_regen_at=now(),
                            current_hp=CASE id WHEN '{a}' THEN 100 ELSE 1 END WHERE id IN ('{a}','{b}')""")
                status, body, _ = s.ask("POST", "/api/v1/pvp/challenge", a, {"targetId": b})
                assert status == 200 and body["winnerId"] == a, (status, body)
                assert events("pvp_attack") == [(USER, {"attackerName": body["attackerName"]})], "no word to the beaten player"


def launch(program):
    rounds.expedition_fixture()
    for name, user in zip("ab", (USER, OTHER)):
        link(name, user, ["expedition_recruiting"])
    with server(program, **ON) as s:
        a, *_ = rounds.login(s)
        assert s.ask("POST", "/api/v1/expedition/launch", a, {"tier": 1})[0] == 201
        assert events("expedition_recruiting") == [(who, {"tier": 1}) for who in (USER, OTHER)]


def finish(program, fail=False):
    path = rounds.before_step("conquest", "clear-room-5")["requests"][0]["url"]
    link(kinds=["expedition_finished"])
    sql("UPDATE guild_expeditions SET next_round_at=TIMESTAMP '2099-01-01'")
    if fail:
        sql("UPDATE guild_expeditions SET wipe_count=2; UPDATE guild_expedition_members SET current_hp=0")
    with server(program, **ON) as s:
        a, *_ = rounds.login(s)
        assert s.ask("POST", path, a, {})[0] == 200
        payload = dict(tier=1, outcome="failed", attempts=3) if fail else dict(tier=1, outcome="victory")
        assert events("expedition_finished") == [(USER, payload)]


def appearance(program):
    rounds.expedition_fixture()
    link(kinds=["boss_appeared"])
    link("a", OTHER, ["boss_appeared"])
    sql(f"UPDATE discord_account_links SET unlinked_at=now() WHERE discord_user_id='{OTHER}'")
    spawn = recording("bossfall")["steps"][0]["requests"][0]["body"]
    with server(program, **ON) as s:
        *_, admin = rounds.login(s)
        assert s.ask("POST", "/api/v1/admin/boss/spawn", admin, spawn)[0] == 200
        zone = sql(f"""SELECT name FROM zones WHERE id='{spawn["zoneId"]}'""")[0][0]
        assert events("boss_appeared") == [(USER, dict(bossName="Alpha Wolf", zoneName=zone))]


def kill(program):
    path = rounds.before_step("bossfall", "finish-wolf-1-resolve")["requests"][0]["url"]
    link(kinds=["boss_defeated"])
    sql("UPDATE boss_encounters SET current_hp=1,max_hp=1000000,next_round_at=TIMESTAMP '2001-01-01'")
    with server(program, **ON) as s:
        a, *_ = rounds.login(s)
        assert s.ask("GET", path, a)[0] == 200
        assert events("boss_defeated") == [(USER, {"bossName": "Alpha Wolf"})]


if __name__ == "__main__":
    cases = [messages, adjustments, race, tickets, webhook, delivery, notices, concurrent_receipts,
             clocks, overlapping_scans, episodes, scout, launch, finish, appearance, kill]
    run_tests({t.__name__: t for t in cases} | {"wipe": lambda p: finish(p, True)})
