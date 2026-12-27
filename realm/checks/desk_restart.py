"""Check idle solo copies and the host's stopped-game commands in disposable folders."""
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from compare import canonical
from season_restart import Story, entries, root, NOW, require


def idle(app):
    with TemporaryDirectory() as folder:
        with subprocess.Popen([*app[:1], folder, app[1], "0", str(NOW)], cwd=folder, env={},
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL) as proc:
            try:
                require(proc.stdout.readline().startswith(b"http://127.0.0.1:"), "solo started")
                saved = Path(folder) / "realm.save"
                copy = saved.parent / "copies" / "2023-11-14" / saved.name
                for _ in range(50):
                    if copy.exists():
                        break
                    time.sleep(0.1)
                require(copy.is_file() and copy.read_bytes() == saved.read_bytes(), "solo copy without any request")
                require(proc.poll() is None, "solo still running")
                return len(list(copy.parent.parent.iterdir()))
            finally:
                proc.kill()


def support(app):
    """Two branches of the same early save can both issue SUP-1."""
    import json
    from operations_restart import A, B, Host, Page, RESUME, camp, expect, guard, party

    def send(client, title, fields=None):
        if not fields:
            fields = Page(expect(client.request("/reports"), 200).decode()).form(client.base + "/play/report-send")
        expect(client.request("/play/report-send", fields | dict(title=title, description="The page did not load")), 200)
        return fields

    start = camp()
    with root(start) as save, party.server(app, save, RESUME) as live:
        a = live.login(A, 100)
        first = send(a, "First issue")
        send(a, "Other issue")
        send(a, "First issue", first)
        host = Host(live)
        lines = expect(host.request("/export/open"), 200).decode().splitlines()
        require(len(lines) == 2, "one ticket for a replay after another report")
        old = json.loads(lines[0])
        decision = json.dumps(dict(id=old["id"], reference=old["reference"], status="closed"))

    with root(start) as save:
        with party.server(app, save, RESUME) as live:
            send(live.login(B, 100), "New ticket")
            host = Host(live)
            with guard(save):
                host.page(reply=host.send("/decisions", "decisions", list=decision), status=400)
        with party.server(app, save, RESUME) as live:
            host = Host(live)
            restored = json.loads(expect(host.request("/export/open"), 200))
            require(restored["id"] == old["id"] and restored["reference"] != old["reference"], "reuse number only")
    return len(lines) + 1


def rotation(app):
    """Restart with a published eighth date and a still outstanding prune."""
    import shutil
    from operations_restart import camp, Host, RESUME
    import friend_restart as party

    with root(camp()) as save:
        with party.server(app, save, RESUME) as live:
            Host(live)
        copies = save.parent / "copies"
        latest = copies / "2023-11-14"
        before = (latest / "realm.save").read_bytes()
        for day in range(7, 14):
            shutil.copytree(latest, copies / f"2023-11-{day:02d}")
        for _ in range(2):
            with party.server(app, save, RESUME) as live:
                Host(live)
            dates = len(list(copies.iterdir()))
            require(dates == 7 and not (copies / "2023-11-07").exists(), "retry rotation")
            require((latest / "realm.save").read_bytes() == before, "keep the original copy")
    return dates


def confirm(app):
    with root(Story(app).state) as save:
        def step(*words, answer=b""):
            done = subprocess.run([app[0], save.parent, "--season", str(NOW), *words], input=answer,
                                  cwd=save.parent, env={}, capture_output=True, timeout=30)
            require(done.returncode == 0, "valid season command")
            return done.stdout.decode(), done.stderr.decode()

        step("create", "Winter", "2023-11-14", "2023-12-14")
        step("prepare", "1")
        failures = []
        asked = 0
        for action in ("activate", "end", "evaluate", "merge"):
            for answer in (b"", b"no\n", b"yes\n"):
                before = entries(save)
                _, prompt = step(action, "1", answer=answer)
                asked += 1
                ok = answer == b"yes\n"
                if ("Winter" not in prompt or "1" not in prompt or action not in prompt.lower()
                        or (action == "merge" and "permanent realm" not in prompt)
                        or (entries(save) != before) != ok):
                    failures.append(action)
                if entries(save) != before:
                    break
        require(not failures, "confirmation failed for " + ", ".join(failures))
    return asked


if __name__ == "__main__":
    game = tuple(Path(p).resolve() for p in sys.argv[1:3])
    failed, counts = [], {}
    for test in (idle, rotation, confirm, support):
        try:
            counts[test.__name__] = test(game)
        except Exception as error:
            failed.append(test.__name__)
            print(test.__name__, "failed", type(error).__name__, str(error) if isinstance(error, AssertionError) else "")
    require(not failed, "failed checks " + ", ".join(failed))
    print(canonical(counts))
