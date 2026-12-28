"""Browser push on the disposable database and a local HTTPS stand-in."""
from base64 import urlsafe_b64encode, urlsafe_b64decode
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from check import DATABASE, SECRET, Proxy, player, run_tests, server, sql, standstill, token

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


def eventually(test, timeout=8):
    end = time.monotonic() + timeout
    while not test():
        assert time.monotonic() < end, 'missing push result'
        time.sleep(.025)


def setup():
    town = '49b2bb4e-beef-4000-8000-555555555555'
    sql(f"""INSERT INTO zones(id,name,zone_type,difficulty,travel_cost,turns_to_explore)
        VALUES ('{town}','Trial Post','town',1,10,1000) ON CONFLICT DO NOTHING;
        UPDATE players SET current_zone_id='{town}', character_level=20, current_hp=100, is_recovering=false,
            notify_pvp_scout=true WHERE id IN ('{player(15)}','{player(16)}','{TARGET}');
        UPDATE turn_banks SET current_turns=10000,last_regen_at=TIMESTAMP '2100-01-01'
            WHERE player_id IN ('{player(15)}','{player(16)}');
        DELETE FROM push_subscriptions WHERE player_id='{TARGET}';
        DELETE FROM pvp_scout_logs WHERE target_id='{TARGET}'""")


def subscribe(s, url, who=TARGET):
    body = dict(endpoint=url, keys=dict(p256dh=BROWSER, auth=AUTH))
    assert s.ask('POST', '/api/v1/notifications/subscribe', who, body)[0] == 200


def scout(s, i=15):
    return s.ask('POST', SCOUT, player(i), dict(targetId=TARGET))[0]


def logs(log):
    return os.pread(log.fileno(), os.fstat(log.fileno()).st_size, 0).decode()


@contextmanager
def fixture(*plan, program=None, url=DATABASE, enabled=True):
    from outside import authorities, service
    setup()
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as log:
        path = Path(folder)
        authorities(path)
        with service(path, *plan) as (box, certificates):
            settings = SETTINGS if enabled else {}
            with server(program or standstill(PROGRAM), url, log=log, **settings, **certificates) as s:
                for i in (15, 16, 17):
                    s.tokens[player(i)] = token(player(i), accountId=f'account-{i}', username='BrowserTrial')
                yield s, box, log
            assert not any(word in logs(log) for word in (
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


def outcomes():
    for answer in (404, 410, 201, 302, 429, 500, 'break'):
        with fixture(answer) as (s, box, log):
            subscribe(s, box.url + '/device?only=once')
            assert scout(s) == 200
            eventually(lambda: box.received)
            if answer in (404, 410):
                # Poll storage instead of spending the player's HTTP allowance while waiting for cleanup.
                def kept():
                    return sql(f"SELECT id FROM push_subscriptions WHERE player_id='{TARGET}'")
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
        eventually(lambda: box.received)
    assert [request[1] for request in box.received] == ['/bot']


def bound():
    with fixture(*(['hold'] * 4), 201) as (s, box, log):
        for i in range(5):
            subscribe(s, box.url + f'/device/{i}')
        start = time.monotonic()
        assert scout(s) == 200
        eventually(lambda: len(box.received) >= 4)
        assert len(box.received) == 4
        assert s.ask('GET', STATUS, TARGET)[0] == 200
        eventually(lambda: len(box.received) == 5, 16)
        assert 9 <= time.monotonic() - start < 17
        eventually(lambda: logs(log).count('Push pvpScout 0') == 4)
    assert len({request[1] for request in box.received}) == 5


def due(trigger):
    # Use the same lethal rescale as the regular timer trial. No boss page drives the transition.
    import rounds
    from outside import authorities, service
    rounds.before_step('bossfall', 'finish-wolf-1-resolve')
    # Exploration also checks the time of the last system spawn.
    sql("""UPDATE boss_encounters SET current_hp=1,max_hp=1000000,next_round_at=TIMESTAMP '2099-01-01';
           UPDATE world_events SET started_at=started_at-interval '2 minutes' WHERE created_by='system';
           UPDATE players SET notify_boss_appeared=false,notify_boss_killed=true;
           DELETE FROM rattle.cooldowns WHERE subject='events:scheduler'""")
    timer = trigger == 'timer'
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as log:
        path = Path(folder)
        authorities(path)
        with service(path) as (box, certificates):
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
    cases = (settings, local, outcomes, commits, bound, wins, periodic, disabled, refresh, explore)
    run_tests({test.__name__: lambda _, test=test: test() for test in cases})
