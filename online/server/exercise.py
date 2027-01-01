"""Inside one fresh PostgreSQL box, next to the trial scripts."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time
from unittest.mock import patch


def prepare():
    url = os.environ["DATABASE_URL"]
    os.environ["PSQL"] = shlex.join(["sh", str(Path("psql").resolve())])

    def sql(statement, database=url):
        return subprocess.run(["sh", "./psql", "-X", "-qAt", "-v", "ON_ERROR_STOP=1", "-d", database],
                              input=statement, capture_output=True)

    for _ in range(60):
        if sql(b"SELECT 1;").returncode == 0:
            break
        time.sleep(1)
    if sql(b"CREATE DATABASE pocketrealm_parity;").returncode:
        raise SystemExit("cannot create disposable database")
    url = url.replace("/postgres?", "/pocketrealm_parity?")
    os.environ["DATABASE_URL"] = url
    for file in ("schema.sql", "validate.sql", "receipts.sql", "players.sql"):
        if sql(Path(file).read_bytes(), url).returncode:
            raise SystemExit(f"cannot apply {file}")
    if sql(b"VACUUM ANALYZE;", url).returncode:
        raise SystemExit("cannot vacuum fixture")


def order():
    # Merge the lock and the later read into one statement. It keeps the old snapshot.
    import check
    check.order(None)
    send = check.Session.send
    who = check.player(81)
    separate = (f"SELECT 1 FROM players WHERE id = '{who}' FOR NO KEY UPDATE; "
                f"SELECT current_turns FROM turn_banks WHERE player_id = '{who}';")
    together = ("SELECT t.current_turns FROM players p JOIN turn_banks t ON t.player_id=p.id "
                f"WHERE p.id='{who}' FOR NO KEY UPDATE OF p;")

    def stale(session, text):
        send(session, text.replace(separate, together))

    with patch.object(check.Session, "send", stale):
        try:
            check.order(None)
        except AssertionError as error:
            if error.args != (["9", "9"],):
                raise
        else:
            raise ValueError("stale read was not detected")
    print("stale detected by order")


def settlement(fault):
    import settle
    os.chdir("settlement")
    os.environ["TRIAL_FAULT"] = "" if fault == "clean" else fault
    if fault == "clean":
        settle.rise()
        settle.moved()
        print("settlement clean")
        return
    trial, failure = {
        "twice": (settle.rise, [5, 41, 250, 7]),
        "reverse": (settle.rise, [["guild_level_up", "Guild reached level 5", None], settle.done("kill_count", "Mob Slayer")]),
        "other_guild": (settle.moved, [1, 5, 0, 0])}[fault]
    try:
        trial()
    except AssertionError as error:
        if error.args != (failure,):
            raise
    else:
        raise ValueError(f"settle.py missed {fault}")
    print(f"settlement {fault} detected")


def letter():
    import mail
    from outside import certified
    with certified() as path:
        # An account gets its days of Champion once. A later letter must not promise them again.
        mail.sql("UPDATE accounts SET premium_trial_claimed = true WHERE id = 'account-25'")
        for fault in ("", "second_reward"):
            os.environ["TRIAL_FAULT"] = fault
            with mail.service(path) as (box, settings), mail.server("./bin/faulty", **settings) as server:
                assert mail.resend(server, 25) == 200
                mail.eventually(lambda: len(box.letters) == 1)
                assert ("3 days of Champion" in box.letters[0]["text"]) == bool(fault)
        print("second_reward detected by a used reward", flush=True)
        # A deferred constraint fails only at COMMIT. No link for that write may leave the process.
        mail.sql("""CREATE FUNCTION rattle.reject_mail() RETURNS trigger LANGUAGE plpgsql AS $$
                      BEGIN RAISE EXCEPTION 'refuse'; END $$;
                    CREATE CONSTRAINT TRIGGER reject_mail AFTER INSERT ON email_verification_tokens
                      DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION rattle.reject_mail()""")
        for fault in ("", "letter"):
            os.environ["TRIAL_FAULT"] = fault
            with mail.service(path) as (box, settings), mail.server("./bin/faulty", **settings) as server:
                assert mail.resend(server, 24) >= 500
                assert mail.sql("SELECT count(*) FROM email_verification_tokens WHERE account_id='account-24'") == [["0"]]
                if fault:
                    mail.eventually(lambda: len(box.letters) == 1)
                else:
                    time.sleep(1)
                assert len(box.letters) == int(bool(fault))
    print("letter detected by deferred refusal")


if __name__ == "__main__":
    prepare()
    if sys.argv[1:] == ["order"]:
        order()
    elif sys.argv[1] == "settlement":
        settlement(sys.argv[2])
    elif sys.argv[1:] == ["letter"]:
        letter()
    else:
        os.execv(sys.executable, [sys.executable, "-B", *sys.argv[1:]])
