"""Browser push on the disposable database and a local HTTPS stand-in."""
from base64 import urlsafe_b64encode, urlsafe_b64decode
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import partial
import json
import subprocess
import sys
import tempfile
import time

import outside
from check import DATABASE, SECRET, Proxy, eventually as wait_for, logs, player, run_tests, server, sql, standstill, token

PROGRAM = sys.argv[1]
TARGET = player(17)
SCOUT = '/api/v1/pvp/scout'
STATUS = '/api/v1/notifications/status'


def encoded(data):
    return urlsafe_b64encode(data).rstrip(b'=').decode()


# Public test pair, the generator and scalar one. The browser uses a different point.
PUBLIC = encoded(bytes.fromhex(
    '046b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296'
    '4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5'))
PRIVATE = encoded((1).to_bytes(32, 'big'))
CONTACT = 'mailto:fixture@example.invalid'
SETTINGS = dict(VAPID_PUBLIC_KEY=PUBLIC, VAPID_PRIVATE_KEY=PRIVATE, VAPID_SUBJECT=CONTACT)
BROWSER = 'BA1Hxzyi1RUM1b5wjxsn7nGxAszw2u61m164i3MrAIxHF6YK5h4SDYic-dRuU_RCPCfA5aq9ojSwk5Y2EmClBPs'
AUTH = 'BTBZMqHH6r4Tts7J_aSIgg'


eventually = partial(wait_for, seconds=8, interval=.025, message='missing push result')


def setup():
    town = '49b2bb4e-beef-4000-8000-555555555555'
    sql(f"""INSERT INTO zones(id,name,zone_type,difficulty,travel_cost,turns_to_explore)
        VALUES ('{town}','Trial Post','town',1,10,1000) ON CONFLICT DO NOTHING;
        UPDATE players SET current_zone_id='{town}', character_level=20, current_hp=100, is_recovering=false,
            notify_pvp_scout=true WHERE id IN ('{player(15)}','{player(16)}','{TARGET}');
        UPDATE turn_banks SET current_turns=10000,last_regen_at=TIMESTAMP '2100-01-01'
            WHERE player_id IN ('{player(15)}','{player(16)}');
        DELETE FROM push_subscriptions WHERE player_id IN ('{TARGET}', '{player(15)}');
        DELETE FROM pvp_scout_logs WHERE target_id='{TARGET}'""")


def subscribe(s, url, who=TARGET):
    body = dict(endpoint=url, keys=dict(p256dh=BROWSER, auth=AUTH))
    assert s.ask('POST', '/api/v1/notifications/subscribe', who, body)[0] == 200


def scout(s, i=15, target=TARGET):
    return s.ask('POST', SCOUT, player(i), dict(targetId=target))[0]


@contextmanager
def fixture(*plan, program=None, url=DATABASE, enabled=True, old=False):
    setup()
    with tempfile.TemporaryFile() as log:
        with outside.service(CERTS, *plan, old=old) as (box, certificates):
            settings = SETTINGS if enabled else {}
            with server(program or standstill(PROGRAM), url, log=log, **settings, **certificates) as s:
                for i in (15, 16, 17):
                    s.tokens[player(i)] = token(player(i), accountId=f'account-{i}', username='BrowserTrial')
                yield s, box, log
            text = logs(log)
            assert not any(word in text for word in (
                PRIVATE, CONTACT, AUTH, BROWSER, 'BrowserTrial', '/device', 'vapid t=', box.url))


def settings():
    with server(PROGRAM, **dict.fromkeys(SETTINGS, '')) as s:
        assert s.ask('GET', STATUS, TARGET)[1]['vapidPublicKey'] is None
    for key, value in [('VAPID_SUBJECT', ''), ('VAPID_PRIVATE_KEY', ''), ('VAPID_PUBLIC_KEY', ''),
                       ('VAPID_PRIVATE_KEY', 'bad-key'), ('VAPID_PUBLIC_KEY', BROWSER), ('VAPID_SUBJECT', 'bad-contact')]:
        env = dict(PATH='/usr/bin:/bin', DATABASE_URL=DATABASE, JWT_SECRET=SECRET, PORT='0', ONLINE_TRIAL='1', **SETTINGS)
        env[key] = value
        with subprocess.Popen([PROGRAM], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            try:
                line = process.stdout.readline()
                assert not line, 'accepted invalid push settings'
                error = process.communicate(timeout=10)[1].decode()
                assert process.returncode and 'VAPID_' in error
                assert not any(word in error for word in [PRIVATE, PUBLIC, CONTACT, BROWSER, 'bad-key', 'bad-contact'])
            finally:
                if process.poll() is None:
                    process.kill()


def local():
    for enabled in (False, True):
        with fixture(program=PROGRAM, enabled=enabled) as (s, box, log):
            subscribe(s, box.url + '/device')
            assert s.ask('GET', STATUS, TARGET)[1] == dict(subscribed=True, vapidPublicKey=PUBLIC if enabled else None)
            assert scout(s) == 200
            if enabled:
                eventually(lambda: box.attempts or 'Push pvpScout 0' in logs(log))
        assert not box.attempts, 'private address reached'


def legacy_tls():
    with fixture(old=True) as (s, box, log):
        subscribe(s, box.url + '/device')
        assert scout(s) == 200
        eventually(lambda: 'Push pvpScout 0' in logs(log))
        assert box.attempts == 1 and not box.received
        assert s.ask('GET', STATUS, TARGET)[1]['subscribed']


def outcomes():
    def kept():
        return sql(f"SELECT id FROM push_subscriptions WHERE player_id='{TARGET}'")

    for answer in (404, 410, 201, 302, 429, 500, 'break'):
        with fixture(answer) as (s, box, log):
            subscribe(s, box.url + '/device?only=once')
            assert scout(s) == 200
            eventually(lambda: box.received)
            if answer in (404, 410):
                # Poll storage instead of spending the player's HTTP allowance while waiting for cleanup.
                eventually(lambda: f'Push pvpScout {answer}' in logs(log) or not kept())
                assert not kept(), f'subscription kept after {answer}'
            elif answer != 201:
                status = 0 if answer == 'break' else answer
                eventually(lambda: f'Push pvpScout {status}' in logs(log))
            assert s.ask('GET', STATUS, TARGET)[1]['subscribed'] == (answer not in (404, 410))
        (method, path, headers, data), = box.received
        assert (method, path) == ('POST', '/device?only=once')
        assert headers['TTL'] == '3600' and headers['Urgency'] == 'high'
        assert headers['Content-Encoding'] == 'aes128gcm' and headers['Content-Type'] == 'application/octet-stream'
        assert data[16:21] == b'\x00\x00\x10\x00A'
        claims = json.loads(urlsafe_b64decode(headers['Authorization'].split('.')[1] + '=='))
        assert claims == dict(aud=box.url, exp=1781697600 + 43200, sub=CONTACT)

    def late_gone():
        box.release.wait(15)
        return 410

    # The browser replaces its subscription while the old send is still in flight.
    with fixture(late_gone, 201, 410) as (s, box, log):
        url = box.url + '/device'
        subscribe(s, url)
        original = kept()
        try:
            assert scout(s) == 200
            eventually(lambda: box.received)
            assert s.ask('DELETE', '/api/v1/notifications/unsubscribe', TARGET, dict(endpoint=url))[0] == 200
            subscribe(s, url)
            replacement = kept()
            assert len(replacement) == 1 and replacement != original
            assert scout(s) == 200
        finally:
            box.release.set()
        eventually(lambda: len(box.received) == 2)
        assert kept() == replacement
        sql(f"""CREATE FUNCTION keep_device() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'cannot delete'; END $$;
            CREATE TRIGGER keep_device BEFORE DELETE ON push_subscriptions
            FOR EACH ROW WHEN (OLD.id='{replacement[0][0]}') EXECUTE FUNCTION keep_device()""")
        try:
            assert scout(s) == 200
            eventually(lambda: 'Push pvpScout ' in logs(log))
            assert kept() == replacement and len(box.received) == 3
            assert logs(log).count('Push pvpScout ') == 1 and 'Push pvpScout 410' in logs(log)
        finally:
            sql('DROP TRIGGER keep_device ON push_subscriptions; DROP FUNCTION keep_device()')


def commits():
    proxy = Proxy()
    with fixture(url=proxy.url) as (s, box, _):
        subscribe(s, box.url + '/device')
        sql("""CREATE FUNCTION refuse_scout() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'no'; END $$;
            CREATE CONSTRAINT TRIGGER refuse_scout AFTER INSERT ON pvp_scout_logs
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION refuse_scout()""")
        try:
            assert scout(s) >= 500
        finally:
            sql('DROP TRIGGER refuse_scout ON pvp_scout_logs; DROP FUNCTION refuse_scout()')
        assert not sql(f"SELECT id FROM pvp_scout_logs WHERE target_id='{TARGET}'")
        for count, plan in enumerate(('before', 'after'), 1):
            proxy.plan = plan
            assert scout(s) == 200 and proxy.plan is None
            eventually(lambda: len(box.received) >= count)
        with ThreadPoolExecutor(2) as pool:
            assert list(pool.map(lambda i: scout(s, i), (15, 16))) == [200, 200]
        eventually(lambda: len(box.received) >= 4)
        assert sql(f"SELECT count(*) FROM pvp_scout_logs WHERE target_id='{TARGET}'") == [['4']]
    assert len(box.received) == 4, 'uncommitted push'


def wins():
    # The recorded winner exceeds the combat budget. Exercise both branches with a legal fighter.
    actor, human, bot = player(15), player(16), TARGET
    with fixture() as (s, box, _):
        sql(f"""INSERT INTO player_skills(id, player_id, skill_type, level)
                VALUES (gen_random_uuid()::text,'{actor}','melee',90);
            UPDATE players SET is_bot=(id='{bot}'), notify_pvp_attack=true
                WHERE id IN ('{human}', '{bot}')""")
        for n, (who, path) in enumerate(((human, '/human'), (bot, '/bot')), 2):
            subscribe(s, box.url + path, who)
            headers = {'x-request-id': f'49b2bb4e-0000-4000-8000-{n:012}'}
            status, result, _ = s.ask('POST', '/api/v1/pvp/challenge', actor, dict(targetId=who), headers=headers)
            assert status == 200 and result['winnerId'] == actor
        eventually(lambda: len(box.received) >= 2)
    assert sorted(request[1] for request in box.received) == ['/bot', '/human']


def bound():
    # Another player's delivery must start before the first silent endpoint times out.
    with fixture('hold', 201, 'hold') as (s, box, log):
        try:
            for i in range(10):
                subscribe(s, box.url + f'/device/{i}')
            subscribe(s, box.url + '/good', player(15))
            assert scout(s) == 200
            eventually(lambda: box.received)
            assert scout(s, i=16, target=player(15)) == 200
            eventually(lambda: len(box.received) >= 2, seconds=4)
            assert [r[1] for r in box.received[1:]] == ['/good'], 'parallel sends for one player'
            assert s.ask('GET', STATUS, TARGET)[0] == 200
            eventually(lambda: len(box.received) >= 3, seconds=13)
            assert len(box.received) == 3 and 'Push pvpScout 0' in logs(log)
        finally:
            box.release.set()
        eventually(lambda: len(box.received) == 11)
    assert len({request[1] for request in box.received}) == 11


def services():
    setup()
    with outside.service(CERTS, *(['hold'] * 6)) as (slow, tls):
        with outside.service(CERTS, 200, "hold", "hold") as (good, _), server(standstill(PROGRAM), **SETTINGS, **tls) as s:
            for i in (15, 16):
                s.tokens[player(i)] = token(player(i), accountId=f'account-{i}', username='BrowserTrial')
            sql(f"""UPDATE players SET notify_pvp_scout=true WHERE id BETWEEN '{TARGET}' AND '{player(24)}';
                DELETE FROM push_subscriptions WHERE player_id BETWEEN '{TARGET}' AND '{player(24)}';
                INSERT INTO push_subscriptions(id,player_id,endpoint,p256dh,auth)
                    SELECT id,id,(CASE WHEN id>'{player(22)}' THEN '{good.url}'
                        WHEN id='{player(22)}' THEN '{slow.url.replace("localhost", "LOCALHOST")}'
                        ELSE '{slow.url}' END)||'/device/'||id,'{BROWSER}','{AUTH}'
                    FROM players WHERE id BETWEEN '{TARGET}' AND '{player(24)}';
                INSERT INTO push_subscriptions(id,player_id,endpoint,p256dh,auth,created_at)
                    VALUES ('first','{player(22)}','{good.url}/first','{BROWSER}','{AUTH}',timestamp '2100-01-01')""")
            subscribe(s, good.url + '/good', player(15))
            try:
                for i in range(17, 21):
                    assert scout(s, target=player(i)) == 200
                eventually(lambda: len(slow.received) == 4)
                assert scout(s, i=16, target=player(15)) == 200
                eventually(lambda: good.received, seconds=6, message='healthy service delayed')
                assert scout(s, target=player(21)) == 200
                eventually(lambda: len(slow.received) == 5)
                # Hold seven of eight workers. The last worker selects both devices
                # of player 22 before posting to the newer one. Once /first arrives
                # the sixth slow post is already queued ahead of the next lookup.
                for i in (23, 24):
                    assert scout(s, target=player(i)) == 200
                eventually(lambda: len(good.received) == 3)
                assert scout(s, target=player(22)) == 200
                eventually(lambda: len(good.received) == 4)
                assert good.received[-1][1] == '/first'
                assert scout(s, i=16, target=player(15)) == 200
                eventually(lambda: len(slow.received) > 5 or len(good.received) > 4)
                assert len(slow.received) == 5, 'sixth send started'
                assert good.received[-1][1] == '/good'
            finally:
                slow.release.set()
                good.release.set()
            eventually(lambda: len(slow.received) == 6)
            assert slow.received[-1][1] == '/device/' + player(22)


def rest():
    with fixture('hold', 'hold', 'hold', 201) as (s, box, log):
        subscribe(s, box.url + '/device/quiet')
        for count in (1, 2):
            assert scout(s) == 200
            eventually(lambda: logs(log).count('Push pvpScout 0') == count, seconds=15)
        # The third send succeeds after six seconds. It still starts the rest.
        assert scout(s) == 200
        eventually(lambda: len(box.received) == 3)
        time.sleep(6)
        box.release.set()
        # An older device on the same player is a completion marker for the skipped one.
        sql(f"""INSERT INTO push_subscriptions(id,player_id,endpoint,p256dh,auth,created_at)
            VALUES ('marker','{TARGET}','{box.url}/marker','{BROWSER}','{AUTH}',timestamp '2000-01-01')""")
        assert scout(s) == 200
        eventually(lambda: len(box.received) >= 4)
        assert [r[1] for r in box.received] == ['/device/quiet'] * 3 + ['/marker'], 'device did not rest'
        assert logs(log).count('Push pvpScout 0') == 2


def limits():
    with fixture() as (s, box, _):
        edge = (box.url + '/edge/').ljust(2048, 'x')
        subscribe(s, edge)
        subscribe(s, edge + 'x')
        # Four devices tie for the last place. Their IDs run in the opposite order to the endpoints.
        sql(f"""INSERT INTO push_subscriptions(id,player_id,endpoint,p256dh,auth,created_at)
            SELECT 'tie-'||(20-i),'{TARGET}','{box.url}/device/'||i,'{BROWSER}','{AUTH}',
                   timestamp '2000-01-01'+GREATEST(i,4)*interval '1 second' FROM generate_series(1,12) i""")
        assert scout(s) == 200
        eventually(lambda: len(box.received) >= 10)
        expected = {f'/device/{i}' for i in range(4, 13)} | {edge[len(box.url):]}
        assert sql(f"SELECT count(*) FROM push_subscriptions WHERE player_id='{TARGET}'") == [['14']]
        # A later send for this player must follow even an unwanted eleventh post.
        sql(f"DELETE FROM push_subscriptions WHERE player_id='{TARGET}'")
        subscribe(s, box.url + '/marker')
        assert scout(s) == 200
        eventually(lambda: any(r[1] == '/marker' for r in box.received))
        assert len(box.received) == 11 and {r[1] for r in box.received[:-1]} == expected, 'wrong devices'


def page_retry():
    # Sequence increments survive a failed SELECT. One failure recovers, two must end the job.
    for failures in (1, 2):
        with fixture() as (s, box, log):
            subscribe(s, box.url + '/device/retry')
            sql(f"""BEGIN;
                ALTER TABLE push_subscriptions RENAME TO saved_devices;
                CREATE SEQUENCE page_reads;
                CREATE FUNCTION allow_page() RETURNS boolean LANGUAGE plpgsql AS $$
                BEGIN
                    IF nextval('page_reads') <= {failures} THEN RAISE EXCEPTION 'refused lookup'; END IF;
                    RETURN true;
                END $$;
                CREATE VIEW push_subscriptions AS SELECT id,player_id,endpoint,p256dh,auth,created_at
                    FROM saved_devices WHERE allow_page();
                COMMIT""")
            try:
                assert scout(s) == 200
                eventually(lambda: box.received or 'Push pvpScout 0' in logs(log))
                assert len(box.received) == 2 - failures
                if failures == 2:
                    assert sql('SELECT last_value FROM page_reads') == [['2']]
            finally:
                sql("""DROP VIEW push_subscriptions;
                       ALTER TABLE saved_devices RENAME TO push_subscriptions;
                       DROP FUNCTION allow_page(); DROP SEQUENCE page_reads""")


def boss_world():
    import rows
    rows.load(rows.tables())
    # Loading the public tables leaves both private clocks at the last spawn.
    sql("""DELETE FROM rattle.cooldowns WHERE subject IN ('events:scheduler','events:boss');
           UPDATE zones SET zone_type='town' WHERE zone_type='wild' AND name<>'Deep Forest'""")


def broadcast():
    import rounds
    boss_world()
    with outside.service(CERTS, *(['hold'] * 10)) as (slow, _):
        with outside.service(CERTS) as (box, tls), server(standstill(PROGRAM), **SETTINGS, **tls) as app:
            actor = rounds.login(app)[0]
            # Use the certificate's loopback address and skip unused session tickets.
            origin = box.url.replace('localhost', '127.0.0.1')
            box.context.num_tickets = 0
            # Let each request thread negotiate TLS instead of blocking the accept loop.
            box.parallel_handshakes = True
            sql(f"""INSERT INTO accounts(id,email,password_hash)
                    SELECT 'many-'||i,'many-'||i||'@example.invalid','disabled' FROM generate_series(100,549) i;
                INSERT INTO players(id,username,account_id,notify_boss_appeared)
                    SELECT 'many-'||i,'Many'||i,'many-'||i,true FROM generate_series(100,549) i;
                INSERT INTO push_subscriptions(id,player_id,endpoint,p256dh,auth)
                    SELECT id||'-'||d,id,(CASE WHEN id='many-100' THEN '{slow.url}' ELSE '{origin}' END)||'/'||id||'-'||d,
                        '{BROWSER}','{AUTH}' FROM players CROSS JOIN generate_series(1,10) d WHERE id LIKE 'many-%'""")
            try:
                assert app.ask('GET', '/api/v1/events', actor)[0] == 200
                assert sql("SELECT count(*) FROM boss_encounters") == [['1']], 'boss did not spawn'
                eventually(lambda: slow.received, message='first player missing')
                # Each page covers 50 players. A later page can start without
                # waiting for all ten devices of the first player.
                eventually(lambda: any(r[1].startswith('/many-150-') for r in box.received),
                           seconds=100, interval=.1, message='blocked broadcast')
                assert len(slow.received) < 10, 'silent player held up later pages'
            finally:
                slow.release.set()
                print('healthy deliveries before release:', len(box.received), flush=True)
            eventually(lambda: len(slow.received) >= 10 and len(box.received) >= 4490,
                       seconds=180, interval=.1, message='incomplete broadcast')
        for service, players in ((slow, range(100, 101)), (box, range(101, 550))):
            expected = {f'/many-{i}-{d}' for i in players for d in range(1, 11)}
            assert len(service.received) == len(expected) and {r[1] for r in service.received} == expected


@contextmanager
def broken_device(player_id):
    sql(f"""BEGIN;
        ALTER TABLE push_subscriptions RENAME TO saved_devices;
        CREATE SEQUENCE key_errors;
        CREATE FUNCTION read_key(who text, value text) RETURNS text LANGUAGE plpgsql STABLE AS $$
        BEGIN
            IF who='{player_id}' THEN
                PERFORM nextval('key_errors');
                RAISE EXCEPTION 'refused page';
            END IF;
            RETURN value;
        END $$;
        CREATE VIEW push_subscriptions AS SELECT id,player_id,endpoint,read_key(player_id,p256dh) AS p256dh,
            auth,created_at FROM saved_devices;
        COMMIT""")
    try:
        yield
    finally:
        sql("""DROP VIEW push_subscriptions;
               ALTER TABLE saved_devices RENAME TO push_subscriptions;
               DROP FUNCTION read_key(text,text); DROP SEQUENCE key_errors""")


def guild_page():
    import rounds
    rounds.expedition_fixture()
    with outside.service(CERTS) as (box, tls), tempfile.TemporaryFile() as log:
        sql(f"""UPDATE guilds SET level=82;
            INSERT INTO accounts(id,email,password_hash)
                SELECT 'z'||n,'z'||n||'@example.invalid','disabled' FROM generate_series(101,150) n;
            INSERT INTO players(id,account_id,username)
                SELECT 'z'||n,'z'||n,'Member'||n FROM generate_series(101,150) n;
            INSERT INTO guild_members(guild_id,player_id,role)
                SELECT id,'z'||n,'member' FROM guilds CROSS JOIN generate_series(101,150) n WHERE n<>149;
            UPDATE players SET notify_expedition_started=id IN ('z149','z150');
            INSERT INTO push_subscriptions(id,player_id,endpoint,p256dh,auth)
                SELECT id,id,'{box.url}/'||id,'{BROWSER}','{AUTH}' FROM players
                WHERE id='z149' OR id IN (SELECT player_id FROM guild_members)""")
        assert sql("SELECT count(*),count(m.player_id) FROM push_subscriptions LEFT JOIN guild_members m USING(player_id)") == [['52','51']]
        with broken_device('z149'), server(standstill(PROGRAM), log=log, **SETTINGS, **tls) as app:
            assert app.ask('POST', '/api/v1/expedition/launch', rounds.login(app)[0], dict(tier=1))[0] == 201
            eventually(lambda: box.received, message='lost guild continuation')
            assert sql("SELECT is_called FROM key_errors") == [['f']]
        assert [r[1] for r in box.received] == ['/z150'] and 'Push ' not in logs(log)


def bot_device():
    import rounds
    route = rounds.before_step('push-party', 'wipe')['requests'][0]['url']
    bot, = sql("SELECT p.id FROM players p JOIN push_subscriptions s ON s.player_id=p.id WHERE p.is_bot")[0]
    with outside.service(CERTS) as (box, tls):
        sql(f"""UPDATE players SET notify_expedition_finished=true;
            UPDATE push_subscriptions SET endpoint='{box.url}/'||CASE WHEN player_id='{bot}' THEN 'bot' ELSE 'human' END,
                p256dh='{BROWSER}',auth='{AUTH}'""")
        with broken_device(bot), server(standstill(PROGRAM), **SETTINGS, **tls) as app:
            human = rounds.login(app)[0]
            assert app.ask('POST', route, human, {})[0] == 200, 'bot lookup undid wipe'
            assert sql("SELECT is_called FROM key_errors") == [['t']], 'bot lookup skipped'
            assert sql("SELECT status,wipe_count FROM guild_expeditions") == [['failed','3']]
            assert not sql(f"SELECT id FROM players WHERE id='{bot}'")
            assert sql("SELECT player_id FROM saved_devices") == [[human]]
            eventually(lambda: box.received)
        assert [r[1] for r in box.received] == ['/human']


def pages():
    # The first 50 players have a broken device read. The next page still has a receiver.
    import rounds
    boss_world()
    sql("""INSERT INTO accounts(id,email,password_hash)
             SELECT 'page-'||i,'page-'||i||'@example.invalid','disabled' FROM generate_series(101,152) i;
           INSERT INTO players(id,username,account_id,notify_boss_appeared)
             SELECT 'page-'||i,'Page'||i,'page-'||i,i<>152 FROM generate_series(101,152) i""")
    with tempfile.TemporaryFile() as log:
        with outside.service(CERTS) as (box, tls), server(standstill(PROGRAM), log=log, **SETTINGS, **tls) as app:
            actor = rounds.login(app)[0]
            sql(f"""INSERT INTO push_subscriptions(id,player_id,endpoint,p256dh,auth)
                    SELECT id,id,'{box.url}/'||id,'{BROWSER}','{AUTH}' FROM players WHERE id LIKE 'page-%'""")
            with broken_device('page-101'):
                assert app.ask('GET', '/api/v1/events', actor)[0] == 200
                eventually(lambda: 'Push bossAppeared 0' in logs(log))
                eventually(lambda: box.received, message='lost later page')
        assert [r[1] for r in box.received] == ['/page-151']
    guild_page()
    bot_device()


def due(trigger):
    # Use the same lethal rescale as the regular timer trial. No boss page drives the transition.
    import rounds
    rounds.before_step('bossfall', 'finish-wolf-1-resolve')
    # Exploration also checks the time of the last system spawn.
    sql("""UPDATE boss_encounters SET current_hp=1,max_hp=1000000,next_round_at=TIMESTAMP '2099-01-01';
           UPDATE world_events SET started_at=started_at-interval '2 minutes' WHERE created_by='system';
           UPDATE players SET notify_boss_appeared=false,notify_boss_killed=true;
           DELETE FROM rattle.cooldowns WHERE subject='events:scheduler'""")
    timer = trigger == 'timer'
    with tempfile.TemporaryFile() as log:
        with outside.service(CERTS) as (box, certificates):
            program = PROGRAM if timer else standstill(PROGRAM)
            settings = {} if trigger == 'disabled' else SETTINGS
            with server(program, log=log, ONLINE_TRIAL=int(not timer), WORKERS=1, **settings, **certificates) as s:
                actor = rounds.login(s)[0]
                subscribe(s, box.url + '/device', actor)
                sql("UPDATE boss_encounters SET next_round_at=TIMESTAMP '2001-01-01'")
                if trigger in ('refresh', 'disabled'):
                    status, session, _ = s.ask('POST', '/api/v1/auth/switch-player', actor, dict(playerId=actor))
                    assert status == 200
                    body = dict(refreshToken=session['refreshToken'])
                    assert s.ask('POST', '/api/v1/auth/refresh', body=body)[0] == 200
                    eventually(lambda: sql("SELECT 1 FROM rattle.cooldowns WHERE subject='events:scheduler'"))
                elif trigger == 'explore':
                    zone = sql("SELECT id FROM zones WHERE name='Deep Forest'")[0][0]
                    sql(f"""UPDATE players SET current_zone_id='{zone}', current_hp=100, is_recovering=false
                            WHERE id='{actor}'""")
                    rounds.put(actor, 0, last="TIMESTAMP '2099-01-01'")
                    body = dict(zoneId=zone, turns=100)
                    status, reply, _ = s.ask('POST', '/api/v1/exploration/start', actor, body)
                    assert status == 400 and reply['error']['code'] == 'INSUFFICIENT_TURNS'
                    assert sql("SELECT 1 FROM rattle.cooldowns WHERE subject='events:scheduler'")
                if trigger == 'disabled':
                    assert sql("SELECT status FROM boss_encounters") == [['in_progress']]
                else:
                    eventually(lambda: sql("SELECT status FROM boss_encounters WHERE status='defeated'"))
                if timer:
                    # Production refuses loopback. Count that attempt without exposing the endpoint.
                    eventually(lambda: 'Push bossKilled 0' in logs(log))
                elif settings:
                    eventually(lambda: box.received)
            assert len(box.received) == int(bool(settings) and not timer)
            assert logs(log).count('Push bossKilled 0') == int(timer)


def periodic():
    due('timer')


def disabled():
    due('disabled')


def refresh():
    due('refresh')


def explore():
    due('explore')


if __name__ == '__main__':
    cases = (settings, local, legacy_tls, outcomes, commits, limits, bound, services, rest, page_retry,
             wins, pages, broadcast, periodic, disabled, refresh, explore)
    with outside.certified() as CERTS:
        run_tests({test.__name__: lambda _, test=test: test() for test in cases})
