"""Discord account and duel transactions against the disposable server."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from urllib.parse import quote
import base64
import hashlib
import hmac
import re
import time

import rows
from check import Session, contend, player, run_tests, server, soon, sql, token, waits
from outside import BOT_KEY as KEY, DISCORD as ROOT, bot_request as bot
from rounds import refuse_insert

SECRET = "test-only-dedicated-" + "b" * 32
GUILD, USER, OTHER = ("1" * 17, "2" * 18, "3" * 20)
CODE_LOCK = f"SELECT 1 FROM discord_link_codes WHERE discord_guild_id='{GUILD}' AND used_at IS NULL FOR UPDATE"


def issue(app, user, secret=SECRET):
    status, body = bot(app, "link-codes", {"discordUserId": user, "discordGuildId": GUILD})
    assert status == 201, status
    code = body["code"]
    assert re.fullmatch("[A-Z0-9]{8}", code)
    digest = hmac.digest(secret.encode(), code.encode(), "sha256").hex()
    assert sql(f"""SELECT expires_at-created_at=INTERVAL '15 minutes',used_at IS NULL FROM discord_link_codes
                   WHERE code_hash='{digest}' AND discord_user_id='{user}'""") == [["t", "t"]]
    return code


def claim(app, number, code):
    return app.ask("POST", ROOT + "link", player(number), {"code": " " + code.lower() + " "})[:2]


def unlink(app, number):
    status, body, _ = app.ask("DELETE", ROOT + "link", player(number))
    assert status == 200 and body["unlinked"] and body["link"]["roleSyncedAt"] is None


@contextmanager
def prepared(program, dedicated=True, **settings):
    sql(f"""DELETE FROM discord_duels WHERE guild_id='{GUILD}';
        DELETE FROM discord_account_links WHERE discord_guild_id='{GUILD}';
        DELETE FROM discord_link_codes WHERE discord_guild_id='{GUILD}';
        DELETE FROM activity_logs WHERE result->>'achievementId'='discord_linked' AND player_id IN ('{player(1)}','{player(2)}');
        DELETE FROM player_achievements WHERE achievement_id='discord_linked' AND player_id IN ('{player(1)}','{player(2)}');
        UPDATE accounts a SET active_player_id=p.id FROM players p
        WHERE p.account_id=a.id AND p.id IN ('{player(1)}','{player(2)}');""")
    settings["DISCORD_INTERNAL_API_KEY"] = KEY
    if dedicated:
        settings["DISCORD_LINK_CODE_SECRET"] = SECRET
    with server(program, **settings) as app:
        for number in (1, 2):
            app.tokens[player(number)] = token(player(number), accountId=f"account-{number}")
        yield app


def links(program):
    with prepared(program, False) as app:
        code = issue(app, USER, KEY)
        responses = contend(CODE_LOCK, lambda: claim(app, 1, code), lambda: claim(app, 2, code))
        assert sorted(status for status, _ in responses) == [201, 400]
        winner = 1 if responses[0][0] == 201 else 2
        link = responses[winner - 1][1]["link"]
        path = "links/" + link["id"] + "/synced"
        assert bot(app, path, {})[0] == 200
        next_code = issue(app, OTHER, KEY)
        assert claim(app, winner, next_code)[0] == 409
        unlink(app, winner)
        assert bot(app, path, {})[0] == 409
        assert claim(app, winner, next_code)[0] == 201
        path = f"users/{OTHER}/profile?guildId={GUILD}"
        assert bot(app, path)[1]["profile"]["realmLabel"] == "Preseason"
        sql("""INSERT INTO seasons(id,name,starts_at,ends_at) VALUES
               ('','Empty',now(),now()),('named','Named',now(),now())""")
        try:
            for season, label in (("named", "Named"), ("", "Preseason")):
                sql(f"UPDATE players SET season_id='{season}' WHERE id='{player(winner)}'")
                assert bot(app, path)[1]["profile"]["realmLabel"] == label, "wrong profile realm"
        finally:
            sql(f"""UPDATE players SET season_id=NULL WHERE id='{player(winner)}';
                    DELETE FROM seasons WHERE id IN ('','named')""")
        assert sql(f"""SELECT count(*) FROM player_achievements WHERE player_id='{player(winner)}'
                       AND achievement_id='discord_linked'""") == [["1"]]
        assert sql(f"""SELECT count(*) FROM activity_logs WHERE player_id='{player(winner)}'
                       AND result->>'achievementId'='discord_linked'""") == [["1"]]
    skill_snapshot(program)


def skill_snapshot(program):
    who = player(1)
    with prepared(program, KEPT_STATEMENTS=0) as app, closing(Session()) as holder:
        status, result = claim(app, 1, issue(app, USER))
        assert status == 201
        key = result["link"]["id"]
        sql(f"UPDATE discord_account_links SET linked_at=now()-interval '1 hour' WHERE id='{key}'")
        status, result = bot(app, f"links/{key}/synced", {})
        assert status == 200 and result["link"]["roleSyncedAt"] > result["link"]["linkedAt"]
        assert sql(f"SELECT role_synced_at=updated_at FROM discord_account_links WHERE id='{key}'") == [["t"]]
        holder.ask(f"""BEGIN;
            INSERT INTO seasons(id,name,status,starts_at,ends_at)
                VALUES ('skills','Winter','active',now()-interval '1 day',now()+interval '1 day');
            INSERT INTO players(id,account_id,season_id,username) VALUES ('winter','account-1','skills','WinterOne');
            CREATE TEMP TABLE saved_skills AS SELECT * FROM player_skills WHERE player_id='{who}';
            DELETE FROM player_skills WHERE player_id='{who}';
            INSERT INTO player_skills(id,player_id,skill_type,level,xp)
                VALUES ('mine','{who}','mining',2,80),('fight','winter','melee',8,800);
            COMMIT;""")
        path = f"users/{USER}/skills?guildId={GUILD}"
        try:
            with ThreadPoolExecutor(1) as pool:
                pid, = holder.ask("BEGIN; LOCK TABLE player_skills IN ACCESS EXCLUSIVE MODE; SELECT pg_backend_pid();")
                try:
                    reading = pool.submit(bot, app, path)
                    soon(f"""SELECT count(*) FROM pg_stat_activity a JOIN pg_locks l USING(pid)
                        WHERE {int(pid)}=ANY(pg_blocking_pids(a.pid)) AND a.query LIKE '%FROM player_skills%'
                        AND l.relation='discord_account_links'::regclass AND l.granted AND l.mode='AccessShareLock'""",
                         [["1"]], seconds=2)
                    holder.ask("""UPDATE accounts SET active_player_id='winter' WHERE id='account-1';
                                  UPDATE player_skills SET level=3 WHERE id='mine'; COMMIT;""")
                finally:
                    holder.ask("ROLLBACK;")
                assert reading.result() == (200, dict(skills=[dict(skillType="mining", level=2, xp=80)]))
                assert bot(app, path) == (200, dict(skills=[dict(skillType="melee", level=8, xp=800)]))
        finally:
            holder.ask(f"""UPDATE accounts SET active_player_id='{who}' WHERE id='account-1';
                DELETE FROM player_skills WHERE id IN ('mine','fight');
                INSERT INTO player_skills SELECT * FROM saved_skills;
                DELETE FROM players WHERE id='winter'; DELETE FROM seasons WHERE id='skills';""")


def code_lifetime(program):
    with prepared(program) as app:
        code = issue(app, USER)
        assert claim(app, 1, code)[0] == 201
        unlink(app, 1)
        assert claim(app, 2, code)[0] == 400, "used code accepted"
        expired = issue(app, OTHER)
        sql(f"UPDATE discord_link_codes SET expires_at=created_at-interval '1 second' WHERE discord_user_id='{OTHER}'")
        assert claim(app, 2, expired)[0] == 400, "expired code accepted"


def conflicts(program):
    with prepared(program) as app:
        one, two = issue(app, USER), issue(app, USER)
        results = contend(CODE_LOCK, lambda: claim(app, 1, one), lambda: claim(app, 2, two))
        assert sorted(status for status, _ in results) == [201, 409]
        a = 1 if results[0][0] == 201 else 2
        assert results[2 - a][1]["error"]["code"] == "DISCORD_USER_ALREADY_LINKED"
        unlink(app, a)
        pending = two if a == 1 else one
        third = issue(app, OTHER)
        # One board serializes requests by player. A second process competes for the same player row.
        with server(program, DISCORD_INTERNAL_API_KEY=KEY, DISCORD_LINK_CODE_SECRET=SECRET) as other:
            other.tokens.update(app.tokens)
            results = contend(CODE_LOCK, lambda: claim(app, 1, pending), lambda: claim(other, 1, third))
        assert sorted(status for status, _ in results) == [201, 409]
        assert sql(f"""SELECT count(*) FROM discord_link_codes WHERE discord_guild_id='{GUILD}' AND used_at IS NULL""") == [["1"]]


def players():
    ids = f"('{player(1)}','{player(2)}')"
    return sql(f"""SELECT to_jsonb(p)-'last_active_at' FROM players p WHERE id IN {ids} ORDER BY id;
        SELECT to_jsonb(b) FROM turn_banks b WHERE player_id IN {ids} ORDER BY player_id;
        SELECT to_jsonb(s) FROM skill_point_allocations s WHERE player_id IN {ids} ORDER BY player_id;
        SELECT to_jsonb(r) FROM pvp_ratings r WHERE player_id IN {ids} ORDER BY player_id;
        SELECT to_jsonb(i) FROM items i WHERE owner_id IN {ids} ORDER BY id;""")


def challenge(app):
    status, body = bot(app, "duels", {"guildId": GUILD, "channelId": GUILD,
                           "challengerDiscordUserId": USER, "targetDiscordUserId": OTHER})
    assert status == 201
    duel = body["duel"]
    assert sql(f"""SELECT to_char(expires_at,'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"')
                    FROM discord_duels WHERE id='{duel["id"]}'""") == [[duel["expiresAt"]]]
    return duel["id"]


def retry_duel(app):
    duel = challenge(app)
    path = f"duels/{duel}/"
    accept = {"acceptedByDiscordUserId": OTHER}
    sql(f"""BEGIN;
        CREATE TABLE duel_stats AS SELECT id,attributes FROM players WHERE id IN ('{player(1)}','{player(2)}');
        UPDATE players SET attributes=jsonb_set(attributes,'{{vitality}}',
            CASE WHEN id='{player(1)}' THEN '1'::jsonb ELSE '20'::jsonb END) WHERE id IN (SELECT id FROM duel_stats);
        INSERT INTO combat_templates(id,player_id,name,is_active,updated_at)
            VALUES ('ward-plan','{player(1)}','Ward',true,now());
        INSERT INTO combat_template_slots(id,template_id,sort_order,action_id) VALUES ('ward-slot','ward-plan',0,'ward');
        COMMIT""")
    try:
        before = players()
        sql(f"""CREATE FUNCTION skip_duel() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RETURN NULL; END $$;
                CREATE TRIGGER skip_duel BEFORE UPDATE ON discord_duels FOR EACH ROW
                WHEN (NEW.id='{duel}' AND NEW.status='completed') EXECUTE FUNCTION skip_duel()""")
        try:
            status, body = bot(app, path + "resolve", accept)
            assert status == 409 and body["error"]["code"] == "DISCORD_DUEL_COMPLETION_CONFLICT"
            assert sql(f"""SELECT status,accepted_at IS NULL,completed_at IS NULL FROM discord_duels
                           WHERE id='{duel}'""") == [["pending", "t", "t"]]
        finally:
            sql("DROP TRIGGER skip_duel ON discord_duels; DROP FUNCTION skip_duel()")
        status, body = bot(app, path + "resolve", accept)
        assert status == 200 and body["duel"]["status"] == "completed" and players() == before
        summary = body["duel"]["summary"]
        assert summary["targetMaxHp"] > summary["challengerMaxHp"]
        mana = summary["challengerManaRemaining"]
        assert mana < summary["challengerMaxMana"]
        assert sql(f"""SELECT summary->'challengerManaRemaining'=combat_log->-1->'combatantAManaAfter'
                       FROM discord_duels WHERE id='{duel}' AND status='completed'""") == [["t"]]
        assert bot(app, path + "replay")[1]["replay"]["summary"]["challengerManaRemaining"] == mana
    finally:
        sql("""DELETE FROM combat_templates WHERE id='ward-plan';
            UPDATE players p SET attributes=d.attributes FROM duel_stats d WHERE p.id=d.id;
            DROP TABLE duel_stats""")


def duels(program):
    with prepared(program) as app:
        for n, user in [(1, USER), (2, OTHER)]:
            assert claim(app, n, issue(app, user))[0] == 201
        retry_duel(app)
        with ThreadPoolExecutor(1) as pool, closing(Session()) as holder:
            holder.ask("BEGIN; LOCK TABLE discord_account_links IN ACCESS EXCLUSIVE MODE;")
            pending = pool.submit(challenge, app)
            waits()
            time.sleep(.3)
            holder.ask("ROLLBACK;")
            duel = pending.result()
        assert sql(f"""SELECT expires_at-created_at >= interval '120.25 seconds'
                       FROM discord_duels WHERE id='{duel}'""") == [["t"]], "duel lost lookup time"
        path = f"duels/{duel}/"
        lock = f"SELECT 1 FROM discord_duels WHERE id='{duel}' FOR UPDATE"
        results = contend(lock, lambda: bot(app, path + "message", {"messageId": USER}),
                          lambda: bot(app, path + "message", {"messageId": OTHER}))
        assert sorted(status for status, _ in results) == [200, 409]
        unlink(app, 2)
        sql(f"UPDATE players SET current_hp=1,current_mana=0,current_stamina=0 WHERE id='{player(2)}'")
        before = players()

        def resolve():
            return bot(app, path + "resolve", {"acceptedByDiscordUserId": OTHER})

        sql("""CREATE FUNCTION refuse_duel() RETURNS trigger LANGUAGE plpgsql AS $$
               BEGIN RAISE EXCEPTION 'trial'; END $$;
               CREATE TRIGGER refuse_duel BEFORE UPDATE ON discord_duels FOR EACH ROW
               WHEN (NEW.status='completed') EXECUTE FUNCTION refuse_duel();""")
        try:
            assert resolve()[0] == 500
            assert sql(f"SELECT status,accepted_at IS NULL FROM discord_duels WHERE id='{duel}'") == [["pending", "t"]]
        finally:
            sql("DROP TRIGGER refuse_duel ON discord_duels; DROP FUNCTION refuse_duel();")
        results = contend(lock, resolve, resolve)
        assert sorted(status for status, _ in results) == [200, 409], "duel resolved twice"
        assert sql(f"""SELECT status,completed_at=accepted_at
                       FROM discord_duels WHERE id='{duel}'""") == [["completed", "t"]]
        assert players() == before
        first = next(data["duel"]["replay"] for status, data in results if status == 200)
        assert first == bot(app, path + "replay")[1]["replay"]
        assert first["entries"] and len(first["entries"]) <= 10
        assert not bot(app, path + "replay?page=100")[1]["replay"]["entries"]


def final_read(program):
    with prepared(program) as app:
        for n, user in [(1, USER), (2, OTHER)]:
            assert claim(app, n, issue(app, user))[0] == 201
        unreadable, gone = challenge(app), challenge(app)
        # A timestamp outside the integer range fails only when the reply reads it back.
        sql(f"""CREATE FUNCTION after_duel() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.id='{gone}' THEN DELETE FROM discord_duels WHERE id=NEW.id;
                    ELSE UPDATE discord_duels SET expires_at='infinity' WHERE id=NEW.id;
                    END IF;
                    RETURN NEW;
                END $$;
                CREATE TRIGGER after_duel AFTER UPDATE OF status ON discord_duels FOR EACH ROW
                WHEN (NEW.status='completed') EXECUTE FUNCTION after_duel();""")
        accept = {"acceptedByDiscordUserId": OTHER}
        try:
            assert bot(app, f"duels/{unreadable}/resolve", accept)[0] == 500
            assert bot(app, f"duels/{gone}/resolve", accept)[0] == 404
        finally:
            sql("DROP TRIGGER after_duel ON discord_duels; DROP FUNCTION after_duel();")
        saved = sql(f"""UPDATE discord_duels SET expires_at=created_at+INTERVAL '2 minutes'
                        WHERE id IN ('{unreadable}','{gone}') RETURNING id,status,completed_at=accepted_at;""")
        assert saved == [[unreadable, "completed", "t"]], "a failed reply undid the completed duel"
        assert bot(app, f"duels/{unreadable}/resolve", accept)[0] == 409
        assert bot(app, f"duels/{unreadable}/replay")[1]["replay"]["entries"]
        potion_log(app)


def potion_log(app):
    sql(f"""INSERT INTO combat_templates(id,player_id,name,is_active,updated_at)
            VALUES ('duel-plan','{player(1)}','Potion',true,now());
        INSERT INTO combat_template_slots(id,template_id,sort_order,action_id,condition_type,resource,threshold,then_action_id)
            VALUES ('duel-slot','duel-plan',0,'use_hp_potion','resource_below','hp',50,'use_mana_potion')""")
    try:
        for action, kind in (("use_mana_potion", "potion"), ("use_cleanse_potion", "cleanse potion"),
                             ("use_resist_potion", "buff potion"), ("use_elixir_of_power", "buff potion")):
            sql(f"UPDATE combat_template_slots SET then_action_id='{action}' WHERE id='duel-slot'")
            duel = challenge(app)
            status, body = bot(app, f"duels/{duel}/resolve", {"acceptedByDiscordUserId": OTHER})
            assert status == 200, status
            entries = body["duel"]["replay"]["entries"]
            assert any(e["message"].endswith(f"tries to drink a {kind} but has none left!") for e in entries), entries[:2]
            assert bot(app, f"duels/{duel}/replay")[1]["replay"]["entries"] == entries
    finally:
        sql("DELETE FROM combat_templates WHERE id='duel-plan'")


def failures(program):
    with prepared(program) as app:
        # Reject five draws, then delay the next collision. Sequence advances survive rollback.
        code = issue(app, USER)
        sql("""CREATE SEQUENCE attempts;
            CREATE FUNCTION collide() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN IF nextval('attempts') <= 6 THEN
                IF currval('attempts') = 6 THEN PERFORM pg_sleep(.3); END IF;
                NEW.code_hash := (SELECT code_hash FROM discord_link_codes LIMIT 1);
            ELSIF NEW.created_at < now() AT TIME ZONE 'UTC' + interval '250 milliseconds' THEN
                RAISE EXCEPTION 'code lifetime includes the failed draw';
            END IF;
            RETURN NEW; END $$;
            CREATE TRIGGER collide BEFORE INSERT ON discord_link_codes FOR EACH ROW EXECUTE FUNCTION collide();""")
        try:
            status, body = bot(app, "link-codes", {"discordUserId": OTHER, "discordGuildId": GUILD})
            assert status == 500 and body["error"]["code"] == "DISCORD_LINK_CODE_GENERATION_FAILED"
            assert sql("SELECT last_value FROM attempts") == [["5"]]
            issue(app, OTHER)
            assert sql("SELECT last_value FROM attempts") == [["7"]]
        finally:
            sql("DROP TRIGGER collide ON discord_link_codes; DROP FUNCTION collide(); DROP SEQUENCE attempts;")
        with refuse_insert("activity_logs", "NEW.activity_type='achievement'"):
            assert claim(app, 1, code)[0] == 500
        assert app.ask("GET", ROOT + "link", player(1))[1]["linked"]
        assert claim(app, 1, code)[0] == 400
        assert sql(f"""SELECT count(*) FROM player_achievements WHERE player_id='{player(1)}'
                       AND achievement_id='discord_linked'""") == [["1"]]


def catalogue(program):
    raw = b'{"match":null,"suggestions":[]}'
    tag = 'W/"%x-%s"' % (len(raw), base64.b64encode(hashlib.sha1(raw).digest()).decode().rstrip("="))
    with prepared(program) as app:
        for kind in ("items", "mobs", "resources"):
            path = ROOT + kind + "/lookup?q=NoSuchThing"
            headers = {"x-pocketrealm-bot-key": KEY, "If-None-Match": tag}
            assert app.ask("GET", path, headers=headers)[0] == 304, "miss validator changed"

    rows.load(rows.tables())
    with server(program, DISCORD_INTERNAL_API_KEY=KEY) as app:
        def search(area, query):
            path = "wiki/search" if area == "wiki" else area + "/lookup"
            status, reply = bot(app, path + "?q=" + quote(query))
            assert status == 200, (area, query, status)
            return reply

        sword = search("items", "Wooden\ufeffSword")["match"]
        assert sword["name"] == "Wooden Sword"
        assert (sword["requiredSkill"], sword["requiredLevel"], sword["weightClass"]) == ("melee", 1, None)
        assert search("items", "Cloth Satchel")["match"]["stats"] == [dict(key="inventorySlots", value=8)]
        miss = search("items", "Copper Ore\U0001f600\U0001f600")
        assert miss["match"] is None and "Copper Ore" not in miss["suggestions"]
        page = search("wiki", "arena")["results"][0]
        assert page["title"] == "PvP Combat" and page["url"].endswith("/wiki/pvp/combat")
        assert search("mobs", "Dark Treant")["match"]["zones"] == ["Deep Forest", "Ancient Grove"]
        sql("UPDATE zones SET difficulty=3 WHERE id='49b2bb4e-0000-4000-8000-000000000004'")
        ore = search("resources", "Tin Ore")["match"]["resources"][0]
        assert [zone["name"] for zone in ore["zones"]] == ["Deep Forest", "Cave Entrance"]


def ingredients(program):
    sql("""INSERT INTO item_templates(id,name,item_type,max_durability) VALUES ('hammer','Trial Hammer','weapon',99);
        INSERT INTO crafting_recipes(id,skill_type,required_level,result_template_id,turn_cost,xp_reward,materials)
        VALUES ('craft','weaponsmithing',1,'hammer',1,5,'[{"templateId":"absent"},{"templateId":"absent","quantity":null},
                {"templateId":"absent","quantity":2}]')""")
    try:
        with prepared(program) as app:
            path = "items/lookup?q=Trial%20Hammer"
            status, body = bot(app, path)
            assert status == 200 and list(body) == ["suggestions", "match"]
            items = body["match"]["sources"]["craft"]["materials"]
            sql("""UPDATE crafting_recipes SET materials='[null]' WHERE id='craft'""")
            malformed = bot(app, path)[0]
            unknown = dict(name="Unknown material")
            assert (items, malformed) == ([unknown, dict(unknown, quantity=None), dict(unknown, quantity=2)], 500), (items, malformed)
            status, body = bot(app, "items/lookup?q=Trial")
            assert status == 200 and list(body) == ["match", "suggestions"] and "Trial Hammer" in body["suggestions"]
    finally:
        sql("DELETE FROM crafting_recipes WHERE id='craft'; DELETE FROM item_templates WHERE id='hammer'")


def season_rank(program):
    who = player(1)
    path = f"users/{USER}/rank/skill_mining?guildId={GUILD}"
    skill = f"player_id='{who}' AND skill_type='mining'"
    with prepared(program, RANKING_SECONDS=2, KEPT_STATEMENTS=0) as app:
        assert claim(app, 1, issue(app, USER))[0] == 201
        assert sql(f"SELECT season_id IS NULL FROM players WHERE id='{who}'") == [["t"]]
        old = sql(f"SELECT level,xp FROM player_skills WHERE {skill}")
        sql(f"""BEGIN;
            INSERT INTO seasons(id,name,status,starts_at,ends_at)
                VALUES ('rank-test','Test','active',now()-interval '1 day',now()+interval '1 day');
            UPDATE players SET season_id='rank-test' WHERE id='{who}';
            INSERT INTO player_skills(id,player_id,skill_type,level,xp) VALUES ('rank-mine','{who}','mining',12,1000)
                ON CONFLICT (player_id,skill_type) DO UPDATE SET level=12,xp=1000;
            COMMIT""")

        def read():
            status, body = bot(app, path)
            assert status == 200
            return body["rank"]

        try:
            first = read()
            assert first["category"] == "skill_mining"
            assert (first["rank"], first["score"], first["totalPlayers"]) == (1, 12, 1), "missing season rank"
            sql(f"UPDATE player_skills SET level=13 WHERE {skill}")
            time.sleep(2.1)
            sql("ALTER TABLE player_skills RENAME COLUMN level TO hidden_level")
            try:
                assert read() == first
            finally:
                sql("ALTER TABLE player_skills RENAME COLUMN hidden_level TO level")
            fresh = read()
            assert fresh["score"] == 13 and fresh["lastRefreshedAt"] > first["lastRefreshedAt"]
            sql("UPDATE seasons SET status='ended' WHERE id='rank-test'")
            ended = read()
            assert (ended["rank"], ended["score"], ended["totalPlayers"]) == (None, None, 0)
        finally:
            sql(f"""UPDATE players SET season_id=NULL WHERE id='{who}';
                DELETE FROM seasons WHERE id='rank-test'""")
            if old:
                sql(f"UPDATE player_skills SET level={old[0][0]},xp={old[0][1]} WHERE {skill}")
            else:
                sql(f"DELETE FROM player_skills WHERE {skill}")


def ranking(program):
    season_rank(program)
    path = f"users/{USER}/rank/character_level?guildId={GUILD}"
    for interval in (2, 0):
        with prepared(program, RANKING_SECONDS=interval) as app:
            assert claim(app, 1, issue(app, USER))[0] == 201
            assert claim(app, 2, issue(app, OTHER))[0] == 201
            status, body = bot(app, path)
            assert status == 200
            first = body["rank"]
            assert first["rank"] is not None and first["score"] is not None
            if interval:
                other = bot(app, path.replace(USER, OTHER))[1]["rank"]
                assert other["rank"] != first["rank"]
            sql(f"UPDATE players SET character_level=character_level+1 WHERE id='{player(1)}'")
            try:
                if interval:
                    assert bot(app, path)[1]["rank"] == first, "a warm board changed before the next refresh"
                    assert bot(app, path.replace("character_level", "boss_damage"))[1]["rank"]["rank"] is None
                    time.sleep(interval + 0.1)
                assert bot(app, path)[1]["rank"]["score"] == first["score"] + 1
            finally:
                sql(f"UPDATE players SET character_level=character_level-1 WHERE id='{player(1)}'")


if __name__ == "__main__":
    run_tests([links, code_lifetime, conflicts, duels, final_read, failures, ranking, catalogue, ingredients])
