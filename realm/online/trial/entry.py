"""Account writes with a lost COMMIT reply and competing password resets in the disposable database."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import sys

from check import Proxy, listen, newcomer, receipts, reset_owner, server, signed_in, soon, sql
from rounds import refuse_insert


def registration(program, cut, refused=False):
    proxy = Proxy()
    saved = receipts()
    proxy.plan = cut
    with newcomer(program, "FirstOwner", proxy) as (s, who, refresh, credentials):
        assert proxy.plan is None and proxy.probes > 0
        assert receipts() == saved + 1
        account = f"(SELECT account_id FROM players WHERE id = '{who}')"
        assert sql(f"""SELECT count(*) FROM players WHERE account_id = {account};
                       SELECT count(*) FROM turn_banks WHERE player_id = '{who}';
                       SELECT count(*) FROM email_verification_tokens WHERE account_id = {account};
                       SELECT count(*) FROM items WHERE owner_id = '{who}';""") == [
                           ["1"], ["1"], ["0" if refused else "1"], ["1"]]
        expected = hashlib.sha256(refresh["refreshToken"].encode()).hexdigest()
        assert sql(f"SELECT token_hash FROM refresh_tokens WHERE account_id = {account};") == [[expected]]
        assert s.ask("POST", "/api/v1/auth/register", body=credentials)[0] == 409
        assert receipts() == saved + 1
        assert s.ask("POST", "/api/v1/auth/refresh", body=refresh)[0] == 200
    print(f"ok registration with connection lost {cut} COMMIT, verification refused={refused}")


def expiry(program):
    """Expiry precedes the minute between spawn checks, even when a refresh follows a login."""
    with newcomer(program, "EventOwner") as (s, who, refresh, credentials):
        sid = signed_in(s, who)
        for name, body in [("login", credentials), ("refresh", refresh)]:
            sql(f"""INSERT INTO world_events(id, type, title, description, effect_type, effect_value, started_at, expires_at)
                    VALUES ('{name}', 'mob', '{name}', 'Trial', 'damage_up', 0.1,
                            now() - interval '2 minutes', now() - interval '1 minute');""")
            if name == "login":
                assert s.ask("POST", "/api/v1/auth/refresh", body={"refreshToken": s.tokens[who]})[0] == 401
                assert sql("SELECT status FROM world_events WHERE id = 'login';") == [["active"]]
            assert s.ask("POST", "/api/v1/auth/" + name, body=body)[0] == 200
            message = f"Event ended: {name} in the world"
            heard = listen(s, sid, lambda packets: message in packets)
            assert "chat:message" in heard and heard.count(message) == 1
            assert sql(f"SELECT status FROM world_events WHERE id = '{name}';") == [["expired"]]
        assert sql("""SELECT message FROM chat_messages WHERE channel_id = 'world' AND message LIKE 'Event ended:%'
                      ORDER BY message;""") == [["Event ended: login in the world"], ["Event ended: refresh in the world"]]
    print("ok login and immediate refresh each expire and announce one event")


def absent(program):
    """A session can outlive its account. Joining a season still looks for the season first, and switching for the hero."""
    with newcomer(program, "AbsentOwner") as (s, who, _, _):
        sql(f"DELETE FROM accounts WHERE id = (SELECT account_id FROM players WHERE id = '{who}');")

        def check(path, body, *expected):
            status, answer, _ = s.ask("POST", "/api/v1/auth/" + path, who, body)
            assert (status, answer["error"]["message"]) == expected, (path, status, answer)

        check("switch-player", {"playerId": who}, 404, "Character not found")
        check("join-season", {"username": "SeasonOwner"}, 400, "No active season")
        sql("""INSERT INTO seasons(id, name, status, starts_at, ends_at)
               VALUES ('absent', 'Absent', 'active', now(), now() + interval '1 day');
               UPDATE zones SET season_id = 'absent' WHERE id = 'home';""")
        try:
            # Nobody can own the new hero.
            check("join-season", {"username": "SeasonOwner"}, 500, "Internal server error")
            assert sql("SELECT count(*) FROM players WHERE username = 'SeasonOwner';") == [["0"]]
        finally:
            sql("UPDATE zones SET season_id = NULL WHERE id = 'home'; DELETE FROM seasons WHERE id = 'absent';")
    print("ok a session without its account finds the season and no hero")


def reset(program):
    with reset_owner(program, "ResetOwner") as (first, who, refresh, credentials), server(program) as second:
        account = f"(SELECT account_id FROM players WHERE id = '{who}')"
        sql(f"UPDATE accounts SET email_verified = true WHERE id = {account};")
        email = {"email": credentials["email"]}
        assert first.ask("POST", "/api/v1/auth/forgot-password", body=email)[0] == 200
        soon(f"SELECT count(*) FROM password_reset_tokens WHERE account_id = {account};", [["1"]])
        # Stand in for the link in mail delivery, keeping the expiry and account from the server.
        sql(f"""UPDATE password_reset_tokens SET token_hash = encode(sha256('trial-link'::bytea), 'hex')
                WHERE account_id = {account};""")
        second.tokens[who] = first.tokens[who]
        devices = [(s, signed_in(s, who)) for s in (first, second)]
        bodies = [{"token": "trial-link", "password": f"Changed-Account-{i}"} for i in range(2)]
        path = "/api/v1/auth/reset-password"
        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(s.ask, "POST", path, body=body) for (s, _), body in zip(devices, bodies)]
            statuses = [job.result()[0] for job in jobs]
        assert sorted(statuses) == [200, 400], statuses
        winner = statuses.index(200)
        owner, sid = devices[winner]
        # Each process can revoke only the devices it owns.
        last = listen(owner, sid, lambda packets: "session:revoked" in packets)
        assert '"password_reset"' in last and "\x1e41" in last
        assert sql(f"""SELECT used_at IS NOT NULL FROM password_reset_tokens WHERE account_id = {account};
                       SELECT count(*) FROM refresh_tokens WHERE account_id = {account};""") == [["t"], ["0"]]
        assert first.ask("POST", path, body=bodies[winner])[0] == 400
        assert second.ask("POST", "/api/v1/auth/refresh", body=refresh)[0] == 401
        for i, body in enumerate(bodies):
            login = {**email, "password": body["password"]}
            assert first.ask("POST", "/api/v1/auth/login", body=login)[0] == (200 if i == winner else 401)
    print("ok one reset, one new password, old sessions revoked on the winning server")


def refused_letter(program):
    with refuse_insert("email_verification_tokens"):
        registration(program, "after", refused=True)


if __name__ == "__main__":
    if sql("SELECT current_database();") != [["pocketrealm_parity"]]:
        raise ValueError("expected the disposable database")
    program = sys.argv[1]
    registration(program, "before")
    registration(program, "after")
    refused_letter(program)
    reset(program)
    expiry(program)
    absent(program)
