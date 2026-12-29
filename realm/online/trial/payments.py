"""Payment checks in the disposable database with local TLS and a separate database proxy."""
from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryFile
from urllib.parse import parse_qs
import hashlib
import hmac
import json
import socket
import struct
import sys
import time

from check import Proxy, contend, eventually, logs, player, run_tests, server, sql, token
from outside import certified, service
from rounds import refuse_insert

PROGRAM = sys.argv[1]
KEY = 'fixture-api-token'
SECRET = 'fixture-signature-key'
WEBHOOK = '/api/v1/premium/webhook/stripe'
CHECKOUT = '/api/v1/premium/checkout'
SETTINGS = dict(STRIPE_SECRET_KEY=KEY, STRIPE_WEBHOOK_SECRET=SECRET, STRIPE_URL='https://localhost:1')


def signed(who, reference):
    session = dict(id=reference, object='checkout.session', payment_status='paid', payment_intent='intent-' + reference,
                   amount_total=499, currency='gbp', metadata=dict(productType='support_pocketrealm', playerId=who))
    body = dict(id='event-' + reference, type='checkout.session.completed', data=dict(object=session))
    stamp = str(int(time.time()))
    tag = hmac.new(SECRET.encode(), (stamp + '.' + json.dumps(body)).encode(), hashlib.sha256).hexdigest()
    return 'POST', WEBHOOK, None, body, 30, {'Stripe-Signature': 't=' + stamp + ',v1=' + tag}


def count(reference):
    return int(sql(f"SELECT count(*) FROM premium_purchases WHERE provider_session_id='{reference}'")[0][0])


def guards():
    bot = '/api/v1/discord/link-codes'
    name = 'x-pocketrealm-bot-key'
    key = 'a' * 32
    with server(PROGRAM) as app:
        for method, path in [('POST', bot), ('DELETE', '/api/v1/discord/link'), ('POST', WEBHOOK),
                             ('GET', '/api/v1/admin/premium/purchases/test')]:
            assert app.ask(method, path)[0] == 404
    with server(PROGRAM, DISCORD_INTERNAL_API_KEY=key, STRIPE_WEBHOOK_SECRET=SECRET) as app:
        for supplied in ({}, {name: 'b' * 32}, {name: key + 'x'}):
            status, body, _ = app.ask('POST', bot, player(1), {}, headers=supplied)
            assert status == 401 and body['error']['code'] == 'BOT_UNAUTHORIZED', 'bot key ignored'
        assert app.ask('POST', bot, body={}, headers={name: ' ' + key + ' '})[0] == 400
        assert app.ask('POST', WEBHOOK, body={})[0] == 400
        assert app.ask(*signed(player(1), 'disabled'))[1]['error']['code'] == 'STRIPE_NOT_CONFIGURED'
    with TemporaryFile() as log, server(PROGRAM, log=log, STRIPE_SECRET_KEY=KEY, STRIPE_URL='https://localhost:1',
                                        SSL_CERT_FILE=SETTINGS['SSL_CERT_FILE']) as app:
        assert logs(log).count('without STRIPE_WEBHOOK_SECRET') == 1 and KEY not in logs(log), 'missing startup warning'
        assert app.ask(*signed(player(1), 'disabled'))[1]['error']['code'] == 'STRIPE_WEBHOOK_NOT_CONFIGURED'
    print('disabled routes, bot before fields and webhook configuration passed', flush=True)


def ownership():
    with TemporaryFile() as log, server(PROGRAM, log=log, **SETTINGS) as app:
        assert 'without STRIPE_WEBHOOK_SECRET' not in logs(log)
        first = signed(player(9), 'one-grant')
        assert app.ask(*first)[0] == 200, 'valid signature rejected'
        first[3]['id'] += '-changed'
        assert app.ask(*first)[0] == 500, 'changed payment accepted'
        assert '500 INTERNAL_ERROR signature' in logs(log), 'missing signature cause'
        assert SECRET not in logs(log) and 'one-grant' not in logs(log)
        expiry = "SELECT premium_expires_at FROM accounts WHERE id='account-9'"
        before = sql(expiry)
        assert len(before) == 1 and before[0][0] and count('one-grant') == 1
        assert app.ask(*signed(player(9), 'one-grant'))[0] == 200
        assert sql(expiry) == before and count('one-grant') == 1, 'second grant'
        assert app.ask(*signed(player(11), 'one-grant'))[0] == 409, 'wrong owner'
        assert sql("SELECT is_premium FROM accounts WHERE id='account-11'") == [['f']]


def recovery():
    # A receipt lookup may itself retry. Check the saved extension, not the number of SQL attempts.
    for cut in ('before', 'after'):
        proxy = Proxy()
        with server(PROGRAM, proxy.url, **SETTINGS) as app:
            reference = 'lost-' + cut
            proxy.plan = cut
            assert app.ask(*signed(player(1), reference))[0] == 200
            assert proxy.plan is None and count(reference) == 1
            assert app.ask(*signed(player(1), reference))[0] == 200 and count(reference) == 1
            assert proxy.probes > 0, cut
            assert sql(f"""SELECT a.premium_expires_at = p.granted_until,
                                  p.granted_until - p.granted_from = interval '30 days'
                           FROM premium_purchases p JOIN players u ON p.player_id=u.id
                           JOIN accounts a ON a.id=u.account_id WHERE p.provider_session_id='{reference}'""") == [['t', 't']]
    with server(PROGRAM, **SETTINGS) as app:
        entitlement = "SELECT is_premium, premium_expires_at FROM accounts WHERE id='account-2'"
        before = sql(entitlement)
        assert len(before) == 1
        with refuse_insert("player_achievements"):
            assert app.ask(*signed(player(2), 'rollback'))[0] == 500
            assert count('rollback') == 0
            assert sql(entitlement) == before
        assert app.ask(*signed(player(2), 'rollback'))[0] == 200 and count('rollback') == 1
    print('title rollback, retry and lost grant replies passed', flush=True)


def siblings(a, b):
    first, other = player(20), player(1001)
    prefix = 'cs_' + 'x' * 29
    start = '2099-01-01 18:30:00.123'
    title = 'support_pocketrealm_title'
    sql(f"""INSERT INTO players(id,username,account_id) VALUES ('{other}','Sibling','account-20');
        INSERT INTO turn_banks(player_id,current_turns,regen_progress,last_regen_at) VALUES ('{other}',60000,0,now());
        UPDATE accounts SET premium_expires_at='{start}' WHERE id='account-20';
        INSERT INTO player_achievements(player_id,achievement_id,unlocked_at,reward_claimed)
        VALUES ('{first}','{title}','2020-01-01',true)""")
    try:
        owners = [(first, prefix + 'A'), (other, prefix + 'B')]
        sends = [lambda app=app, who=who, ref=ref: app.ask(*signed(who, ref))[0]
                 for app, (who, ref) in zip((a, b), owners)]
        assert contend("SELECT 1 FROM accounts WHERE id='account-20' FOR NO KEY UPDATE", *sends) == (200, 200)
        assert [send() for send in sends] == [200, 200]
        rows = sql(f"""SELECT player_id,provider_session_id,provider_payment_intent_id,granted_from,granted_until
            FROM premium_purchases WHERE player_id IN ('{first}','{other}') ORDER BY granted_from""")
        assert sorted(row[:3] for row in rows) == [[p,r,'intent-'+r] for p,r in owners]
        middle, end = '2099-01-31 18:30:00.123', '2099-03-02 18:30:00.123'
        assert [row[3:] for row in rows] == [[start, middle], [middle, end]], 'overlapping grants'
        assert sql("SELECT premium_expires_at FROM accounts WHERE id='account-20'") == [[end]]
        a.tokens[first] = token(first, accountId='account-20')
        assert a.ask('GET', '/api/v1/premium/status', first)[1]['premium']['premiumExpiresAt'] == '2099-03-02T18:30:00.123Z'
        assert sql(f"""SELECT reward_claimed AND unlocked_at='2020-01-01' FROM player_achievements
                       WHERE player_id='{first}' AND achievement_id='{title}'""") == [['t']]
    finally:
        sql(f"""DELETE FROM premium_purchases WHERE provider_session_id IN ('{prefix}A','{prefix}B');
            DELETE FROM player_achievements WHERE player_id IN ('{first}','{other}') AND achievement_id='{title}';
            DELETE FROM turn_banks WHERE player_id='{other}'; DELETE FROM players WHERE id='{other}';
            UPDATE accounts SET premium_expires_at='2100-01-01' WHERE id='account-20'""")


def concurrent():
    # Both accounts get past the first lookup before the competing unique inserts.
    sql("""CREATE SEQUENCE contenders;
           CREATE FUNCTION pause_payment() RETURNS trigger LANGUAGE plpgsql AS $$
           BEGIN
             IF NEW.provider_session_id = 'rival' THEN
               PERFORM nextval('contenders');
               FOR i IN 1..300 LOOP
                 EXIT WHEN (SELECT last_value FROM contenders) >= 2;
                 PERFORM pg_sleep(0.01);
               END LOOP;
               IF (SELECT last_value FROM contenders) < 2 THEN RAISE EXCEPTION 'no second insert'; END IF;
             END IF;
             RETURN NEW;
           END $$;
           CREATE TRIGGER pause_payment BEFORE INSERT ON premium_purchases
           FOR EACH ROW EXECUTE FUNCTION pause_payment();""")
    try:
        with server(PROGRAM, **SETTINGS) as a, server(PROGRAM, **SETTINGS) as b, ThreadPoolExecutor(2) as pool:
            siblings(a, b)
            # The same player serializes before the insert. Hold that row until both servers reach it.
            same = [lambda app=app: app.ask(*signed(player(3), 'same')) for app in (a, b)]
            replies = contend(f"SELECT 1 FROM players WHERE id='{player(3)}' FOR NO KEY UPDATE", *same)
            assert [reply[0] for reply in replies] == [200, 200] and count('same') == 1
            assert sql("SELECT a.premium_expires_at=p.granted_until FROM accounts a CROSS JOIN premium_purchases p "
                       "WHERE a.id='account-3' AND p.provider_session_id='same'") == [['t']]
            jobs = [pool.submit(app.ask, *signed(player(i), 'rival')) for app, i in ((a, 7), (b, 5))]
            assert sorted(job.result()[0] for job in jobs) == [200, 409] and count('rival') == 1
            assert sql("SELECT last_value FROM contenders") == [['2']]
            assert sql("""SELECT a.premium_expires_at = p.granted_until
                          FROM accounts a JOIN players u ON u.account_id=a.id
                          LEFT JOIN premium_purchases p ON p.player_id=u.id AND p.provider_session_id='rival'
                          WHERE a.id IN ('account-7','account-5') AND a.is_premium""") == [['t']]
    finally:
        sql("DROP TRIGGER pause_payment ON premium_purchases; DROP FUNCTION pause_payment(); DROP SEQUENCE contenders")
    print('concurrent same and different account deliveries passed', flush=True)


def checkout_settings(url, tls, **options):
    return dict(SETTINGS, **tls, APP_URL='https://app.invalid', STRIPE_URL=url, **options)


def causes(path):
    with service(path, 'break', 'break', 'break') as (box, tls), TemporaryFile() as log:
        options = checkout_settings(box.url, tls)
        with server(PROGRAM, log=log, **options) as app:
            who = player(6)
            app.tokens[who] = token(who, accountId='account-6')
            sql('ALTER TABLE accounts RENAME COLUMN email TO hidden_email')
            try:
                assert app.ask('POST', CHECKOUT, who, {})[0] == 500
                assert not box.received
                assert logs(log).count('500 INTERNAL_ERROR database') == 1, 'missing database cause'
            finally:
                sql('ALTER TABLE accounts RENAME COLUMN hidden_email TO email')
            assert app.ask('POST', CHECKOUT, who, {})[0] == 500
            assert len(box.received) == 3
            assert logs(log).count('500 INTERNAL_ERROR answer') == 1, 'missing connection cause'
            assert logs(log).count('500 INTERNAL_ERROR database') == 1
        text = logs(log)
        assert not any(word in text for word in (KEY, SECRET, 'hidden_email', '@example.invalid'))


def separate_checkouts(path):
    buyer = 'buyer+club@example.invalid'
    reply = dict(id='cs_B', url='https://fixture.invalid/B')
    with service(path, 'hold', 504, (200, dict(reply, error=None))) as (box, tls):
        options = checkout_settings(box.url + '/proxy/', tls, WORKERS=1)
        with server(PROGRAM, **options) as app, ThreadPoolExecutor(2) as pool:
            for n in (6, 8):
                app.tokens[player(n)] = token(player(n), accountId=f'account-{n}')
            old, = sql("SELECT email FROM accounts WHERE id='account-8'")[0]
            sql(f"UPDATE accounts SET email='{buyer}' WHERE id='account-8'")
            try:
                first = pool.submit(app.ask, 'POST', CHECKOUT, player(6), {})
                eventually(lambda: box.received)
                second = pool.submit(app.ask, 'POST', CHECKOUT, player(8), {})
                assert second.result(timeout=4)[:2] == (200, reply) and not first.done()
                assert [(m, p) for m, p, _, _ in box.received] == [('POST', '/proxy/v1/checkout/sessions')] * 3
                a, b, retry = box.received
                assert b[3] == retry[3] and parse_qs(b[3].decode())['customer_email'] == [buyer]
                key = 'Idempotency-Key'
                assert b[2][key] and a[2][key] != b[2][key] == retry[2][key]
            finally:
                box.release.set()
                sql(f"UPDATE accounts SET email='{old}' WHERE id='account-8'")
            assert first.result(timeout=4)[0] == 500


def checkout_deadline(path):
    arrivals = []

    def unavailable():
        arrivals.append(time.monotonic())
        if len(arrivals) == 1:
            time.sleep(3)
        return 503 if len(arrivals) < 3 else 'hold'

    with service(path, unavailable, unavailable, unavailable) as (box, tls), TemporaryFile() as log:
        options = checkout_settings(box.url, tls, WORKERS=1)
        with server(PROGRAM, log=log, **options) as app:
            app.tokens[player(6)] = token(player(6), accountId='account-6')
            try:
                status, _, elapsed = app.ask('POST', CHECKOUT, player(6), {}, timeout=16)
                assert status == 500 and 8 <= elapsed <= 11, (status, elapsed)
                assert '500 INTERNAL_ERROR timeout' in logs(log)
                a, b, c = arrivals
                assert b - a >= 3.4 and c - b >= .9, arrivals
                assert len({request[2]['Idempotency-Key'] for request in box.received}) == 1
            finally:
                box.release.set()


def farewell(path):
    who, reference = player(6), 'cs_farewell'

    def paid():
        time.sleep(2)
        return 200, signed(who, reference)[3]['data']['object']

    with service(path, paid) as (box, tls):
        with server(PROGRAM, **tls, STRIPE_SECRET_KEY=KEY, STRIPE_URL=box.url, APP_URL='https://app.invalid') as app:
            app.tokens[who] = token(who, accountId='account-6')
            client, _ = app.send('POST', '/api/v1/premium/confirm', who, dict(sessionId=reference))
            try:
                eventually(lambda: box.received)
                # A FIN alone still lets the buyer receive an answer. Reset the connection.
                client.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
            finally:
                client.close()
            assert app.stop() == 0
        assert count(reference) == 1, 'lost grant during shutdown'


def transport(path):
    separate_checkouts(path)
    checkout_deadline(path)

    def slow_paid():
        # Leave more than half the nine-second Stripe budget for admission and TLS.
        # The board tests cover the exact boundary of the separate queue deadline.
        time.sleep(4)
        return 200, signed(player(6), 'cs_slow')[3]['data']['object']

    success = 200, dict(id='cs_fixture', url='https://fixture.invalid/private-marker')
    plan = [503, 'break', success, 'hold', success, (401, b'private-marker'), (200, b'private-marker'), slow_paid]
    with service(path, *plan) as (box, tls), TemporaryFile() as log:
        options = checkout_settings(box.url, tls, WORKERS=1)
        with server(PROGRAM, log=log, **options) as app, ThreadPoolExecutor(2) as pool:
            who = player(6)
            app.tokens[who] = token(who, accountId='account-6')
            status, body, _ = app.ask('POST', CHECKOUT, who, {})
            assert status == 200 and body == success[1], status
            assert len(box.received) == 3
            headers = [request[2] for request in box.received]
            assert all(h['Authorization'] == 'Bearer ' + KEY for h in headers)
            assert len({h['Idempotency-Key'] for h in headers}) == 1 and headers[0]['Idempotency-Key']
            assert len({request[3] for request in box.received}) == 1
            first = pool.submit(app.ask, 'POST', CHECKOUT, who, {})
            eventually(lambda: len(box.received) >= 4, seconds=8)
            second = app.arrive(pool, 'POST', CHECKOUT, who, {})
            assert len(box.received) == 4 and not second.done()
            assert app.ask('GET', '/api/v1/premium/status', who, timeout=2)[0] == 200
            assert first.result(timeout=18)[0] == 500
            box.release.set()
            assert second.result(timeout=4)[0] == 503
            assert len(box.received) == 4
            assert app.ask('POST', CHECKOUT, who, {})[0] == 200
            assert len(box.received) == 5
            assert box.received[4][2]['Idempotency-Key'] != headers[0]['Idempotency-Key']
            assert app.ask('POST', CHECKOUT, who, {})[0] == 500
            assert app.ask('POST', '/api/v1/premium/confirm', who, dict(sessionId='cs_fixture'))[0] == 500
            # The original sends the form type on a session lookup too, but no body or retry key.
            assert all(h.get('Content-Type') == 'application/x-www-form-urlencoded' for _, _, h, _ in box.received)
            method, route, lookup, data = box.received[-1]
            assert (method, route, data) == ('GET', '/v1/checkout/sessions/cs_fixture', b'')
            assert 'Idempotency-Key' not in lookup
            for cause in ('timeout', 'refused', 'answer'):
                assert logs(log).count('500 INTERNAL_ERROR ' + cause) == 1, cause
            paid = pool.submit(app.ask, 'POST', '/api/v1/premium/confirm', who, dict(sessionId='cs_slow'))
            eventually(lambda: len(box.received) == len(plan), seconds=8)
            assert box.received[-1][:2] == ('GET', '/v1/checkout/sessions/cs_slow')
            status, _, elapsed = paid.result(timeout=18)
            assert elapsed >= 4 and status == 200 and count('cs_slow') == 1, ('slow confirmation', status)
        log.seek(0)
        text = log.read()
        for word in (KEY, SECRET, 'private-marker', 'cs_fixture', '@example.invalid'):
            assert word.encode() not in text
    print('TLS retry identity, per-player limit, database availability, timeout and log privacy passed', flush=True)


if __name__ == '__main__':
    with certified() as path:
        SETTINGS['SSL_CERT_FILE'] = path / 'issuer.crt'
        run_tests({'guards': lambda _: guards(), 'ownership': lambda _: ownership(),
                   'recovery': lambda _: recovery(), 'concurrent': lambda _: concurrent(),
                   'causes': lambda _: causes(path), 'transport': lambda _: transport(path),
                   'farewell': lambda _: farewell(path)})
