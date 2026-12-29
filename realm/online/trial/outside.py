"""An isolated HTTPS service for database trials.

Each plan entry supplies a status, a (status, body) pair, 'hold' or 'break',
either directly or through a zero-argument callback."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Lock, Thread
import json
import os
import ssl
import subprocess


BOT_KEY = "test-only-internal-" + "a" * 32
DISCORD = "/api/v1/discord/"


def bot_request(app, path, body=None):
    return app.ask("GET" if body is None else "POST", DISCORD + path, body=body, headers={"x-pocketrealm-bot-key": BOT_KEY})[:2]


@contextmanager
def certified():
    with TemporaryDirectory() as folder:
        path = Path(folder)
        authorities(path)
        yield path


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
    for label, name in (("valid", "localhost,IP:127.0.0.1,DNS:stripe.example.invalid,DNS:push.example.invalid,DNS:discord.example.invalid"), ("other", "other.invalid"), ("expired", "localhost")):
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


class HTTPS(ThreadingHTTPServer):
    failed = False
    attempts = 0
    parallel_handshakes = False

    def get_request(self):
        sock, addr = super().get_request()
        self.attempts += 1
        sock.settimeout(10)
        return self.context.wrap_socket(sock, server_side=True, do_handshake_on_connect=not self.parallel_handshakes), addr


class Capture(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        box = self.server
        data = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        with box.lock:
            index = len(box.received)
            box.received.append((self.command, self.path, self.headers, data))
            reply = box.plan[index] if index < len(box.plan) else 200
        if callable(reply):
            reply = reply()
        if reply == 'hold':
            box.release.wait(45)
            reply = 200
        if reply == 'break':
            self.wfile.write(b'HTTP/1.1 200 OK\r\nContent-Length: 3\r\n\r\nx')
            return
        status, body = reply if isinstance(reply, tuple) else (reply, b'')
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        try:
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass

    do_GET = do_POST


@contextmanager
def service(path, *plan, certificate='valid', old=False, stranger=False, handler=Capture):
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    if old:
        context.maximum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(path / (certificate + '.crt'), path / 'host.key')
    with HTTPS(('127.0.0.1', 0), handler) as box:
        box.context, box.plan, box.release = context, plan, Event()
        box.received, box.lock = [], Lock()
        box.url = f'https://localhost:{box.server_port}'
        thread = Thread(target=box.serve_forever, args=(.05,), daemon=True)
        thread.start()
        try:
            yield box, dict(SSL_CERT_FILE=path / ('other-ca.crt' if stranger else 'issuer.crt'))
        finally:
            box.release.set()
            box.shutdown()
            thread.join()


def scheduled(program):
    """A scheduled boss reaches both channels once, even when the page is read twice."""
    import discord_desk as desk
    import push
    import rounds
    import rows
    from check import server, sql, standstill

    rows.load(rows.tables())
    desk.link(kinds=["boss_appeared"])
    sql("""UPDATE zones SET zone_type='town' WHERE zone_type='wild' AND name<>'Deep Forest';
           UPDATE players SET notify_boss_appeared=true;""")
    with certified() as path:
        with service(path, 201) as (box, certificates):
            with server(standstill(program), **push.SETTINGS, **desk.ON, **certificates) as app:
                actor, watcher, *_ = rounds.login(app)
                push.subscribe(app, box.url + '/watcher', watcher)
                for _ in range(2):
                    assert app.ask("GET", "/api/v1/events", actor)[0] == 200
                push.eventually(lambda: box.received)
                assert sql("SELECT count(*) FROM boss_encounters") == [["1"]]
                assert desk.events("boss_appeared") == [(desk.USER, dict(bossName="Alpha Wolf", zoneName="Deep Forest"))]
            assert [request[1] for request in box.received] == ["/watcher"]


if __name__ == "__main__":
    from check import run_tests
    run_tests([scheduled])
