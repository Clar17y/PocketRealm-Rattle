"""Account mail and post-commit delivery in the closed trial database. Run with ./online."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, ExitStack
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import median, quantiles
from threading import Event, Thread
import json
import os
import re
import signal
import ssl
import subprocess
import sys
import tempfile
import time

from check import DATABASE, Proxy, Session, newcomer, player, server, sql, token

PROGRAM = sys.argv[1]
AUTH = '/api/v1/auth/'
KEY = 're_local_fixture'
APP = 'https://play.example.invalid'
FROM = 'host@example.invalid'
NAME = 'Trial<&"\'>'
SECRETS = [KEY, APP, NAME, 'Trial1', 'BeforeMail', 'Arrival', '@example.invalid', 'token=', 'Some-Long-Secret-5178', 'U*U']


def eventually(test, seconds=6):
    end = time.monotonic() + seconds
    while not test():
        assert time.monotonic() < end, 'condition timed out'
        time.sleep(.02)


@contextmanager
def audit():
    with tempfile.TemporaryFile() as log:
        yield log
        text = logs(log)
        assert not any(secret in text for secret in SECRETS)
        assert not re.search(r'\b[0-9a-f]{64}\b', text)
        assert not re.search(r'\beyJ[\w-]+\.[\w-]+\.[\w-]+', text)


def logs(log):
    return os.pread(log.fileno(), os.fstat(log.fileno()).st_size, 0).decode()


def authorities(path):
    # Same P-256 issuer and extensions as the hosted database trial.
    (path / "req").write_text("[req]\ndistinguished_name=name\n[name]\n")
    (path / "top").write_text("basicConstraints=critical,CA:TRUE\nkeyUsage=critical,keyCertSign\n")
    (path / "serial").write_text("01\n")
    (path / "index").touch()

    def openssl(*args):
        subprocess.run(["/usr/bin/openssl", *args], cwd=path, env={"OPENSSL_CONF": "/dev/null"},
                       capture_output=True, check=True, timeout=10)

    for label in ("issuer", "host"):
        openssl("req", "-config", "req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
                "-nodes", "-keyout", label + ".key", "-out", label + ".csr", "-subj", "/CN=" + label)
    openssl("x509", "-req", "-in", "issuer.csr", "-signkey", "issuer.key", "-days", "2",
            "-extfile", "top", "-out", "issuer.crt")
    os.chmod(path / "host.key", 0o600)
    for label, name in (("valid", "localhost"), ("other", "other.invalid"), ("expired", "localhost")):
        (path / "ca").write_text(
            "[ca]\ndefault_ca=test\n[test]\nunique_subject=no\ndatabase=index\nserial=serial\nnew_certs_dir=.\n"
            "private_key=issuer.key\ncertificate=issuer.crt\ndefault_md=sha256\npolicy=names\n"
            "x509_extensions=leaf\n[names]\ncommonName=supplied\n[leaf]\nbasicConstraints=critical,CA:FALSE\n"
            f"keyUsage=critical,digitalSignature\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:{name}\n")
        dates = ["-startdate", "200101000000Z", "-enddate", "210101000000Z"] if label == "expired" else ["-days", "1"]
        openssl("ca", "-batch", "-config", "ca", "-in", "host.csr", "-out", label + ".crt", "-notext", *dates)

    openssl("req", "-config", "req", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:P-256",
            "-nodes", "-keyout", "other-ca.key", "-out", "other-ca.csr", "-subj", "/CN=other-ca")
    openssl("x509", "-req", "-in", "other-ca.csr", "-signkey", "other-ca.key", "-days", "2",
            "-extfile", "top", "-out", "other-ca.crt")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        box = self.server
        data = self.rfile.read(int(self.headers['Content-Length']))
        key = self.headers.get('Idempotency-Key', '')
        if (self.path != '/emails' or self.headers.get('Authorization') != 'Bearer ' + KEY
                or self.headers.get('Content-Type') != 'application/json' or self.connection.version() != 'TLSv1.3'
                or not re.fullmatch('[0-9a-f]{32}', key) or key.encode() in data or box.keys.setdefault(key, data) != data):
            box.failed = True
        index = len(box.letters)
        box.times.append(time.monotonic())
        box.letters.append(json.loads(data))
        answer = box.plan[index] if index < len(box.plan) else 200
        if answer == 'hold':
            box.release.wait(45)
            answer = 200
        if answer == 'break':
            self.wfile.write(b'HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nx')
            return
        body = b'x' * 70000 if answer == 'large' else b'{}'
        try:
            self.send_response(200 if answer == 'large' else answer)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass


class HTTPS(ThreadingHTTPServer):
    failed = False
    attempts = 0

    def get_request(self):
        sock, addr = super().get_request()
        self.attempts += 1
        sock.settimeout(10)
        return self.context.wrap_socket(sock, server_side=True), addr


@contextmanager
def service(path, *plan, certificate='valid', old=False, stranger=False):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    if old:
        context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(path / (certificate + '.crt'), path / 'host.key')
    with HTTPS(('127.0.0.1', 0), Handler) as box:
        box.context, box.plan, box.release = context, plan, Event()
        box.times, box.letters, box.keys = [], [], {}
        thread = Thread(target=box.serve_forever, args=(.05,), daemon=True)
        thread.start()
        try:
            settings = dict(RESEND_API_KEY=KEY, RESEND_URL=f'https://localhost:{box.server_port}/emails',
                            EMAIL_FROM=FROM, APP_URL=APP, SSL_CERT_FILE=path / ('other-ca.crt' if stranger else 'issuer.crt'))
            yield box, settings
            # A repeat keeps the key of its letter, and no two letters share one.
            assert not box.failed and len(set(box.keys.values())) == len(box.keys)
        finally:
            box.release.set()
            box.shutdown()
            thread.join()


def resend(s, i, timeout=60):
    who = player(i)
    s.tokens[who] = token(who, accountId=f'account-{i}')
    return s.ask('POST', AUTH + 'resend-verification', who, {}, headers=forward(i), timeout=timeout)[0]


def change(s, who, password, email, headers=()):
    assert s.ask('POST', AUTH + 'change-email', who, dict(password=password, email=email), headers=headers)[0] == 200


def outside():
    a, b = player(4), player(5)
    endpoint = 'https://example.invalid/push'
    with audit() as log, server(PROGRAM, log=log) as s:
        for i in (4, 5):
            s.tokens[player(i)] = token(player(i), accountId=f'account-{i}')

        def request(method, path, who=a, body=None, status=200):
            code, result, _ = s.ask(method, '/api/v1/' + path, who, body)
            assert code == status, (path, code)
            return result

        for suffix, method in [('notifications/status', 'GET'), ('notifications/subscribe', 'POST'),
                               ('notifications/unsubscribe', 'DELETE'), ('premium/purchases', 'GET'),
                               ('premium/checkout', 'POST'), ('premium/confirm', 'POST'),
                               ('discord/link', 'GET'), ('discord/link', 'POST')]:
            request(method, suffix, None, status=401)
        for key in ('first', 'changed'):
            body = dict(endpoint=endpoint, keys={'p256dh': 'device', 'auth': key})
            assert request('POST', 'notifications/subscribe', a, body) == {'success': True}
        assert sql("SELECT auth FROM push_subscriptions") == [['changed']]
        for who, subscribed in [(a, True), (b, False)]:
            assert request('GET', 'notifications/status', who) == {'subscribed': subscribed, 'vapidPublicKey': None}
        for who in (b, a, a):
            request('DELETE', 'notifications/unsubscribe', who, {'endpoint': endpoint})
            assert request('GET', 'notifications/status')['subscribed'] == (who == b)
        assert request('GET', 'premium/purchases') == {'purchases': []}
        sql(f"""INSERT INTO premium_purchases (id, player_id, provider, product_type, status, amount, currency,
                 champion_days_granted, granted_from, granted_until, metadata, created_at)
                 SELECT 'purchase-' || i, '{a}', 'admin', 'champion', 'paid', 0, 'gbp', 1,
                        '2026-06-17', '2026-06-18', '{{"source":"test"}}', '2026-06-17'::timestamp + i * interval '1 ms'
                 FROM generate_series(1,2) i""")
        purchases = request('GET', 'premium/purchases')['purchases']
        assert [p['id'] for p in purchases] == ['purchase-2', 'purchase-1']
        assert purchases[0] == dict(id='purchase-2', playerId=a, provider='admin', providerSessionId=None,
                                    providerPaymentIntentId=None, productType='champion', status='paid', amount=0,
                                    currency='gbp', championDaysGranted=1, grantedFrom='2026-06-17T00:00:00.000Z',
                                    grantedUntil='2026-06-18T00:00:00.000Z', metadata={'source': 'test'},
                                    createdAt='2026-06-17T00:00:00.002Z')
        assert request('GET', 'premium/purchases', b) == {'purchases': []}
        for path, body in [('premium/checkout', {}), ('premium/confirm', {'sessionId': 'id'})]:
            assert request('POST', path, a, body, 503)['error']['code'] == 'STRIPE_NOT_CONFIGURED'
        assert request('GET', 'discord/link') == dict(linked=False, link=None)
        assert request('POST', 'discord/link', a, {'code': ' abCD1234 '}, 400)['error']['code'] == 'DISCORD_LINK_CODE_INVALID'
        sql("""INSERT INTO discord_account_links (id, discord_user_id, discord_guild_id, account_id, updated_at)
               VALUES ('trial', '123456789012345678', '234567890123456789', 'account-4', now())""")
        assert request('GET', 'discord/link')['link']['id'] == 'trial'
        assert request('GET', 'discord/link', b)['linked'] is False
        sql("UPDATE discord_account_links SET unlinked_at=now() WHERE id='trial'")
        assert request('GET', 'discord/link')['linked'] is False
    print('outside: guards, two players, upsert, deletion, purchases, Stripe and Discord', flush=True)


def disabled():
    with audit() as log:
        with newcomer(PROGRAM, 'BeforeMail', log=log) as (s, who, _, credentials):
            sql("UPDATE accounts SET email_verified=true WHERE id='account-7'")
            holder = Session()
            try:
                holder.ask('BEGIN; LOCK TABLE accounts, players IN ACCESS EXCLUSIVE MODE;')
                for email in ('player1@example.invalid', 'player7@example.invalid', 'absent@example.invalid'):
                    status, body, _ = s.ask('POST', AUTH + 'forgot-password', body={'email': email}, timeout=3)
                    assert status == 503 and body['error']['code'] == 'EMAIL_NOT_CONFIGURED'
                    assert body['error']['message'] == 'This server sends no mail.'
                assert resend(s, 1, timeout=3) == resend(s, 7, timeout=3) == 503
            finally:
                holder.close()
            assert sql("SELECT count(*) FROM password_reset_tokens") == [['0']]
            change(s, who, credentials['password'], 'disabled@example.invalid')
            change(s, who, credentials['password'], credentials['email'])
        assert logs(log).count('This server sends no mail.') == 1
    print('disabled: neutral 503, registration and address change', flush=True)


def link_row(raw, kind, account):
    assert re.fullmatch('[0-9a-f]{64}', raw)
    table, seconds = ('email_verification_tokens', 86400) if kind == 'verify' else ('password_reset_tokens', 3600)
    stored = sql(f"SELECT token_hash, abs(extract(epoch FROM expires_at - created_at) - {seconds}) < 15 "
                 f"FROM {table} WHERE account_id = '{account}'")
    assert stored == [[sha256(raw.encode()).hexdigest(), 't']]
    SECRETS.append(raw)


def link(kind, name, **changes):
    env = dict(os.environ, DATABASE_URL=DATABASE, ALLOW_INSECURE_DATABASE='1', APP_URL=APP) | changes
    return subprocess.run([PROGRAM, 'link', kind, name], env=env, capture_output=True, text=True, timeout=22)


def manual():
    sql("UPDATE players SET is_bot = true WHERE username = 'Trial9'")
    state = """SELECT email_verified FROM accounts WHERE id = 'account-8';
               SELECT account_id FROM email_verification_tokens; SELECT account_id FROM password_reset_tokens"""
    # A link needs the website that it leads to.
    websites = [('Trial8', 'APP_URL', {'APP_URL': address}) for address in ('', APP + '/', 'http://play.example.invalid')]
    for kind, page in (('verify', 'verify-email'), ('reset', 'reset-password')):
        before = sql(state)
        for name, reason, changes in [('Trial9', 'bot', {}), ('Nobody', 'name', {}),
                                      ('Trial1', 'DATABASE_URL', {'DATABASE_URL': ''}), *websites]:
            bad = link(kind, name, **changes)
            assert bad.returncode == 1 and not bad.stdout and reason in bad.stderr and len(bad.stderr.splitlines()) == 1, reason
        assert sql(state) == before
        result = link(kind, 'Trial8')
        prefix = APP + '/' + page + '?token='
        assert result.returncode == 0 and result.stdout.startswith(prefix) and not result.stderr
        link_row(result.stdout[len(prefix):].removesuffix('\n'), kind, 'account-8')
    assert sql("SELECT email_verified FROM accounts WHERE id='account-8'") == [['t']]
    print('manual: both links, expiry, confirmation, missing player, bot, database and website', flush=True)


def leftovers():
    """What an account cannot take back, as in the original. The entry contract and the guide name it."""
    with audit() as log, newcomer(PROGRAM, 'Leftover', log=log) as (s, who, rotated, credentials):
        def session(path, body):
            status, answer, _ = s.ask('POST', AUTH + path, body=body)
            assert status == 200, path
            s.tokens[who] = answer['accessToken']
            return {'refreshToken': answer['refreshToken']}

        def turns(process, refresh):
            process.tokens[who] = refresh['refreshToken']
            return process.ask('GET', '/api/v1/turns', who)[0]

        left = session('refresh', rotated)
        assert s.ask('POST', AUTH + 'logout', body=left)[0] == 200
        changed = session('login', credentials)
        raw = link('reset', 'Leftover').stdout.rstrip('\n').split('token=')[1]
        moved = {'email': 'moved@example.invalid', 'password': 'Another-Long-Secret-5178'}
        SECRETS.extend((raw, moved['password']))
        change(s, who, credentials['password'], moved['email'])
        passwords = {'currentPassword': credentials['password'], 'newPassword': moved['password']}
        assert s.ask('POST', AUTH + 'change-password', who, passwords)[0] == 200
        reset = session('login', moved)
        # The link is older than the address and the password.
        assert s.ask('POST', AUTH + 'reset-password', body={'token': raw, 'password': credentials['password']})[0] == 200
        ended = [rotated, left, changed, reset]
        for refresh in ended:
            assert s.ask('POST', AUTH + 'refresh', body=refresh)[0] == 401 and turns(s, refresh) == 200
        with server(PROGRAM, JWT_SECRET='another-disposable-key-' + '7' * 20, log=log) as other:
            assert [turns(other, refresh) for refresh in ended] == [401] * 4
        change(s, who, credentials['password'], credentials['email'])
    print('leftovers: ended refresh tokens still open the game, an old reset link works, a new key ends both', flush=True)


def letter(data, email, name, kind):
    verify = kind == 'verify'
    assert data['from'] == FROM and data['to'] == email
    assert data['subject'] == ('Verify your email' if verify else 'Reset your password') + ' — Pocketrealm'
    assert name in data['html']
    prefix = APP + ('/verify-email' if verify else '/reset-password') + '?token='
    raw = data['html'].split('href="' + prefix)[1].split('"')[0]
    account = sql(f"SELECT id FROM accounts WHERE email='{email}'")[0][0]
    link_row(raw, kind, account)
    return raw


def letters(path):
    with audit() as log, service(path) as (box, settings):
        with newcomer(PROGRAM, 'Arrival', log=log, **settings) as (s, who, _, credentials):
            eventually(lambda: len(box.letters) == 1)
            letter(box.letters[0], credentials['email'], 'Arrival', 'verify')
            change(s, who, credentials['password'], 'second@example.invalid')
            eventually(lambda: len(box.letters) == 2)
            letter(box.letters[1], 'second@example.invalid', 'Arrival', 'verify')
            change(s, who, credentials['password'], credentials['email'])
            eventually(lambda: len(box.letters) == 3)
            sql("""UPDATE players SET username = $name$Trial<&"'>$name$ WHERE username = 'Trial1';
                   UPDATE accounts SET active_player_id = (SELECT id FROM players WHERE account_id='account-1')
                   WHERE id='account-1'""")
            assert resend(s, 1) == 200
            eventually(lambda: len(box.letters) == 4)
            email = 'player1@example.invalid'
            name = "Trial&lt;&amp;&quot;'&gt;"
            raw = letter(box.letters[3], email, name, 'verify')
            assert s.ask('POST', AUTH + 'verify-email', body={'token': raw})[0] == 200
            assert resend(s, 1) == 400
            for address in ('absent@example.invalid', 'player3@example.invalid', email):
                assert s.ask('POST', AUTH + 'forgot-password', body={'email': address})[0] == 200
            eventually(lambda: len(box.letters) == 5)
            raw = letter(box.letters[4], email, name, 'reset')
            request = {'token': raw, 'password': credentials['password']}
            assert s.ask('POST', AUTH + 'reset-password', body=request)[0] == 200
            assert s.ask('POST', AUTH + 'reset-password', body=request)[0] == 400
        assert len(box.letters) == 5
    print('registration, change, escaped resend, verification, reset and one use', flush=True)


def certificates(path):
    for label, opts in [('name', dict(certificate='other')), ('expired', dict(certificate='expired')),
                        ('authority', dict(stranger=True)), ('TLS 1.2', dict(old=True))]:
        with service(path, **opts) as (box, settings), audit() as log:
            with server(PROGRAM, log=log, **settings) as s:
                assert resend(s, 2) == 200
                eventually(lambda: 'Mail: 0' in logs(log))
            assert box.attempts == 1 and not box.letters and logs(log).count('Mail: 0') == 1, label
    print('wrong name, expired, unknown issuer and TLS 1.2 refused before HTTP', flush=True)


def failures(path):
    plan = [401, 429, 409, 200, 500, 500, 500, 'break', 'large', 'hold', 200]
    with service(path, *plan) as (box, settings), audit() as log:
        with server(PROGRAM, log=log, **settings) as s:
            for i in range(10, 17):
                assert resend(s, i) == 200
            eventually(lambda: len(box.letters) >= len(plan), 65)
            assert [d['to'] for d in box.letters] == [f'player{i}@example.invalid' for i in (10, 11, 11, 11, 12, 12, 12, 13, 14, 15, 16)]
            for i in (1, 4):
                assert box.letters[i] == box.letters[i+1] == box.letters[i+2]
                assert box.times[i+1] - box.times[i] >= 1.95 and box.times[i+2] - box.times[i+1] >= 9.95
            assert 19 <= box.times[-1] - box.times[-2] < 26
        assert [line for line in logs(log).splitlines() if line.startswith('Mail:')] == [
            'Mail: 401', 'Mail: 500', 'Mail: 0', 'Mail: 0', 'Mail: 0']
    print('401, 429 and 409 then 200, 500 three times, early EOF, over 64 KiB and timeout', flush=True)


def commits(path):
    with service(path) as (box, settings), audit() as log:
        for i, plan in enumerate(('before', 'after', 'late'), 20):
            proxy = Proxy()
            with server(PROGRAM, proxy.url, log=log, **settings) as s:
                proxy.plan = plan
                assert resend(s, i) == 200
                assert proxy.plan is None and proxy.probes > 0
                eventually(lambda: len(box.letters) == i - 19)
                letter(box.letters[-1], f'player{i}@example.invalid', 'Adventurer', 'verify')
        sql("""CREATE FUNCTION rattle.reject_mail() RETURNS trigger LANGUAGE plpgsql AS $$
                 BEGIN RAISE EXCEPTION 'refuse'; END $$;
               CREATE CONSTRAINT TRIGGER reject_mail AFTER INSERT ON email_verification_tokens
                 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION rattle.reject_mail()""")
        try:
            with server(PROGRAM, log=log, **settings) as s:
                assert resend(s, 24) >= 500
            assert sql("SELECT count(*) FROM email_verification_tokens WHERE account_id = 'account-24'") == [['0']]
        finally:
            sql("DROP TRIGGER reject_mail ON email_verification_tokens; DROP FUNCTION rattle.reject_mail()")
        with server(PROGRAM, log=log, **settings) as s, ThreadPoolExecutor(4) as pool:
            assert list(pool.map(lambda i: resend(s, i), (31, 31, 32, 32))) == [200] * 4
            eventually(lambda: len(box.letters) == 7)
            for i in (31, 32):
                email = f'player{i}@example.invalid'
                sent = [d for d in box.letters if d['to'] == email]
                assert len(sent) == 2 and sent[0] != sent[1]
                letter(sent[-1], email, 'Adventurer', 'verify')
        assert len(box.letters) == 7
        proxy = Proxy()
        with server(PROGRAM, proxy.url, log=log, **settings) as s:
            proxy.plan = 'gone'
            assert resend(s, 39) >= 500 and 'RESULT_UNKNOWN' in logs(log)
            assert proxy.plan == 'closed'
        assert len(box.letters) == 7
    print('lost COMMIT, recovered receipt, deferred refusal, concurrent resend and replacement', flush=True)


def play(s, i, first=801):
    status, _, elapsed = s.spend(player(first + i % 4), 1, headers={'x-forwarded-for': f'198.51.100.{1+i%100}'})
    assert status == 200
    return elapsed * 1000


def forward(i):
    return {'x-forwarded-for': f'192.0.{i // 250}.{i % 250 + 1}'}


def saturation(path):
    with service(path, 'hold') as (box, settings), audit() as log, server(PROGRAM, log=log, **settings) as s:
        # Prepare every connection first. Release the bodies together, before reading any response.
        with ExitStack() as stack:
            clients = []
            for i in range(100, 400):
                client = HTTPConnection('127.0.0.1', s.port, timeout=15)
                stack.callback(client.close)
                client.putrequest('POST', AUTH + 'resend-verification')
                client.putheader('Content-Length', '2')
                client.putheader('Content-Type', 'application/json')
                client.putheader('Authorization', 'Bearer ' + token(player(i), accountId=f'account-{i}'))
                client.putheader('X-Forwarded-For', forward(i)['x-forwarded-for'])
                client.endheaders()
                clients.append(client)
            for client in clients:
                client.send(b'{}')
            elapsed = [play(s, i) for i in range(100)]
            for client in clients:
                with client.getresponse() as response:
                    assert response.status == 200
                    response.read()
        eventually(lambda: len(box.letters) == 1)
        assert logs(log).count('Mail: full') == 43
        start = time.monotonic()
        s.process.send_signal(signal.SIGTERM)
        eventually(lambda: 'Stopping.' in logs(log))
        assert s.process.poll() is None
        box.release.set()
        assert s.process.wait(21) == 0 and time.monotonic() - start < 21
        assert 'Mail dropped: 256' in logs(log) and len(box.letters) == 1
    print('300 concurrent resends, 1 running, 256 queued, 43 refused, SIGTERM, play p50/p95 ms', times(elapsed), flush=True)


def times(sample):
    return f'{median(sample):.2f}/{quantiles(sample, n=20)[18]:.2f}'


def batch(s, first, run):
    with ThreadPoolExecutor(12) as pool:
        jobs = [pool.submit(change, s, player(i), 'U*U', f'round{run}-{i}@example.invalid', forward(i))
                for i in range(first, first + 300)]
        for job in jobs:
            job.result()


def together(path, run, samples):
    # The two servers share machine load and a database but have disjoint players.
    # Reverse the two sets of accounts on the second run. Start each pair of plays together.
    with service(path, 'hold') as (box, settings), audit() as log:
        with server(PROGRAM, log=log) as off, server(PROGRAM, log=log, **settings) as on, ThreadPoolExecutor(4) as pool:
            servers = [on, off] if run % 2 else [off, on]
            for index, s in enumerate(servers):
                first = 100 + index * 300
                for i in range(first, first + 300):
                    s.tokens[player(i)] = token(player(i), accountId=f'account-{i}')
                for i in range(8):
                    play(s, i, 801 + index * 4)

            def pair(stage, i):
                calls = [pool.submit(play, s, i, 801 + j * 4) for j, s in enumerate(servers)]
                for s, job in zip(servers, calls):
                    samples[s is on][stage].append(job.result())

            jobs = [pool.submit(batch, s, 100 + j * 300, run) for j, s in enumerate(servers)]
            start = len(samples[False][0])
            i = 0
            while not all(job.done() for job in jobs):
                pair(0, i)
                i += 1
            for job in jobs:
                job.result()
            for i in range(200):
                pair(1, i)
            for enabled, (burst, steady) in samples.items():
                print('run', run, 'mail', enabled, 'play p50/p95 ms during/after',
                      times(burst[start:]), times(steady[-200:]), flush=True)
            on.process.send_signal(signal.SIGTERM)
            eventually(lambda: 'Stopping.' in logs(log))
            box.release.set()
        # saturation() checks the exact numbers. Here a busy machine may need longer than the 20 seconds
        # after which the sender gives the held letter up and takes the next one.
        tried, full = len({d['to'] for d in box.letters}), logs(log).count('Mail: full')
        dropped = int(re.search(r'Mail dropped: (\d+)', logs(log))[1])
        assert tried and tried + full + dropped == 300, (tried, full, dropped)


def load(path):
    # Resend with no key returns before the database. Use address changes so both arms
    # verify the same password, replace 300 tokens and commit the same number of rows.
    # The password and hash are a published test vector from the bcrypt tests.
    sql("""UPDATE accounts SET password_hash='$2a$05$CCCCCCCCCCCCCCCCCCCCC.E5YPO9kmyuRGyh0XouQYb4YMJKvyOeW'
           WHERE id IN (SELECT 'account-' || i FROM generate_series(100,699) i);
           DELETE FROM email_verification_tokens WHERE account_id IN
             (SELECT 'account-' || i FROM generate_series(100,699) i)""")
    # Two equal servers on a shared machine already differ by up to 0.6 ms in the p50 and by up to 6 ms in the p95.
    # What the sender causes is there again in two more runs.
    assert same_latency(path, 0) or same_latency(path, 2), 'play latency rose twice'


def same_latency(path, first):
    samples = {False: ([], []), True: ([], [])}
    for run in (first, first + 1):
        together(path, run, samples)
    for enabled, (burst, steady) in samples.items():
        print('mail', enabled, 'play ms p50/p95 during 300 address changes and after',
              times(burst), times(steady), 'counts', len(burst), len(steady), flush=True)
    rises = []
    for off, on in zip(samples[False], samples[True]):
        middle, tail = (quantiles(on, n=20)[i] - quantiles(off, n=20)[i] for i in (9, 18))
        print(f'blocked sender minus no mail: p50 {middle:+.2f} ms, p95 {tail:+.2f} ms', flush=True)
        assert max(off + on) < 5000
        rises.append((middle, tail))
    return all(middle <= 2 and tail <= 10 for middle, tail in rises)


if __name__ == '__main__':
    disabled()
    outside()
    manual()
    leftovers()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        authorities(path)
        letters(path)
        certificates(path)
        commits(path)
        saturation(path)
        load(path)
        failures(path)
    print('mail checks passed, no secrets in server logs')
