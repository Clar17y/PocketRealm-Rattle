"""Exercise the private standings client, save guards and timing reader in memory."""
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from email.message import Message
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from secrets import token_hex
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.standings.results import check
    import rank_restart as restart
    import standings_bench as bench
from friend_restart import Client, require
from standings_bench import group as run_group

party = bench.party
SAVE = Path("offline/realm.save")
NAMES = tuple(f"Runner_{i*17 % 64:02}" for i in range(1, 65))
MODES = ("level", "xp", "me", "friends", "peer", "kills")
METRICS = ("ready_ns", "first_login_ns", "elapsed_ns", "peak_kib")


def reply(html, status=200, media="text/html"):
    headers = Message()
    headers["Content-Type"] = media
    return status, headers, html.encode()


def owner(actor, scope, rev):
    client = Client(1, NAMES[actor-1], scope, f"pr_session_{scope[3:-1]}={token_hex(32)}", rev)
    client.csrf = token_hex(32)
    return client


def navigation(client):
    return (f'<a href="{client.base}/friends">Friends</a><a href="{client.base}/leaderboard">Rankings</a>'
            f'<form method="post" action="{client.base}/logout">'
            f'<input type="hidden" name="csrf" value="{client.csrf}">'
            f'<input type="hidden" name="player" value="{client.name}">'
            f'<button>Sign out · {client.name}</button></form>')


def page(client, step):
    count, rank, score = step.summary
    cards = "".join(f'<article data-place="{place}" data-value="{value}">'
                    f'#{place} {name} Level {level} · {value:,}</article>'
                    for place, name, level, value in step.rows)
    return (navigation(client) + 'Party Top 25 View my rank'
            f'<section data-total="{count}" data-rank="{rank}" data-score="{score}">{cards}</section>')


class Offline:
    """Keep the real harness clients, invitation parser, save guards and page checks."""
    def __init__(self, plan, fault=None):
        self.plan, self.fault = plan, fault
        self.clock = self.reads = self.launches = self.gathers = 0
        self.files = {}
        self.private = set()

    def write(self, path, raw):
        inode = self.files.get(path, (0,))[0] + 1
        self.files[path] = (inode, self.clock, raw)

    @contextmanager
    def create(self, path, mode):
        require(path not in self.files and mode == "xb", "exclusive setup")
        with BytesIO() as buffer:
            yield buffer
            self.write(path, buffer.getvalue())

    @contextmanager
    def process(self, app, save, args):
        self.launches += 1
        require(args == ("party",) and save == SAVE, "private party")
        require((self.launches, self.reads, self.gathers) in ((1, 0, 0), (2, 126, 2)), "restart boundary")
        if self.launches == 2:
            self.old = self.clients[27]
            if self.fault == "restart rewrite":
                self.write(save, self.files[save][2])
        if self.launches == 1 or self.fault != "old scope":
            self.scope = f"/w/{token_hex(16)}/"
        self.clients = {}
        self.codes = {name: token_hex(32) for name in NAMES}
        self.port = 12000 + self.launches
        lines = [f"http://127.0.0.1:{self.port}/"]
        lines.extend(f"Invite {n} {code}" for n, code in self.codes.items())
        rotated = {name: token_hex(32) for name in NAMES[26:28]}
        lines.extend(f"Invite {n} {code}" for n, code in rotated.items())
        self.private.update(rotated.values())
        self.private.add(self.scope[3:-1])
        self.clock += 10
        yield SimpleNamespace(pid=1, stdout=iter(lines))
        self.private.update(self.codes.values())
        self.private.update(bench.credentials(self.clients))
        require(not self.denials, "all refusals exercised")

    def join(self, fields):
        actor = 27 + len(self.clients)
        client = owner(actor, self.scope, self.launches if actor == 27 else 2)
        require(fields == dict(code=self.codes[client.name]), "owner invitation")
        if actor == 28 and self.fault == "shared token":
            client.csrf = self.clients[27].csrf
        if self.launches == 2 and actor == 27 and self.fault == "old token":
            client.csrf = self.old.csrf
        self.clients[actor] = client
        if actor == 28:
            self.denials = [None, client.cookie] if self.launches == 1 else [self.old.cookie]
        response = reply(navigation(client) + f"<span>Save {client.rev}</span>")
        response[1]["Set-Cookie"] = f"{client.cookie}; Path={self.scope}; SameSite=Strict; Max-Age=3600; HttpOnly"
        self.clock += 1
        return response

    def gather(self, miner, fields):
        require(self.reads == 120 and fields == miner.fields(1, node=0, turns=60), "exact gather retry")
        self.gathers += 1
        target = party.member(SAVE, miner.name, NAMES)
        if self.gathers == 1:
            if self.fault != "no commit":
                self.write(target, self.files[target][2] if self.fault == "old save" else self.plan[0][1])
            if self.fault == "sibling":
                self.write(SAVE, self.files[SAVE][2])
            return reply(navigation(miner) + "<span>Save 2</span>")
        if self.fault == "stale write":
            self.write(target, self.files[target][2])
        return reply(navigation(miner) + "STALE_FORM", 200 if self.fault == "stale status" else 409)

    def frame(self, port, path, fields=None, *, cookie=None):
        require(port == self.port, "current process")
        if path == "/":
            self.clock += 5
            return reply('<form method="post" action="/join"><input name="code"></form>')
        if path == "/join":
            require(cookie is None, "fresh login")
            return self.join(fields)
        miner = self.clients[27]
        if self.denials:
            require(path == miner.base+"/leaderboard" and cookie == self.denials.pop(0), "foreign session")
            return reply("Forbidden", 403, "text/plain")
        if path == miner.base+"/leaderboard/character_xp/party/bad":
            require(cookie == miner.cookie and not self.reads, "bad route")
            return reply(navigation(miner) + "NOT_FOUND", 404)
        if path == miner.base+"/play/gather":
            require(cookie == miner.cookie, "gather owner")
            return self.gather(miner, fields)
        if self.reads == 132:
            require(path == miner.base+"/leaderboard" and cookie == miner.cookie and
                    self.files[party.member(SAVE, NAMES[39], NAMES)][2] == b"invalid", "damaged peer")
            self.reads += 1
            return reply("Unavailable", 200 if self.fault == "accepted corruption" else 503, "text/plain")

        cycle, slot = divmod(self.reads, 6)
        recovery, cycles, _ = self.plan
        step = cycles[cycle][slot] if cycle < 20 else recovery[2][slot]
        client = self.clients[step.actor]
        require(path == client.base+step.path and cookie == client.cookie and fields is None, "ordered owner read")
        if self.fault == "read write":
            self.write(SAVE, self.files[SAVE][2])
        if self.fault == "old rank" and self.launches == 2:
            step = cycles[0][slot]
        self.reads += 1
        if self.fault != "zero time":
            self.clock += self.reads
        return reply(page(client, step))

    def run(self, number=1):
        directory = SimpleNamespace(st_mode=0o755 if self.fault == "directory" else 0o700)
        peak = "VmHWM: 0 kB" if self.fault == "peak" else "VmHWM: 321 kB"
        with (patch.object(party, "fixture", return_value=nullcontext(SAVE)),
              patch.object(Path, "stat", return_value=directory), patch.object(Path, "iterdir", return_value=()),
              patch.object(Path, "open", lambda p, mode: self.create(p, mode)),
              patch.object(Path, "chmod", lambda p, mode: require(mode == 0o600, "private file")),
              patch.object(Path, "read_text", return_value=peak),
              patch.object(Path, "write_bytes", lambda p, b: self.write(p, b)),
              patch.object(party, "snapshot", lambda save: dict(self.files)),
              patch.object(party, "process", self.process), patch.object(party, "line", next),
              patch.object(party, "frame", self.frame), patch.object(bench, "perf_counter_ns", lambda: self.clock)):
            group = run_group("game", "assets", number, *self.plan)
        require((self.reads, self.launches) == (133, 2), "complete workload")
        raw = json.dumps(group)
        require(all(value not in raw for value in self.private), "private group data")
        return group


class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline workload")))
        cls.plan = bench.schedule()

    def test_schedule(self):
        (initial, mined, after), cycles, summary = self.plan
        self.assertEqual((bench.GROUPS, bench.WARMUPS, bench.CYCLES, len(cycles)), (8, 4, 20, 20))
        self.assertEqual((tuple(bench.MODES), tuple(bench.METRICS)), (MODES, METRICS))
        self.assertEqual(bench.NAMES, NAMES)
        self.assertTrue(all(steps == cycles[0] for steps in cycles))
        self.assertEqual(summary, dict(
            counts=dict(players=64, clients=2, cycle_reads=120, recovery_reads=12, gathers=1,
                        stale=1, restarts=1, corruptions=1),
            world_sha256="722ae11f99c81305506632b03c2362fcdf7fd47d1b74e02241cc9e5e8cbe00da",
            initial_sha256="91d9abe1d9551f9fbe5fa2377b0d0f76d6a17bb1f9bfe0aaedad53bcb3e734d7",
            members_sha256="e83c9c59c9317f2841c432528516265c87834df30317ccd2dca6088e089d0750",
            schedule_sha256="fb57374d586299e7115d7695806ffb50680e579b29c8395b235b0679858277b9"))

        # Compare every card with the restart fixture's independent social filter and window.
        edges = ((1, 27, 28, 2), (3, 40, 27, 2), (5, 27, 4, 2), (7, 28, 64, 2),
                 (9, 62, 27, 1), (10, 27, 64, 3), (11, 63, 27, 3))
        self.assertEqual(bench.WORLD, party.world(11, *edges, names=NAMES))
        points = [0]*27 + [1]*3 + [2]*2 + list(range(80, 1500, 200))*4
        self.assertEqual([int(party.player(raw)[1].split()[23]) for raw in initial], points)
        self.assertEqual(mined, restart.starter_path(initial[26])[0])
        for steps, xp, rank in ((cycles[0], 0, 36), (after, 3, 31)):
            points[26] = xp
            players = [restart.Profile(name, score) for name, score in zip(NAMES, points)]
            self.assertEqual(tuple(step.mode for step in steps), MODES)
            requests = [(27, 0, "party", "top"), (27, 1, "party", "top"), (27, 1, "party", "me"),
                        (27, 1, "friends", "top"), (28, 1, "friends", "me"), (27, 17, "party", "me")]
            for step, request in zip(steps, requests):
                view = restart.forecast(players, edges, *request)
                path = "/leaderboard" if step.mode == "level" else view.path()
                self.assertEqual((step.actor, step.path), (view.actor, path))
                self.assertEqual(step.summary, (view.total, view.rank, view.score))
                self.assertEqual(step.rows, tuple((r.place, r.name, r.level, r.score) for r in view.rows))
            self.assertEqual(steps[1].summary, (62, rank, xp))
            self.assertEqual(steps[1].rows[-1], (25, NAMES[41], 3, 280))
            self.assertIn((26, NAMES[33], 3, 280), steps[2].rows)
            self.assertEqual(steps[2].rows[12], (rank, NAMES[26], 1, xp))

    def test_request_faults(self):
        faults = {"shared token": "separate credentials", "old token": "fresh restart", "old scope": "fresh restart",
                  "no commit": "atomic replacement", "old save": "atomic replacement",
                  "sibling": "unrelated or refused write",
                  "read write": "read changed saves", "restart rewrite": "read changed saves",
                  "stale write": "stale write", "stale status": "HTTP status", "accepted corruption": "HTTP status",
                  "old rank": "viewer rank or count", "directory": "private directory",
                  "zero time": "request time", "peak": "server peak memory"}
        for fault, reason in faults.items():
            with self.subTest(fault=fault), self.assertRaisesRegex(AssertionError, reason):
                Offline(self.plan, fault).run()

    def test_page_controls_and_authorization(self):
        step = self.plan[1][0][1]

        def digest(client, html, header=None):
            response = reply(html)
            if header:
                response[1][header] = token_hex(32)
            history = sha256()
            bench.verify(step, client, response, history)
            return history.digest()

        a, b = (owner(27, f"/w/{token_hex(16)}/", 1) for _ in range(2))
        html = page(a, step)
        baseline = digest(a, html)
        self.assertEqual(baseline, digest(b, page(b, step)))
        self.assertNotEqual(baseline, digest(a, html + "<p>Change</p>"))
        for header in ("Set-Cookie", "X-Extra"):
            with self.assertRaises(AssertionError):
                digest(a, html, header)
        for leak in (a.csrf, b.csrf, a.cookie, b.cookie, a.base, b.base, token_hex(32), NAMES[62], NAMES[63]):
            with self.assertRaises(AssertionError) as failure:
                digest(a, html + leak)
            self.assertTrue(leak not in str(failure.exception))
        for old, new in ((a.csrf, b.csrf), (a.base, b.base), ("View my rank", ""), ("Top 25", "Top 24"),
                         ('data-total="62"', 'data-total="64"'), ('data-rank="36"', 'data-rank="0"'),
                         ('data-score="0"', 'data-score="3"'), ('data-place="2"', 'data-place="1"'),
                         ('data-value="1480"', 'data-value="1481"'), ("1,480", "1,481"),
                         ("Level 5", "Level 4"), (NAMES[41], NAMES[33])):
            self.assertTrue(old in html)
            with self.assertRaises(AssertionError):
                digest(a, html.replace(old, new, 1))
        for text, media in (("data-total", "text/html"), (NAMES[28], "text/plain"), (a.cookie, "text/plain")):
            with self.assertRaises(AssertionError):
                bench.refused(reply(text, 403, media), 403, sha256())

    def test_transport(self):
        def simulate(binary, assets, number, *plan):
            return Offline(plan).run(number)

        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=simulate)):
            run = bench.measure(None, None)
        groups = run["processes"]
        samples, identity = check.validate(run)
        self.assertEqual(identity, ("a"*64, groups[0]["responses_sha256"]))
        counts = dict.fromkeys(MODES, 128) | dict.fromkeys(METRICS, 8)
        self.assertEqual({k: len(v) for k, v in samples.items()}, counts)
        rows = [dict(cycle=i, **dict(zip(MODES, range(6*i-5, 6*i+1)))) for i in range(5, 21)]
        for number, group in enumerate(groups, 1):
            self.assertTrue(group == dict(self.plan[2], process=number, ready_ns=10, first_login_ns=15,
                                          elapsed_ns=15+2+sum(range(1, 121)), peak_kib=321,
                                          samples_ns=rows, responses_sha256=identity[1]))
        raw = json.dumps(run)
        self.assertFalse(any(v in raw for v in (*NAMES, "/w/", "csrf", "pr_session_", "Invite ", "<")))
        with (patch.object(bench, "checked_binary", side_effect=["a"*64, "b"*64]),
              patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "executable")):
            bench.measure(None, None)
        groups[-1]["responses_sha256"] = "c"*64
        with (patch.object(bench, "checked_binary", return_value="a"*64),
              patch.object(bench, "group", side_effect=groups), self.assertRaisesRegex(AssertionError, "histories")):
            bench.measure(None, None)

    def recording(self):
        group = Offline(self.plan).run()
        groups = [dict(deepcopy(group), process=i) for i in range(1, 9)]
        return dict(binary_sha256="a"*64, warmups=4, processes=groups)

    def test_timing_mutations(self):
        run = self.recording()
        groups = run["processes"]
        group = groups[-1]
        row = group["samples_ns"][0]

        def reject(target, **changes):
            for key, value in changes.items():
                with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    check.validate(run)

        reject(run, warmups=3, processes=groups[:-1], binary_sha256="bad")
        reject(group["counts"], **{k: v+1 for k, v in group["counts"].items()})
        reject(group, process=7, ready_ns=15, first_login_ns=True, elapsed_ns=20, peak_kib=0,
               samples_ns=group["samples_ns"][1:], world_sha256="b"*64, initial_sha256="b"*64,
               members_sha256="b"*64, schedule_sha256="b"*64, responses_sha256="b"*64)
        reject(row, cycle=4, level=True, xp=0, me=-1, friends=2**63, peer=1.0, kills="1")
        with patch.dict(row, reversed(row.items()), clear=True), self.assertRaisesRegex(ValueError, "request order"):
            check.validate(run)
        for target in (run, group, row, group["counts"]):
            secret = token_hex(32)
            with patch.dict(target, csrf=secret), self.assertRaises(ValueError) as failure:
                check.validate(run)
            self.assertTrue(secret not in str(failure.exception))

    def test_repeat(self):
        first = self.recording()
        repeat = deepcopy(first)
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            check.table(first, repeat)
        repeat["processes"][0]["samples_ns"][0]["me"] += 1
        lines = check.table(first, repeat)
        self.assertEqual(len(lines), 2+len(MODES)+len(METRICS))
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)
        for process in repeat["processes"]:
            process["responses_sha256"] = "d"*64
        with self.assertRaisesRegex(ValueError, "responses on repeat"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
