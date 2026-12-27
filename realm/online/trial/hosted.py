"""Hosting checks. Only run in the closed lab, on its disposable database."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, ExitStack
import http.client
import os
from pathlib import Path
import socket
import ssl
import struct
import tempfile
import time
import subprocess
import sys
from urllib.parse import urlsplit, urlunsplit

import rows
from check import DATABASE, SECRET, Proxy, Session, server, sql, waits

PROGRAM = sys.argv[1]
DB = urlsplit(DATABASE)
assert DB.hostname == "127.0.0.1" and DB.path == "/pocketrealm_parity"
PLAIN = urlunsplit(DB._replace(query="sslmode=disable"))
HOSTED = dict(NODE_ENV="production", CORS_ORIGINS="https://game.invalid", TRUST_PROXY="1", ALLOW_INSECURE_DATABASE="1")


def refused(key, **changes):
    env = {"DATABASE_URL": PLAIN, "JWT_SECRET": SECRET, **HOSTED, **changes}
    env = {name: value for name, value in env.items() if value is not None}
    with subprocess.Popen([PROGRAM], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            out, err = child.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            raise AssertionError(f"accepted {key}") from None
    assert child.returncode == 2 and key in err and not out, (key, child.returncode)
    for value in (DB.password, SECRET, "private-marker"):
        assert value not in err


def settings():
    failed = []
    for key, value in [
        ("JWT_SECRET", None), ("JWT_SECRET", "private-marker"), ("JWT_SECRET", " " * 32),
        ("DATABASE_URL", None), ("DATABASE_URL", "postgres://game:private-marker@db.invalid/r?sslmode=wrong"),
        ("JWT_SECRT", "private-marker"), ("DATABSE_URL", "private-marker"), ("WORKRES", "private-marker"),
        ("PORRT", "private-marker"), ("PORT", "65536"), ("WORKERS", "0"), ("PASSWORD_THREADS", "65"),
        ("PLACES", "0"), ("KEPT_STATEMENTS", "-1"), ("LIVE_OPENINGS", "0"), ("PER_ADDRESS", "0"),
        ("NODE_ENV", "prod"), ("CORS_ORIGINS", "*"), ("TRUST_PROXY", "0"), ("ACCESS_TOKEN_TTL_MINUTES", "7m")
    ]:
        try:
            refused(key, **{key: value})
        except AssertionError:
            failed.append(key)
    try:
        refused("DATABASE_URL", ALLOW_INSECURE_DATABASE=None)
    except AssertionError:
        failed.append("plaintext")
    refused("DATABASE_URL", DATABASE_URL=PLAIN + "&sslmode=disable")
    refused("DATABASE_URL", PORT="0", ONLINE_TRIAL="0", ALLOW_INSECURE_DATABASE=None)
    refused("PORT", PORT="0", ONLINE_TRIAL="0")
    assert not failed, failed
    with socket.create_server(("127.0.0.1", 0)) as reserve:
        port = reserve.getsockname()[1]
    with server(PROGRAM, PLAIN, PORT=port, ONLINE_TRIAL=0, **HOSTED) as app:
        assert app.port == port
        # A proxy has appended the real address after any untrusted prefix.
        def request(prefix, client):
            return app.ask("GET", "/api/v1/turns", headers={"X-Forwarded-For": f"192.0.2.{prefix}, 198.51.100.{client}"})[0]
        for i in range(120):
            assert request(i, 1) == 401
        assert request(120, 1) == 429 and request(120, 2) == 401
    print("rejected unsafe settings without disclosing their values")


def command(mode, **env):
    return subprocess.run([PROGRAM, mode], capture_output=True, text=True, timeout=40, env=env)


def preflight():
    names = rows.tables()
    count = rows.load(names)
    sql("ALTER SCHEMA rattle RENAME TO original_trial;")
    try:
        def check(expected):
            before = rows.snapshot(names)
            run = command("check", DATABASE_URL=PLAIN, ALLOW_INSECURE_DATABASE="1")
            assert not sql("SELECT 1 FROM pg_namespace WHERE nspname='rattle';")
            assert rows.snapshot(names) == before
            assert run.returncode == int(bool(expected)), (run.returncode, run.stderr[:250], run.stdout[:250])
            for field in expected:
                assert field in run.stdout, (field, run.stdout[:250])
            assert DB.password not in run.stderr + run.stdout
            print(f"checked {count} original records, {len(expected)} expected issues, unchanged")

        check([])
        # The operator command must never inherit the disposable server's transport exception.
        unsafe = command("check", DATABASE_URL=PLAIN, PORT="0")
        sql("""UPDATE players SET attributes='{"vitality":160}',attribute_points=0;
               UPDATE turn_banks SET current_turns=100000;""")
        check([])
        sql("""UPDATE players SET attributes='{"vitality":161}',character_xp=1000000001;
               UPDATE turn_banks SET current_turns=100001,regen_progress=-1;
               UPDATE player_skills SET level=101;
               UPDATE item_templates SET name='Not an item' WHERE name IN ('Wooden Sword','Copper Ore');
               UPDATE players SET tutorial_step=99;
               UPDATE player_skills SET daily_xp_gained=1000000001;
               UPDATE crafting_recipes SET materials='[{"templateId":"absent","quantity":1}]';
               UPDATE zones SET is_starter=false;
               UPDATE zones SET name='Unknown' WHERE name='Forest Edge';
               INSERT INTO guilds(id,name,tag,leader_id) SELECT 'probe','Probe','PR',id FROM players LIMIT 1;
               INSERT INTO guild_expeditions(id,guild_id,tier,theme_id,total_rooms,room_definitions,launched_by)
                   SELECT 'probe','probe',1,'unknown',1,'[]',leader_id FROM guilds WHERE id='probe';""")
        check(["players.vitality", "players.character_xp", "turn_banks.current_turns", "turn_banks.regen_progress",
               "player_skills.level", "item_templates.name", "zones.name", "guild_expeditions.theme_id",
               "player_skills.daily_xp_gained", "crafting_recipes.materials", "players.tutorial_step", "zones.is_starter"])
        assert unsafe.returncode == 2 and "DATABASE_URL" in unsafe.stderr
    finally:
        sql("ALTER SCHEMA original_trial RENAME TO rattle;")


def local_site():
    with hosted(CORS_ORIGINS="http://localhost:3002,http://127.0.0.1:3002") as app:
        assert app.ask("GET", "/health/live", headers={"Origin": "http://localhost:3002"})[0] == 200
    refused("CORS_ORIGINS", CORS_ORIGINS="http://game.invalid")
    print("local website allowed, public HTTP origin refused")


def health():
    with server(PROGRAM) as app:
        port = str(app.port)
        assert command("health", PORT=port).returncode == 0
    assert command("health", PORT=port).returncode != 0
    print("health command follows live listener")


def tls():
    # The lab starts PostgreSQL in its own root. Its /tmp is shared with the test.
    with tempfile.TemporaryDirectory(dir="/postgres/tmp") as folder:
        path = Path(folder)
        local = "/tmp/" + path.name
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

        def certificate(label):
            # Wait for a new TLS connection to present this exact leaf after the reload.
            sql(f"""ALTER SYSTEM SET ssl_key_file='{local}/host.key';
                    ALTER SYSTEM SET ssl_cert_file='{local}/{label}.crt';
                    ALTER SYSTEM SET ssl=on;
                    SELECT pg_reload_conf();""")
            expected = ssl.PEM_cert_to_DER_cert((path / (label + ".crt")).read_text())
            # Only this observer ignores trust. The application always verifies the certificate.
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
            for _ in range(60):
                with socket.create_connection((DB.hostname, DB.port), 2) as sock:
                    sock.sendall(struct.pack("!II", 8, 80877103))
                    if sock.recv(1) == b"S":
                        with context.wrap_socket(sock, server_hostname="localhost") as stream:
                            if stream.getpeercert(binary_form=True) == expected:
                                return
                time.sleep(0.05)
            raise AssertionError("PostgreSQL did not load " + label)

        url = urlunsplit(DB._replace(netloc=DB.netloc.replace(DB.hostname, "localhost"),
                                     query=f"sslmode=verify-full&channel_binding=require&sslrootcert={path}/issuer.crt"))
        try:
            certificate("valid")
            with socket.create_server(("127.0.0.1", 0)) as reserve:
                port = reserve.getsockname()[1]
            hosted = dict(HOSTED, PORT=str(port), ALLOW_INSECURE_DATABASE="0")
            with server(PROGRAM, url, ONLINE_TRIAL=0, **hosted) as app:
                assert app.ask("GET", "/health/ready")[0] == 200
                assert sql("SELECT count(*) FROM pg_stat_ssl WHERE ssl AND version='TLSv1.3';")[0][0] != "0"
            # The lab supplies a second CA. A failure to read it would not exercise the handshake.
            stranger = url.replace(str(path / "issuer.crt"), "/tmp/stranger.crt")
            refused("Cannot connect to DATABASE_URL", DATABASE_URL=stranger, **hosted)
            for label in ("other", "expired"):
                certificate(label)
                refused("Cannot connect to DATABASE_URL", DATABASE_URL=url, **hosted)
            print("TLS PostgreSQL verified with channel binding, stranger, other name and expired leaf refused")
        finally:
            sql("""ALTER SYSTEM RESET ssl;
                   ALTER SYSTEM RESET ssl_key_file;
                   ALTER SYSTEM RESET ssl_cert_file;
                   SELECT pg_reload_conf();""")


def hosted(url=PLAIN, **options):
    with socket.create_server(("127.0.0.1", 0)) as reserve:
        port = reserve.getsockname()[1]
    return server(PROGRAM, url, PORT=port, ONLINE_TRIAL=0, **(HOSTED | options))


def season_indexes():
    return sql("""SELECT indexname FROM pg_indexes WHERE schemaname='public' AND
        ((tablename='encounter_sites' AND indexname='rattle_encounter_sites_source_log_id' AND indexdef LIKE '%(source_log_id)') OR
         (tablename='player_equipment' AND indexname='rattle_player_equipment_item_id' AND indexdef LIKE '%(item_id)'))""")


def lifecycle():
    names = rows.tables()
    count = rows.load(names)
    accounts = rows.snapshot(["accounts", "players", "turn_banks"])
    sql("ALTER SCHEMA rattle RENAME TO trial_saved;")
    try:
        # A conflict on the last table must roll back the earlier tables too.
        sql("""DROP INDEX IF EXISTS public.rattle_encounter_sites_source_log_id;
               DROP INDEX IF EXISTS public.rattle_player_equipment_item_id;
               CREATE SCHEMA rattle; CREATE TYPE rattle.pending_loot AS ENUM ('occupied');""")
        refused("Cannot install missing private tables")
        assert not sql("SELECT tablename FROM pg_tables WHERE schemaname='rattle';")
        assert not season_indexes()
        sql("DROP TYPE rattle.pending_loot; DROP SCHEMA rattle;")
        with hosted() as one, hosted() as two:
            assert rows.snapshot(["accounts", "players", "turn_banks"]) == accounts
            assert sql("SELECT count(*) FROM pg_tables WHERE schemaname='rattle';") == [["11"]]
            assert len(season_indexes()) == 2
            people = sql("SELECT id,low_hp_warning FROM players ORDER BY id LIMIT 2;")
            assert len(people) == 2
            with closing(Session()) as holder, ThreadPoolExecutor(2) as pool:
                holder.ask("BEGIN; SELECT id FROM players ORDER BY id LIMIT 2 FOR UPDATE;")
                writes = [pool.submit(one.ask, "PATCH", "/api/v1/player/settings", who, {"lowHpWarning": old != "t"})
                          for who, old in people]
                try:
                    waits(2)
                    one.process.terminate()
                    time.sleep(0.1)
                    assert one.process.poll() is None
                finally:
                    holder.ask("ROLLBACK;")
                assert [w.result()[0] for w in writes] == [200, 200]
            assert one.process.wait(25) == 0
            now = sql("SELECT id,low_hp_warning FROM players ORDER BY id LIMIT 2;")
            assert now == [[who, "f" if old == "t" else "t"] for who, old in people]
            assert two.ask("GET", "/api/v1/turns", people[0][0])[0] == 200
            print(f"started on {count} original records twice, two writes drained during SIGTERM and second process answered")
        sql("""INSERT INTO rattle.merge_failures(season_id, player_id) VALUES ('old', 'kept');
               ALTER TABLE rattle.merge_failures RENAME COLUMN failed_at TO hidden;""")
        refused("Check rattle.merge_failures")
        sql("ALTER TABLE rattle.merge_failures RENAME COLUMN hidden TO failed_at;")
        with hosted():
            assert sql("SELECT season_id, player_id FROM rattle.merge_failures WHERE failed_at IS NOT NULL;") == [["old", "kept"]]
        print("late conflict rolled back both indexes, malformed queue refused, earlier failure kept on restart")
    finally:
        sql("DROP SCHEMA IF EXISTS rattle CASCADE; ALTER SCHEMA trial_saved RENAME TO rattle;")


def batches():
    from check import example, player, token
    from statements import Meter

    def measured(name):
        meter = Meter()
        meter.reset()
        assert example(name, 1, meter)[1] == "answer 200 " + name
        # Ignore initial setup on worker and monitor connections.
        assert meter.held > 0
        return meter.held

    sql("""INSERT INTO seasons(id,name,starts_at,ends_at)
           VALUES ('host-a','A',now(),now()),('host-b','B',now(),now());""")
    try:
        assert measured("single") == measured("batch")

        def frozen(app):
            status, body, _ = app.ask("POST", "/api/v1/casino/exchange", who, {})
            assert status == 403 and body["error"]["code"] == "SEASON_ENDED", (status, body)

        who = player(99)
        with server(PROGRAM) as app:
            app.tokens[who] = token(who, seasonId="host-a")
            sql("UPDATE seasons SET status='ending' WHERE id='host-a';")
            frozen(app)
            sql("UPDATE seasons SET status='ended' WHERE id='host-a';")
            frozen(app)
        with closing(Session()) as holder:
            holder.ask("BEGIN; SELECT id FROM seasons WHERE id='host-b' FOR UPDATE;")
            try:
                assert example("due", 0) == ["answer 204 "]
                assert sql("SELECT id FROM seasons WHERE id='host-a' FOR UPDATE NOWAIT;") == [["host-a"]]
            finally:
                holder.ask("ROLLBACK;")
        assert example("due", 1)[1] == "answer 200 due"
        sql("DELETE FROM seasons WHERE id='host-a';")
        assert example("due", 0) == ["answer 204 "]
        assert example("batch", 1)[1] == "answer 200 batch"
    finally:
        sql("DELETE FROM seasons WHERE id IN ('host-a','host-b');")
    print("one lock statement per kind, locked and absent timer targets skipped, ordinary action retained")


def outage():
    proxy = Proxy()
    with hosted(proxy.url, WORKERS=2) as app:
        proxy.plan = "closed"
        start = time.monotonic()
        with proxy.lock:
            proxy.cut(*proxy.open)
        try:
            app.ready(503, seconds=9)
            assert app.ask("GET", "/health/live")[0] == 200
            time.sleep(max(0, start + 10 - time.monotonic()))
            assert app.ask("GET", "/health/ready")[0] == 503
        finally:
            proxy.plan = None
        app.ready()
        print(f"database cut for 10 s, ready again after {time.monotonic()-start:.2f} s")


def memory():
    with hosted(PER_ADDRESS=1200) as app:
        proc = Path(f"/proc/{app.process.pid}")

        def rss():
            return int((proc / "status").read_text().split("VmRSS:")[1].split()[0])

        def clients():
            # Count only sockets on this HTTP listener. Background database connections can change.
            # Ignore LISTEN and sockets without a file descriptor (e.g. TIME_WAIT).
            rows = (proc / "net/tcp").read_text().splitlines()[1:]
            return {int(fields[2].split(":")[1], 16): fields[3] for fields in map(str.split, rows)
                    if int(fields[1].split(":")[1], 16) == app.port and fields[3] != "0A" and fields[9] != "0"}

        before = rss()
        ports = set()
        with ExitStack() as stack:
            for _ in range(1000):
                conn = stack.enter_context(closing(http.client.HTTPConnection("127.0.0.1", app.port, timeout=10)))
                conn.request("GET", "/health/live")
                reply = conn.getresponse()
                assert reply.status == 200 and not reply.will_close
                reply.read()
                ports.add(conn.sock.getsockname()[1])
            connected = clients()
            assert len(ports) == 1000 and all(connected.get(port) == "01" for port in ports), len(connected)
            full = rss()
        for _ in range(100):
            if not clients():
                break
            time.sleep(0.05)
        assert not clients()
        app.ready()
        print(f"RSS KiB before={before}, with 1000 connections={full}, after close={rss()}, no HTTP clients left")


if __name__ == "__main__":
    for case in (settings, health, tls, memory, outage, batches, lifecycle, local_site, preflight):
        if len(sys.argv) < 3 or case.__name__ in sys.argv[2:]:
            case()
