"""Hosting checks. Only run in the closed lab, on its disposable database."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager, ExitStack
import http.client
import os
from pathlib import Path
import secrets
import socket
import ssl
import struct
import tempfile
import time
import subprocess
import sys
from types import SimpleNamespace
from urllib.parse import urlsplit, urlunsplit

import rows
from check import DATABASE, SECRET, Proxy, Session, logs, newcomer, port, server, sql, waits

PROGRAM = sys.argv[1]
DB = urlsplit(DATABASE)
assert DB.hostname == "127.0.0.1" and DB.path == "/pocketrealm_parity"
PLAIN = urlunsplit(DB._replace(query="sslmode=disable"))
HOSTED = dict(NODE_ENV="production", CORS_ORIGINS="https://game.invalid", TRUST_PROXY="1", ALLOW_INSECURE_DATABASE="1")
# HOSTING.md names these rights and indexes for a server that does not own the tables of the game.
RIGHTS = """GRANT CREATE ON DATABASE pocketrealm_parity TO guest;
            GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO guest;
            GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO guest;"""
INDEXES = {
    "rattle_encounter_sites_source_log_id": "encounter_sites(source_log_id)",
    "rattle_player_equipment_item_id": "player_equipment(item_id)",
}


def refused(expected, **changes):
    env = {"DATABASE_URL": PLAIN, "JWT_SECRET": SECRET, **HOSTED, **changes}
    env = {name: value for name, value in env.items() if value is not None}
    with subprocess.Popen([PROGRAM], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
        try:
            out, err = child.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.communicate()
            raise AssertionError(f"accepted instead of {expected}") from None
    assert child.returncode == 2 and expected in err and not out, (expected, child.returncode)
    for value in (DB.password, SECRET, "private-marker"):
        assert value not in err
    return err


def notice_backlog():
    import discord_desk as desk
    from check import soon
    rows.load(rows.tables())
    desk.link(kinds=["turns_capped"])
    sql(f"""UPDATE accounts SET is_premium=false;
            UPDATE turn_banks SET current_turns=64800,last_regen_at=now();
            INSERT INTO {desk.EVENTS}(id,discord_guild_id,type,payload,delivered_at)
            SELECT 'old-'||i,'{desk.GUILD}','other','{{}}',now()-interval '31 days' FROM generate_series(1,10005) i""")
    old = f"SELECT count(*) FROM {desk.EVENTS} WHERE delivered_at IS NOT NULL"
    with hosted(**desk.ON):
        soon(f"SELECT count(*) FROM {desk.EVENTS} WHERE type='turns_capped'", [["1"]])
        assert sql(old) == [["5"]], "unbounded notice cleanup"
    with hosted(**desk.ON):
        soon(old, [["0"]])
    assert len(desk.events("turns_capped")) == 1


def triage_queue():
    import discord_desk as desk
    import outside
    from check import eventually
    rows.load(rows.tables())
    desk.link()
    warning = "warning support triage delivery failed"
    with outside.certified() as path, tempfile.TemporaryFile() as log:
        # A missing trust file at the first ticket prevents initialization. The ticket still commits.
        url = "https://localhost:1/private-marker"
        with hosted(log=log, SSL_CERT_FILE=path / "missing", DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL=url, **desk.ON) as app:
            for _ in range(2):
                desk.bot(app, "reports", desk.REPORT, 201)
        assert logs(log).count(warning) == 2
        with hosted(log=log, SSL_CERT_FILE=path / "issuer.crt", DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL=url, **desk.ON) as app:
            desk.bot(app, "reports", desk.REPORT, 201)
            eventually(lambda: logs(log).count(warning) == 3)
        with outside.service(path, "hold") as (box, tls):
            with hosted(log=log, DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL=box.url, **desk.ON, **tls) as app:
                desk.bot(app, "reports", desk.REPORT, 201)
                eventually(lambda: box.received)
                def create(i):
                    headers = {"x-pocketrealm-bot-key": outside.BOT_KEY, "X-Forwarded-For": f"192.0.2.{1+i//100}"}
                    assert app.ask("POST", outside.DISCORD + "reports", body=desk.REPORT, headers=headers)[0] == 201
                with ThreadPoolExecutor(8) as pool:
                    list(pool.map(create, range(256)))
                assert len(box.received) == 1 and logs(log).count(warning) == 3
                create(256)
                eventually(lambda: logs(log).count(warning) == 4)
                assert len(box.received) == 1, "first card timed out before saturation"
                box.release.set()
                eventually(lambda: len(box.received) == 257, seconds=30)
        assert logs(log).count(warning) == 4 and "private-marker" not in logs(log)
        assert sql("SELECT count(*) FROM support_tickets WHERE discord_message_id IS NULL") == [["261"]]


def stripe_settings():
    from outside import certified
    with certified() as path:
        tls = dict(SSL_CERT_FILE=path / "issuer.crt")
        key = dict(STRIPE_SECRET_KEY="private-marker", **tls)
        for name in ("STRIPE_SECRET_KEY", "STRIPE_WEBHOOK_SECRET"):
            for suffix in (" ", "\n"):
                refused(name + " needs", APP_URL="https://game.invalid", **tls, **{name: "private-marker" + suffix})
        for url in (None, "", "https://game.invalid/", "https://game.invalid/path"):
            refused("APP_URL needs", APP_URL=url, **key)
        with hosted(APP_URL="https://game.invalid", **key) as app:
            app.ready()
    print("Stripe secrets and checkout return origin passed")


def outside_settings():
    refused("STRIPE_URL needs a base URL without a query", STRIPE_URL="https://localhost:8443/proxy?region=uk")
    with hosted(PORT=port(), STRIPE_URL="https://localhost:8443/proxy/", STRIPE_WEBHOOK_SECRET="   ") as app:
        app.ready()
        assert app.ask("POST", "/api/v1/premium/webhook/stripe", body={})[0] == 404
    for name in ("DISCORD_INTERNAL_API_KEY", "DISCORD_LINK_CODE_SECRET"):
        refused(name + " needs", **{name: "x" * 31})
    for name in ("STRIPE_URL", "DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL", "POCKETREALM_WEB_BASE_URL", "PUBLIC_WEB_URL"):
        refused(name + " needs", **{name: "http://private-marker.invalid/"})
    for key in ("VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY", "VAPID_SUBJECT"):
        refused("Set VAPID_PUBLIC_KEY", **{key: "private-marker"})
    refused("Set VAPID_PUBLIC_KEY", VAPID_PUBLIC_KEY="key", VAPID_PRIVATE_KEY="key", VAPID_SUBJECT="")
    for options in [
        dict(STRIPE_SECRET_KEY="", VAPID_SUBJECT="", DISCORD_INTERNAL_API_KEY="", STRIPE_URL="",
             DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL=" \ufeff "),
        dict(DISCORD_INTERNAL_API_KEY="x" * 32, DISCORD_LINK_CODE_SECRET="y" * 32, PUBLIC_WEB_URL="https://example.invalid",
             STRIPE_URL="https://localhost:8443", DISCORD_SUPPORT_TRIAGE_WEBHOOK_URL=" \thttps://example.invalid/notify \ufeff"),
    ]:
        with hosted(PORT=port(), **options) as app:
            app.ready()
    print("outside settings passed")


def settings():
    failed = []
    for key, value in [
        ("JWT_SECRET", None), ("JWT_SECRET", "private-marker"), ("JWT_SECRET", " " * 32),
        ("DATABASE_URL", None), ("DATABASE_URL", "postgres://game:private-marker@db.invalid/r?sslmode=wrong"),
        ("JWT_SECRT", "private-marker"), ("DATABSE_URL", "private-marker"), ("WORKRES", "private-marker"),
        ("PORRT", "private-marker"), ("PORT", "65536"), ("WORKERS", "0"), ("PASSWORD_THREADS", "65"),
        ("PLACES", "0"), ("KEPT_STATEMENTS", "-1"), ("LIVE_OPENINGS", "0"), ("PER_ADDRESS", "0"), ("CONNECTIONS", "7"),
        ("NODE_ENV", "prod"), ("CORS_ORIGINS", "*"), ("TRUST_PROXY", "0"), ("TRUST_PROXY", "9"), ("ACCESS_TOKEN_TTL_MINUTES", "7m"),
        ("HOST", "localhost")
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
    refused("WORKERS needs a whole number, at least 1, at most 256.", WORKERS="257")
    refused("PLACES needs a whole number, at least 1.", PLACES="many")
    assert not failed, failed
    for proxies, first in [("1", ""), ("2", ", 203.0.113.7")]:
        chosen = port()
        with hosted(PORT=chosen, TRUST_PROXY=proxies) as app:
            assert app.port == chosen
            # The first proxy has appended the real address after any untrusted text, the second one that of the first.
            def request(prefix, client):
                forwarded = {"X-Forwarded-For": f"192.0.2.{prefix}, 198.51.100.{client}{first}"}
                return app.ask("GET", "/api/v1/turns", headers=forwarded)[0]
            for i in range(120):
                assert request(i, 1) == 401
            assert request(120, 1) == 429 and request(120, 2) == 401
    print("rejected unsafe settings without disclosing their values")


def unreachable():
    """The first failure tells the host where to look."""
    def without(text, **parts):
        url = urlunsplit(DB._replace(**parts))
        refused("Cannot connect to DATABASE_URL for the schema check. " + text, DATABASE_URL=url)
        checked = command("check", DATABASE_URL=url, ALLOW_INSECURE_DATABASE="1")
        assert checked.returncode == 2 and text in checked.stderr and not checked.stdout, checked
        assert not any(value in checked.stderr for value in (DB.password, "private-marker")), checked

    def at(number):
        return f"{DB.username}:{DB.password}@{DB.hostname}:{number}"

    place = f"{DB.hostname}:{DB.port}"
    without("Nobody answers at its host and port, or nobody knows the name of the host.", netloc=at(port()))
    without("The database refuses this user or password.", netloc=f"{DB.username}:private-marker@{place}")
    without("There is no database of this name.", path="/private-marker")
    without("The database there has no encryption.", query="sslmode=require&sslrootcert=/tmp/stranger.crt")
    with socket.create_server(("127.0.0.1", 0)) as silent:
        without("There was no answer in time.", netloc=at(silent.getsockname()[1]))
    with socket.create_server(("127.0.0.1", 0)) as web, ThreadPoolExecutor(1) as pool:
        def website():
            for _ in ("the server", "the check"):
                with web.accept()[0] as visitor:
                    visitor.recv(1000)
                    visitor.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")
        both = pool.submit(website)
        without("Its host and port answer, but not as PostgreSQL does.", netloc=at(web.getsockname()[1]))
        both.result()
    sql("CREATE ROLE outsider NOLOGIN PASSWORD 'private-marker';")
    try:
        without("The database doesn't let this user in. The role needs LOGIN,", netloc=f"outsider:private-marker@{place}")
    finally:
        sql("DROP ROLE outsider;")
    print("a database that can't be reached is refused with the reason and without a value")


def log_levels():
    for level in ("trace", "debug", "info", "warn", "error", "fatal", "silent"):
        chosen = port()
        env = dict(HOSTED, DATABASE_URL=PLAIN, JWT_SECRET=SECRET, PORT=str(chosen), LOG_LEVEL=level)
        with subprocess.Popen([PROGRAM], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as child:
            try:
                end = time.monotonic() + 15
                while command("health", PORT=str(chosen)).returncode:
                    assert child.poll() is None and time.monotonic() < end, level
                    time.sleep(0.05)
                with closing(http.client.HTTPConnection("127.0.0.1", chosen, timeout=5)) as conn:
                    conn.request("GET", "/api/v1/turns", headers={"Origin": "https://blocked.invalid"})
                    assert conn.getresponse().status == 500
                child.terminate()
                out, err = child.communicate(timeout=30)
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
        info = level in ("trace", "debug", "info")
        assert child.returncode == 0 and ("Listening on" in out) == info, (level, out)
        assert ("Stopping." in err) == ("This server sends no mail." in err) == info, (level, err)
        assert ("door origin 500 INTERNAL_ERROR" in err) == (level not in ("fatal", "silent")), (level, err)
        if level == "silent":
            assert not out and not err, (out, err)
    refused("LOG_LEVEL", LOG_LEVEL="private-marker", PORT=str(port()))
    refused("LOG_LEVEL", LOG_LEVEL="", PORT=str(port()))
    refused("JWT_SECRET", LOG_LEVEL="error", JWT_SECRET=None)


def origins():
    """The door compares whole texts, so a form that no browser sends would shut out everybody."""
    for browser, written in [
        ("https://game.invalid", "https://Game.invalid"), ("https://game.invalid", "HTTPS://game.invalid"),
        ("https://game.invalid", "https://game.invalid:443"), ("http://localhost", "http://localhost:80"),
        ("https://game.invalid:8443", "https://game.invalid:08443"),
    ]:
        assert f" {browser}\n" in refused("CORS_ORIGINS", CORS_ORIGINS="https://other.invalid, " + written), written
    refused("CORS_ORIGINS", CORS_ORIGINS="http://game.invalid")
    allowed = ("https://game.invalid:8443", "http://localhost:3002")
    with hosted(CORS_ORIGINS=", ".join(allowed)) as app:
        for origin in allowed:
            assert app.ask("GET", "/health/live", headers={"Origin": origin})[0] == 200
    print("origins only as browsers send them, public HTTP refused, a local website and another port allowed")


def letters():
    """Every letter leads to APP_URL. The certificate file belongs to nobody, so no letter could leave."""
    mail = dict(RESEND_API_KEY="private-marker", SSL_CERT_FILE="/tmp/stranger.crt")
    for address in (None, "", "https://game.invalid/", "https://game.invalid/play", " https://game.invalid",
                    "http://game.invalid", "https://Game.invalid"):
        assert "slash" in refused("APP_URL", **mail, APP_URL=address), address
    for sender in ("", " "):
        refused("EMAIL_FROM", **mail, APP_URL="https://game.invalid", EMAIL_FROM=sender)
    with hosted(**mail, APP_URL="https://game.invalid"), hosted(APP_URL="https://game.invalid/"):
        pass
    print("a key for letters needs the address of the website and a sender")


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
            return {line.split(' "')[0] for line in run.stdout.splitlines()}

        def only(*expected):
            assert check(expected) == (set(expected) or {"Database check passed."}), expected

        check([])
        # A reward for 5,000 kills can have any bonus of the forge. One player wears it with a blade that has 500 attack.
        sql("""UPDATE player_equipment SET item_id=NULL;
               INSERT INTO item_templates(id,name,item_type,slot,required_level,max_durability,base_stats) VALUES
                   ('gloves','Ratcatcher''s Gloves','armor','gloves',1,200,'{"dodge":3}'),
                   ('blade','Mithril Blade','weapon','main_hand',30,150,
                    '{"attack":500,"rangedPower":500,"magicPower":500,"health":35535}');
               INSERT INTO items(id,template_id,owner_id,rarity) SELECT t.id,t.id,p.id,'epic' FROM item_templates t,
                   (SELECT id FROM players ORDER BY id LIMIT 1) p WHERE t.id IN ('gloves','blade');
               INSERT INTO player_equipment(player_id,slot,item_id) SELECT i.owner_id,t.slot,i.id FROM items i
                   JOIN item_templates t ON t.id=i.template_id WHERE i.id IN ('gloves','blade')
                   ON CONFLICT (player_id,slot) DO UPDATE SET item_id=EXCLUDED.item_id;""")

        def bonus(stats):
            sql(f"UPDATE items SET bonus_stats='{stats}' WHERE id='gloves';")

        for stats, *wrong in (('{"attack":500,"rangedPower":500,"magicPower":500,"health":30000,"critChance":0.05,"critDamage":2.5}',),
                              ('{"attack":501}', "player_equipment.attack"), ('{"health":30001}', "player_equipment.health"),
                              ('{"rangedPower":501}', "player_equipment.rangedPower"),
                              ('{"magicPower":501}', "player_equipment.magicPower"),
                              ('{"attack":1001}', "items.bonus_stats", "player_equipment.attack"),
                              ('{"attack":2.5}', "items.bonus_stats"), ('{"attack":-1}', "items.bonus_stats"),
                              ('{"armor":65536}', "items.bonus_stats"), ('{"attack":"5"}', "items.bonus_stats")):
            bonus(stats)
            only(*wrong)
        # A broken piece comes back with a repair, and whoever puts on a piece of the bag can fight no more either.
        bonus('{"accuracy":1000}')
        sql("""UPDATE items SET current_durability=0,max_durability=200 WHERE id='gloves';
               UPDATE item_templates SET base_stats='{"accuracy":1}' WHERE id='gloves';""")
        only("player_equipment.accuracy")
        sql("""UPDATE player_equipment SET item_id=NULL WHERE item_id IN ('gloves','blade');
               UPDATE item_templates SET base_stats='{"magicPower":1001}' WHERE id='gloves';""")
        only("item_templates.base_stats")
        sql("UPDATE item_templates SET base_stats='{}' WHERE id='gloves';")
        # A later migration of the original moves pieces to other levels.
        for level, *wrong in ((14,), (100,), (0, "item_templates.name/level/slot"), (101, "item_templates.name/level/slot")):
            sql(f"UPDATE item_templates SET required_level={level} WHERE id='blade';")
            only(*wrong)
        sql("DELETE FROM items WHERE id IN ('gloves','blade'); DELETE FROM item_templates WHERE id IN ('gloves','blade');")
        # A world keeps the amounts of its seed. The fights know those of both seeds, and an effect that nobody can drink is none.
        sql("INSERT INTO item_templates(id,name,item_type,required_level,stackable) VALUES('bottle','Stamina Potion','consumable',1,true);")
        for effect, *wrong in (('{"type":"restore_stamina","value":60}',), ('{"type":"restore_stamina","value":100}',),
                               ('{"type":"unknown","value":61}',),
                               ('{"type":"restore_stamina","value":61}', "item_templates.consumable_effect"),
                               ('{"type":"heal_flat","value":50}',), ('{"type":"cleanse_magic_dot"}',),
                               ('{"type":"cleanse_magic_dot","value":0}', "item_templates.consumable_effect"),
                               ('{"type":"buff_defence","value":15}',),
                               ('{"type":"buff_attack","value":0.25,"duration":5}',),
                               ('{"type":"buff_defence","value":20,"duration":5}', "item_templates.consumable_effect"),
                               ('{"type":"heal_percent","value":0.05}', "item_templates.consumable_effect")):
            sql(f"UPDATE item_templates SET consumable_effect='{effect}' WHERE id='bottle';")
            only(*wrong)
        sql("DELETE FROM item_templates WHERE id='bottle';")
        # Unspent points count too, because nobody can spend them any more. So do those of the later original's attributes.
        for attributes, points, *wrong in (('{"vitality":100}', 61, "players.attribute budget"), ('{"vitality":100,"spirit":30,"speed":30}', 0),
                                           ('{"vitality":100,"spirit":61}', 0, "players.attribute budget"),
                                           ('{"speed":2.5}', 0, "players.speed"), ('{"perception":-1}', 0, "players.perception")):
            sql(f"UPDATE players SET attributes='{attributes}',attribute_points={points};")
            only(*wrong)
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


def health():
    with server(PROGRAM) as app:
        assert command("health", PORT=str(app.port)).returncode == 0
    assert command("health", PORT=str(app.port)).returncode != 0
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
            with hosted(url, ALLOW_INSECURE_DATABASE="0") as app:
                assert app.ask("GET", "/health/ready")[0] == 200
                assert sql("SELECT count(*) FROM pg_stat_ssl WHERE ssl AND version='TLSv1.3';")[0][0] != "0"
            # The lab supplies a second CA. A failure to read it would not exercise the handshake.
            stranger = url.replace(str(path / "issuer.crt"), "/tmp/stranger.crt")
            refused("The encryption failed", DATABASE_URL=stranger, ALLOW_INSECURE_DATABASE="0")
            for label in ("other", "expired"):
                certificate(label)
                refused("The encryption failed", DATABASE_URL=url, ALLOW_INSECURE_DATABASE="0")
            print("TLS PostgreSQL verified with channel binding, stranger, other name and expired leaf refused")
        finally:
            sql("""ALTER SYSTEM RESET ssl;
                   ALTER SYSTEM RESET ssl_key_file;
                   ALTER SYSTEM RESET ssl_cert_file;
                   SELECT pg_reload_conf();""")


def hosting(**options):
    return dict(HOSTED, PORT=port(), ONLINE_TRIAL=0) | options


def hosted(url=PLAIN, **options):
    return server(PROGRAM, url, **hosting(**options))


def season_indexes():
    return sql("""SELECT indexname FROM pg_indexes WHERE schemaname='public' AND
        ((tablename='encounter_sites' AND indexname='rattle_encounter_sites_source_log_id' AND indexdef LIKE '%(source_log_id)') OR
         (tablename='player_equipment' AND indexname='rattle_player_equipment_item_id' AND indexdef LIKE '%(item_id)'))""")


@contextmanager
def original():
    """The tables as the original leaves them. The private schema of the other trials comes back at the end."""
    sql("ALTER SCHEMA rattle RENAME TO trial_saved;"
        + "".join(f"DROP INDEX IF EXISTS public.{name};" for name in INDEXES))
    try:
        yield
    finally:
        sql("DROP SCHEMA IF EXISTS rattle CASCADE; ALTER SCHEMA trial_saved RENAME TO rattle;")


@contextmanager
def guest():
    """The address for a role with only the rights of the guide. Somebody else owns the tables of the game."""
    password = "private-marker-" + secrets.token_hex(16)
    sql(f"CREATE ROLE guest LOGIN PASSWORD '{password}';" + RIGHTS)
    try:
        with original():
            yield urlunsplit(DB._replace(netloc=f"guest:{password}@{DB.hostname}:{DB.port}", query="sslmode=disable"))
    finally:
        sql("DROP OWNED BY guest; DROP ROLE guest;")


def build(name):
    sql(f"CREATE INDEX IF NOT EXISTS {name} ON {INDEXES[name]};")


def prebuilt():
    with guest() as url, tempfile.TemporaryFile() as log:
        for name in INDEXES:
            build(name)
        for _ in range(2):
            with hosted(url):
                assert sql("SELECT DISTINCT tableowner FROM pg_tables WHERE schemaname='rattle';") == [["guest"]]
        with newcomer(PROGRAM, "GuestPlayer", SimpleNamespace(url=url), **hosting(log=log)) as (app, who, _, _):
            # Only the rounds of the wheel take a number from a sequence.
            sql(f"UPDATE players SET gold=100 WHERE id='{who}';")
            bet = {"betType": "red", "betValue": "red", "amount": 10}
            status, body, _ = app.ask("POST", "/api/v1/casino/roulette/bet", who, bet)
            assert status == 200, body
            # Every timer of a second runs at least twice.
            time.sleep(2.5)
            sql("DELETE FROM roulette_bets; DELETE FROM roulette_rounds;")
        text = logs(log)
        assert " 42501 " not in text and "private-marker" not in text, text
    print("a role that owns none of the game's tables started twice, registered a player and spun the wheel")


def unbuilt():
    with guest() as url:
        missing = list(INDEXES)
        while missing:
            said = refused("owner", DATABASE_URL=url)
            assert [name for name in INDEXES if name in said] == missing, said
            assert not sql("SELECT 1 FROM pg_namespace WHERE nspname='rattle';")
            build(missing.pop(0))
    print("a start without an index names it and its table's owner, and leaves nothing behind")


def beside():
    """A start doesn't wait for open writes of a process that still plays."""
    with hosted():
        pass
    with closing(Session()) as writer:
        writer.ask("""BEGIN; UPDATE encounter_sites SET name=name; UPDATE player_equipment SET slot=slot;
                      INSERT INTO rattle.receipts DEFAULT VALUES;""")
        start = time.monotonic()
        with hosted() as app:
            elapsed = time.monotonic() - start
            assert app.ask("GET", "/health/ready")[0] == 200
        writer.ask("ROLLBACK;")
    print(f"started after {elapsed:.2f} s beside open writes on both indexed tables and the receipts")


def lifecycle():
    names = rows.tables()
    count = rows.load(names)
    accounts = rows.snapshot(["accounts", "players", "turn_banks"])
    with original():
        # A conflict on the last table must roll back the earlier tables too.
        sql("CREATE SCHEMA rattle; CREATE TYPE rattle.pending_loot AS ENUM ('occupied');")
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
    for case in (settings, outside_settings, stripe_settings, unreachable, log_levels, origins, letters, health, tls, memory, outage, batches,
                 prebuilt, unbuilt, beside, lifecycle, preflight, notice_backlog, triage_queue):
        if len(sys.argv) < 3 or case.__name__ in sys.argv[2:]:
            start = time.monotonic()
            case()
            print(f"ok {case.__name__} ({time.monotonic() - start:.1f} s)", flush=True)
