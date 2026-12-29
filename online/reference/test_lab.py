"""Exercise the launcher with no daemon, game checkout or network."""
from collections import Counter
import contextlib
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

from online import sandbox
from online.reference import lab, timings


RUNNING = "true 0 false"


class LabTests(unittest.TestCase):
    def setUp(self):
        def patch(obj, name, **kwargs):
            return self.enterContext(mock.patch.object(obj, name, **kwargs))

        patch(lab, "local_docker", return_value=("docker",))
        self.cli = patch(sandbox, "_run")
        self.run = patch(lab, "_run", side_effect=lambda *cmd, **kw: cmd[-1] if "{{.Id}}" in cmd else RUNNING)
        self.process = patch(subprocess, "run")
        self.compile = patch(subprocess, "check_output", side_effect=lambda cmd, **kw: (
            lab.tar({"packages/a.ts": b"a", "packages/.env": b"secret"}) if cmd[0] == "git" else b"\x7fELFclock"))
        self.client = patch(subprocess, "Popen").return_value.__enter__.return_value
        self.client.wait.return_value = 0
        patch(lab.schema, "bootstrap", return_value=b"schema")
        patch(lab.schema, "validation", return_value=b"check")
        patch(lab.Services, "wait")
        patch(lab.Services, "cache", return_value=lab.SECONDS)
        self.sql = patch(lab.Services, "sql", return_value=lab.SECONDS)
        self.ids = [str(n) * 64 for n in range(1, 6)]
        ids = iter(self.ids)
        self.cli.side_effect = lambda _, cmd, *args, **kw: next(ids) if cmd == "create" else ""
        self.stderr = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        program = Path(self.enterContext(tempfile.TemporaryDirectory())) / "candidate"
        program.write_bytes(b"\x7fELF\x02\x01\x01" + bytes(9) + b"\x03\0\x3e\0")
        self.native = ["--server", str(program)]
        self.sha256 = hashlib.sha256(program.read_bytes()).hexdigest()

    def removed(self):
        return [c.args[-1] for c in self.cli.call_args_list if c.args[1] == "rm"]

    def test_tickets_records_only_the_cli_comparison(self):
        self.process.return_value.returncode = 0
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(lab, "environment", return_value={}):
            self.assertEqual(lab.main(["record", "tickets", "--output", folder]), 0, self.stderr.getvalue())
            calls = [call.args[0] for call in self.process.call_args_list]
            self.assertEqual(calls[0][-2:], ["reference/tickets.mjs", "record"])
            self.assertEqual(len(calls), 2)
            self.assertTrue(calls[1][-2].endswith("/recordings/tickets.cli.gz"))

    def test_tickets_runs_the_script_without_a_server(self):
        self.process.return_value.returncode = 0
        self.assertEqual(lab.main(["replay", "tickets", *self.native]), 0, self.stderr.getvalue())
        run = self.process.call_args.args[0]
        self.assertIn("REFERENCE_NATIVE=1", run)
        self.assertEqual(run[-2:], ["reference/tickets.mjs", "replay"])
        self.client.wait.assert_not_called()
        data = [call.kwargs["data"] for call in self.run.call_args_list if "data" in call.kwargs][-1]
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            self.assertEqual(archive.getnames(), ["apps/api/scripts/export-support-tickets.ts", "reference/online"])
            self.assertEqual(archive.getmember("reference/online").mode, 0o755)

    def test_native_replay(self):
        args = ["replay", "journey", *self.native, "--server-env", "A=b=c", "--server-env", "B=two",
                "--server-arg=--first", "--server-arg", "second value"]
        self.assertEqual(lab.main(args), 0, self.stderr.getvalue())
        self.assertEqual(self.removed(), [self.ids[0], *self.ids[:0:-1]])
        calls = self.cli.call_args_list
        create = [c.args for c in calls if c.args[1] == "create"][-1]
        self.assertEqual(create[-3:], (lab.COMPILER, "--first", "second value"))
        self.assertIn("container:" + self.ids[1], create)
        self.assertIn("--pull=never", create)
        self.assertIn("65534:65534", create)
        self.assertFalse(set(create) & {"--mount", "-v", "--publish", "-p"})
        for var in [*lab.env_args(lab.SERVER_ENV), "A=b=c", "B=two"]:
            self.assertIn(var, create)
        copy = next(c for c in calls if c.args[1] == "cp")
        with tarfile.open(fileobj=io.BytesIO(copy.kwargs["data"])) as archive:
            self.assertEqual(archive.getnames(), ["candidate", "time.so"])
            self.assertEqual(archive.getmember("candidate").mode, 0o755)
        run = subprocess.Popen.call_args.args[0]
        self.assertIn("REFERENCE_NATIVE=1", run)
        self.assertEqual(run[-2:], ["replay", "journey"])
        self.sql.assert_any_call(b"schema", timeout=120)
        self.sql.assert_any_call(b"check", timeout=60)

    def bench(self, *args, lines=b"original\nuse\nstop\ncandidate\nuse\nstop\n", filesystem="tmpfs", states=(),
              unreadable=(), sources="", base=("a", "b"), command=("bench", "--live", "10")):
        """Run the launcher for a client that prints these lines, and list what happens in the meantime.

        `states` are those of the servers whenever the launcher looks, and afterwards they all run.
        """
        self.steps, self.created = [], []

        @contextlib.contextmanager
        def counters(_, targets):
            def use():
                if targets["server"] in unreadable:
                    raise sandbox.CommandError("no counters")
                return targets
            yield use

        self.enterContext(mock.patch.object(lab, "counters", counters))
        ids, states = iter(str(n) * 64 for n in range(1, 10)), iter(states)

        def containers(_, command, *args, **kw):
            if command == "create":
                self.created.append(args)
                self.steps.append(next(arg for arg in args if arg in {
                    lab.COMPILER, lab.PG_IMAGE, lab.REDIS_IMAGE, lab.IMAGE, lab.HOSTED, "local"}))
                return next(ids)
            if command == "rm":
                self.steps.append("removed")

        def run(*cmd, data=b"", **kw):
            if "psql" in cmd:
                self.steps += data.decode().splitlines()
            if "df" in cmd:
                return f"Filesystem Type Size Used Free Use% Mounted\n/dev/disk {filesystem} 9 1 8 1% /data"
            if "sha256sum" in cmd[-1]:
                self.sums = data.decode()
                if isinstance(sources, Exception):
                    raise sources
                return f"packages/b.ts: OK\n{sources}\nother" if sources else "packages/a.ts: OK\nsame"
            if "{{.Id}}" in cmd:
                return cmd[-1]
            if "{{json .RootFS.Layers}}" in cmd:
                return json.dumps(base if cmd[-1] == lab.COMPILER else ["a", "b", "c"])
            return "sha256:image" if "{{.Image}}" in cmd else next(states, RUNNING) if "inspect" in cmd else ""

        self.cli.side_effect, self.run.side_effect = containers, run
        self.sql.side_effect = lambda sql, **kw: '{"fsync": "on"}' if b"pg_settings" in sql else lab.SECONDS
        self.client.stdout = io.BytesIO(b"plan\n" + lines)
        self.client.stdin.write.side_effect = lambda data: self.steps.append(json.loads(data))
        self.client.poll.return_value = None
        self.client.kill.reset_mock()
        with tempfile.TemporaryDirectory() as folder:
            return lab.main([*args, "--output", folder, *command])

    def test_servers_take_turns_on_copies_of_the_data(self):
        self.assertEqual(self.bench(*self.native, "--server-image", "local", "--server-env", "WORKERS=2",
                                    "--original-env", "A=b", "--storage", "disk", filesystem="ext4"), 0,
                         self.stderr.getvalue())
        fresh = ["DROP DATABASE pocketrealm_parity WITH (FORCE);",
                 "CREATE DATABASE pocketrealm_parity TEMPLATE pocketrealm_parity_fixture;", "CHECKPOINT;"]
        storage = {"kind": "disk", "filesystem": "ext4", "fsync": "on"}
        images = dict.fromkeys([lab.PG_IMAGE, lab.REDIS_IMAGE, lab.IMAGE], "sha256:image")
        first = {"commit": lab.schema.PINNED_COMMIT, "image": {lab.HOSTED: lab.HOSTED},
                 "settings": {"NODE_ENV": "production", "LOG_LEVEL": "error", "DATABASE_URL": lab.DATABASE + lab.POOL, "A": "b"}}
        second = {"program": "candidate", "sha256": self.sha256, "image": {"local": "local"},
                  "settings": {"WORKERS": "2"}, "arguments": []}
        plan = {"servers": {"original": first, "candidate": second}, "storage": storage,
                "lab": {"sha256": lab.digest(), "machine": {}, "images": images}}
        begin = "CREATE DATABASE pocketrealm_parity_fixture TEMPLATE pocketrealm_parity;"
        _, _, postgres, redis, client, *own = [str(n) * 64 for n in range(1, 8)]
        use = [{"server": server, "redis": redis, "postgresql": postgres, "client": client} for server in own]
        self.assertEqual(self.steps[self.steps.index(begin):], [
            begin, plan, *fresh, lab.HOSTED, {}, use[0], "removed", "stopped",
            *fresh, "local", {}, use[1], "removed", "stopped", *["removed"] * 3])
        run = subprocess.Popen.call_args.args[0]
        self.assertEqual(run[-3:], ["bench", "--live", "10"])
        self.assertIn(f"DATABASE_URL={lab.DATABASE}_fixture", run)
        for create, extra, pool in [(self.created[-2], "A=b", lab.POOL), (self.created[-1], "WORKERS=2", "")]:
            self.assertIn("DATABASE_URL=" + lab.DATABASE + pool, create)
            self.assertIn(extra, create)
            # Both servers keep their own defaults. Only a recording turns the workers of the original off.
            self.assertFalse([arg for arg in create if "ACTIVITY_WORKER" in arg or "RANKING" in arg])
            self.assertFalse({"--cpus", "--memory"} & set(create))
        self.assertIn("max_connections=200", self.created[2][-1])

    def test_only_an_image_with_the_pinned_files_names_the_commit(self):
        for sources in ("", "packages/a.ts: FAILED"):
            with self.subTest(sources=sources):
                self.assertEqual(self.bench("--original-image", "local", lines=b"original\nstop\n", sources=sources), 0)
                # Like the build, the check leaves out hidden files.
                self.assertEqual(self.sums, hashlib.sha256(b"a").hexdigest() + "  packages/a.ts\n")
                self.assertEqual(self.planned()["servers"]["original"].get("commit"), None if sources else lab.schema.PINNED_COMMIT)
                self.assertIn(f"local has other files than the pinned commit:\n{sources}\n" if sources else "", self.stderr.getvalue())
        # The image that the lab builds itself has to hold them, and a failed check says nothing about an image.
        late = sandbox.CommandError("docker exceeded its 300s deadline")
        for args, sources, message in [((), "packages/a.ts: FAILED", f"{lab.HOSTED} doesn't hold the pinned commit, repeat build"),
                                       ((), late, str(late)), (("--original-image", "local"), late, str(late))]:
            with self.subTest(args=args, sources=sources):
                self.assertEqual(self.bench(*args, sources=sources), 2)
                self.assertIn(message, self.stderr.getvalue())
                self.assertFalse([step for step in self.steps if isinstance(step, dict)])

    def test_both_servers_share_a_base_image(self):
        """The launcher reads its name from the recipe of the original's image, so only the README repeats it."""
        self.assertRegex(lab.COMPILER, "^swift:6.2-noble@sha256:[0-9a-f]{64}$")
        self.assertEqual(re.findall("^docker pull (swift.*)$", (lab.HERE / "README.md").read_text(encoding="utf-8"), re.M), [lab.COMPILER])
        # Somebody has changed the recipe, but the original's image is still the old one.
        for base in (["a", "x"], ["a", "b", "c", "d"]):
            with self.subTest(base=base):
                self.assertEqual(self.bench(*self.native, base=base), 2)
                self.assertIn(f"{lab.HOSTED} wasn't built on {lab.COMPILER}, repeat build", self.stderr.getvalue())
                self.assertEqual(self.steps, [])
        self.assertEqual(self.bench(*self.native, "--original-image", "local", base=["x"]), 0, self.stderr.getvalue())
        self.assertEqual(self.planned()["servers"]["original"]["image"], {"local": "local"})

    def test_the_digest_covers_all_that_bench_uses(self):
        """Follow the imports. A change of any other file leaves the earlier results comparable."""
        root, here = lab.HERE.parents[1], "online/reference/"
        names = {".mjs": [(here, r"'(?:\./|reference/)([\w/-]+\.[cm]js)'"), (here + "recordings/", r"\bload\('([\w.]+)'\)")],
                 ".py": [(here, r'\bHERE / "(\w+\.\w+)"'), (here, r'"(Dockerfile)"'), ("online/postgres/", r'"(\w+\.sql)"')]}
        # run.mjs and session.mjs load these only for the other actions.
        others = {here + name for name in ("fixtures.mjs", "record.mjs", "replay.mjs", "test.mjs", "server.cjs",
                                           "inventory.cjs", "recordings/routes.json")}
        used, todo, left = set(), {here + "lab.py", here + "run.mjs"}, set()
        while todo:
            used.add(file := todo.pop())
            suffix = Path(file).suffix
            text = (root / file).read_text(encoding="utf-8") if suffix in names else ""
            loaded = {folder + name for folder, pattern in names.get(suffix, ()) for name in re.findall(pattern, text)}
            for dots, module, name in re.findall(r"^from (\.*)([\w.]+) import (\w+)", text, re.M):
                module = (Path(file).parents[len(dots) - 1] if dots else Path()) / module.replace(".", "/")
                module = (module / name if (root / module).is_dir() else module).with_suffix(".py")
                # The others belong to Python.
                if (root / module).is_file():
                    loaded.add(module.as_posix())
            if file in (here + "run.mjs", here + "session.mjs"):
                left |= loaded & others
                loaded -= others
            todo |= loaded - used
        self.assertEqual(left, others)
        self.assertEqual(used, set(lab.SOURCES))
        # A change of each of them is a change of the lab.
        copy, real = Path(self.enterContext(tempfile.TemporaryDirectory())), lab.digest()
        for name in lab.SOURCES:
            (copy / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(root / name, copy / name)
        self.enterContext(mock.patch.object(lab, "HERE", copy / here))
        self.assertEqual(lab.digest(), real)
        for name in lab.SOURCES:
            with self.subTest(name=name):
                (copy / name).write_bytes((root / name).read_bytes() + b" ")
                self.assertNotEqual(lab.digest(), real)
                shutil.copy(root / name, copy / name)

    def test_a_lab_that_somebody_edits_while_it_starts(self):
        with mock.patch.object(lab, "digest", side_effect=["before", "after"]):
            self.assertEqual(self.bench(), 2)
        self.assertIn("the lab's files changed while it started", self.stderr.getvalue())
        self.assertFalse([step for step in self.steps if isinstance(step, dict)])

    def test_a_small_machine_is_the_same_for_both_servers(self):
        self.assertEqual(self.bench(*self.native, "--cpus", "0.5", "--memory", "512", "--original-image", "local"), 0,
                         self.stderr.getvalue())
        self.assertIn("local", self.created[-2])
        size = ["--cpus", "0.5", "--memory", "512m", "--memory-swap", "512m"]
        limited = [create for create in self.created if {"--cpus", "--memory"} & set(create)]
        # PostgreSQL, Redis and the client keep the whole machine.
        self.assertEqual(limited, self.created[-2:])
        for create in limited:
            self.assertEqual(create[create.index("--cpus"):][:6], tuple(size))
        self.assertEqual(self.planned()["lab"]["machine"], {"cpus": 0.5, "memoryMiB": 512})
        for option, wrong in [("--cpus", "0"), ("--cpus", "-1"), ("--cpus", "nan"), ("--memory", "0"), ("--memory", "1.5"),
                              ("--original-image", ""), ("--original-image", "--privileged")]:
            with self.subTest(option=option, wrong=wrong), self.assertRaises(SystemExit):
                self.bench(*self.native, option, wrong)
        for option in (["--cpus", "1"], ["--memory", "512"], ["--original-image", "local"]):
            with self.subTest(option=option), self.assertRaises(SystemExit):
                lab.main([*self.native, *option, "replay", "journey"])

    def test_the_original_can_replay_in_another_image(self):
        self.process.return_value.returncode = 0
        self.assertEqual(lab.main(["--original-image", "local", "replay", "journey"]), 0, self.stderr.getvalue())
        images = [c.args[-3] for c in self.cli.call_args_list if c.args[1] == "create"]
        self.assertEqual(images[-1], "local")
        with self.assertRaises(SystemExit):
            lab.main(["--original-image", "local", "record", "journey"])

    def test_counters_of_containers(self):
        self.client.stdout = io.BytesIO(b"usage_usec 1500 anon 4096\n")
        with lab.counters(("docker",), {"server": self.ids[0]}) as use:
            self.assertEqual(subprocess.Popen.call_args.args[0][:5], ["docker", "exec", "-i", self.ids[0], "sh"])
            self.assertEqual(use(), {"server": {"cpuUs": 1500, "memoryBytes": 4096}})
            with self.assertRaisesRegex(sandbox.CommandError, "memory of server"):
                use()

    def test_storage_of_the_database(self):
        for kind, filesystem in [("memory", "tmpfs"), ("disk", "ext4")]:
            with self.subTest(kind=kind):
                self.assertEqual(self.bench("--storage", kind, lines=b"original\nstop\n", filesystem=filesystem), 0,
                                 self.stderr.getvalue())
                database = self.created[2]
                self.assertEqual(any(arg.startswith(lab.PG_DATA + ":") for arg in database), kind == "memory")
                self.assertIn("-c fsync=on -c synchronous_commit=on -c full_page_writes=on", database[-1])
        self.assertEqual(self.bench("--storage", "disk"), 2)
        self.assertIn("it is on tmpfs", self.stderr.getvalue())

    def planned(self):
        """The launcher's part of the plan. The client asks for it before anything else."""
        return next(step for step in self.steps if isinstance(step, dict))

    def replies(self):
        """What the client read after that, in short."""
        def short(reply):
            if not isinstance(reply, dict):
                return reply
            return reply.get("broken") or ("counters" if reply else "ready")
        return [short(step) for step in self.steps if step in (None, "stopped") or isinstance(step, dict)][1:]

    def test_a_server_that_exits_leaves_the_turn_to_the_other_one(self):
        gone = "false 137 true"
        broken = "the server exited with code 137, out of memory"
        server = "6" * 64
        for name, states, unreadable, lines, replies in [
            ("at the start", (gone, gone), (), b"original\nstop\n", [broken, broken]),
            ("before the counters", (RUNNING, gone), (server,), b"original\nuse\nuse\nstop\n", ["ready", None, None, broken]),
            ("after the counters", (RUNNING, gone, gone), (), b"original\nuse\nstop\n", ["ready", "counters", broken]),
        ]:
            with self.subTest(name):
                code = self.bench(*self.native, states=states, unreadable=unreadable, lines=lines + b"candidate\nuse\nstop\n")
                self.assertEqual(code, 0, self.stderr.getvalue())
                self.assertEqual(self.replies(), [*replies, "ready", "counters", "stopped"])
                self.assertIn("Last lines of the original:", self.stderr.getvalue())
                self.client.kill.assert_called_once()

    def copies(self):
        return [c.args[0][2] for c in self.process.call_args_list if c.args[0][1] == "cp"]

    def test_finished_results_are_copied_whatever_happens(self):
        source = "5" * 64 + ":/game/reference/measurements"
        for command, folder in [(("bench", "--live", "10"), "/live/."), (("bench", "10"), "/."),
                                (("bench", "--people", "20,100", "--seconds=30"), "/people/.")]:
            with self.subTest(command):
                self.process.reset_mock()
                self.assertEqual(self.bench(*self.native, command=command), 0)
                self.assertEqual(subprocess.Popen.call_args.args[0][-len(command):], list(command))
                # Before each trial, and at the end.
                self.assertEqual(self.copies(), [source + folder] * 3)
        for name, change, copies in [("the client", {}, 3), ("Docker", {"unreadable": ("7" * 64,)}, 2)]:
            with self.subTest(name):
                self.process.reset_mock()
                self.client.wait.return_value = 2
                self.assertEqual(self.bench(*self.native, **change), 2)
                self.assertEqual(self.copies(), [source + "/live/."] * copies)

    def test_results_need_an_empty_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "10.json").touch()
            with self.assertRaises(SystemExit):
                lab.main(["--output", folder, "bench"])
        self.assertIn("a new or empty directory", self.stderr.getvalue())

    def test_stand_ins_for_the_services_outside(self):
        ids = iter(str(n) * 64 for n in range(1, 8))
        self.cli.side_effect = lambda _, cmd, *args, **kw: next(ids) if cmd == "create" else ""
        self.assertEqual(lab.main(["--services", "--server-env", "APP_URL=http://test", *self.native, "replay", "pay-checkout"]), 0,
                         self.stderr.getvalue())
        _, made, database, cache, client, candidate = [c.args for c in self.cli.call_args_list if c.args[1] == "create"]
        # The other containers use the names of the database's container, because they share its network.
        for host in lab.SERVICE_HOSTS:
            self.assertEqual(database[database.index(host + ":127.0.0.1") - 1], "--add-host")
        self.assertFalse([create for create in (made, cache, client, candidate) if "--add-host" in create])
        archives = [set(tarfile.open(fileobj=io.BytesIO(c.kwargs["data"])).getnames())
                    for c in self.cli.call_args_list if c.args[1] == "cp"]
        # Only the client gets a key. The server that is measured has to trust the authority like any other.
        self.assertEqual(archives, [{"time.so"}, {"authority.pem", "service.pem", "service.key"},
                                    {"candidate", "time.so", "authority.pem"}])
        for var in [*lab.env_args(lab.SERVICE_ENV), "SSL_CERT_FILE=/tmp/authority.pem", "APP_URL=http://test"]:
            self.assertIn(var, candidate)
        for var in [*lab.env_args(lab.SERVICE_ENV), "NODE_EXTRA_CA_CERTS=/tmp/authority.pem", "REFERENCE_SERVICES=1"]:
            self.assertIn(var, client)
        # The original refuses shorter keys.
        self.assertFalse([name for name, value in lab.SERVICE_ENV.items() if name.startswith("DISCORD_") and len(value) < 32])

    def test_services_are_on_only_for_their_own_suites(self):
        for args in (["bench"], ["build"], ["record", "--fresh"], ["record", "journey"], ["replay", "pay-checkout", "journey"],
                     ["replay", "--url", "http://test"]):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                lab.main(["--services", *args])
        with self.assertRaises(SystemExit):
            lab.main(["replay", "push-arena"])
        self.cli.assert_not_called()
        self.assertEqual(lab.main(["replay", *self.native]), 0, self.stderr.getvalue())
        self.assertFalse([c for c in self.cli.call_args_list if "--add-host" in c.args])

    def test_bench_options(self):
        for args in (["bench"], ["--storage", "disk", "replay"], ["--original-env", "A=b", "replay"],
                     ["--output", "unused", "--storage", "disk", "bench", "--url", "http://test"]):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                lab.main(args)
        self.cli.assert_not_called()

    def test_early_exit(self):
        self.run.side_effect = lambda *cmd, **kw: "false 1 false"
        self.assertEqual(lab.main([*self.native, "replay"]), 2)
        self.assertIn("exited", self.stderr.getvalue())
        self.assertEqual(self.removed(), [self.ids[0], *self.ids[:0:-1]])
        self.process.assert_called_with(["docker", "logs", "--tail", "40", self.ids[-1]],
                                        stdout=sys.stderr, stderr=sys.stderr, timeout=15)

    def test_never_ready(self):
        self.run.side_effect = ["image", "", RUNNING, sandbox.CommandError("unavailable"), RUNNING]
        with mock.patch.object(lab.time, "monotonic", side_effect=[0, 0, 0, 30, 30]):
            self.assertEqual(lab.main(["replay", *self.native]), 2)
        self.assertIn("/health/live", self.stderr.getvalue())
        self.assertEqual(self.removed(), [self.ids[0], *self.ids[:0:-1]])
        self.assertEqual(self.process.call_args.args[0][-3:], ["--tail", "40", self.ids[-1]])

    def test_exit_during_replay(self):
        self.run.side_effect = ["image", "", RUNNING, "", "false 1 false", "false 1 false"]
        self.client.wait.side_effect = subprocess.TimeoutExpired("client", 2)
        self.client.poll.return_value = None
        self.assertEqual(lab.main(["replay", *self.native]), 2)
        self.client.kill.assert_called_once()
        self.assertEqual(self.removed(), [self.ids[0], *self.ids[:0:-1]])

    def test_compiler_timeout(self):
        self.compile.side_effect = subprocess.TimeoutExpired("compiler", 60)
        self.assertEqual(lab.main(["test"]), 2)
        self.assertEqual(self.removed(), [self.ids[0]])
        self.assertEqual(self.compile.call_args.args[0][1:4], ["exec", "-i", self.ids[0]])

    def test_exit_codes(self):
        for action, status, expected in [("replay", 0, 0), ("replay", 1, 1), ("replay", 2, 2),
                                         ("replay", 125, 2), ("bench", 1, 2)]:
            with self.subTest(action=action, status=status), tempfile.TemporaryDirectory() as folder:
                self.process.return_value.returncode = status
                self.assertEqual(lab.main(["--output", folder, action, "--url", "http://test"]), expected)
        self.cli.side_effect = ["a" * 64, "", ""]
        self.run.side_effect = OSError("failure")
        self.assertEqual(lab.main(["replay", "--url", "http://test"]), 2)
        self.assertIn("failure", self.stderr.getvalue())

    def test_exec_failure_is_not_a_completed_comparison(self):
        self.process.return_value.returncode = 1
        self.run.side_effect = ["", sandbox.CommandError("no completion marker")]
        self.assertEqual(lab.main(["replay", "--url", "http://test"]), 2)
        self.assertEqual(self.run.call_args.args[-1], "/tmp/replay-differences")

    def recording_client(self, status, *manifest):
        self.run.side_effect = ["pg-id", "redis-id", "api-id", "compiler-id", "node-id", "v24", "", "", *manifest]
        self.sql.side_effect = [lab.SECONDS, "", "", "16.16"]
        lab.Services.cache.side_effect = [lab.SECONDS, "redis_version:7.4.12\r\n"]
        self.process.return_value.returncode = status

    def copied(self):
        return [c.args[0][-2].split("/")[-1] for c in self.process.call_args_list if c.args[0][1] == "cp"]

    def partial_record(self, *args, completed="journey\nspar"):
        self.recording_client(2, completed)
        self.assertEqual(lab.main(["record", *args]), 2)
        self.assertEqual(self.run.call_args.args[-1], "/tmp/recorded-suites")
        message = self.stderr.getvalue().splitlines()[-1]
        self.assertIn("failed suites:", message)
        self.assertIn("rooms", message)
        self.assertNotIn("journey", message)
        self.assertNotIn("spar", message)
        return self.copied()

    def test_partial_fresh_preserves_default_generation(self):
        self.assertEqual(self.partial_record("--fresh"), [])
        self.assertIn("copied nothing", self.stderr.getvalue())

    def test_partial_fresh_copies_to_explicit_output(self):
        with tempfile.TemporaryDirectory() as folder:
            copies = self.partial_record("--fresh", "--output", folder)
        self.assertEqual(copies, ["routes.json", "environment.json", "world.json.gz", "players.json.gz",
                                  "journey.json.gz", "spar.json.gz"])
        self.assertIn("copied completed suites", self.stderr.getvalue())

    def test_partial_selected_copies_completed_suites_once(self):
        copies = self.partial_record("journey", "spar", "rooms", "spar", completed="journey\nspar\nspar")
        self.assertEqual(copies, ["routes.json", "environment.json", "journey.json.gz", "spar.json.gz"])
        self.assertIn("failed suites: rooms, copied completed suites", self.stderr.getvalue())

    def test_no_completed_suites(self):
        self.assertEqual(self.partial_record("rooms", completed=""), [])
        self.assertIn("failed suites: rooms, copied nothing", self.stderr.getvalue())

    def test_failure_before_the_first_suite(self):
        self.recording_client(2, sandbox.CommandError("no such file"))
        self.assertEqual(lab.main(["record", "--fresh"]), 2)
        self.assertIn("copied nothing: no list of completed suites (no such file)", self.stderr.getvalue())
        self.assertEqual(self.copied(), [])

    def test_record_environment(self):
        self.recording_client(0)
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(lab.main(["record", "journey", "--output", folder]), 0, self.stderr.getvalue())
        info = self.run.call_args_list[6]
        self.assertIn("recordings/environment.json", info.args[-1])
        self.assertEqual(lab.json.loads(info.kwargs["data"]), {
            "images": {lab.PG_IMAGE: "pg-id", lab.REDIS_IMAGE: "redis-id", lab.IMAGE: "api-id",
                       lab.COMPILER: "compiler-id", "node:24-alpine": "node-id"},
            "node": "v24", "postgresql": "16.16", "redis": "7.4.12",
        })

    def test_lock_sources(self):
        lock = {"": {"workspaces": ["apps/*"]}, "apps/api": {}, "node_modules/link": {"link": True},
                "node_modules/bundle": {"inBundle": True}}
        lab.check_lock(lock)
        for missing in ("node_modules/pkg", "apps/api/node_modules/pkg"):
            with self.assertRaisesRegex(ValueError, "registry"):
                lab.check_lock({**lock, missing: {}})


class PublishedTests(unittest.TestCase):
    """The numbers in the texts of this repository."""

    def test_speed(self):
        page, missing = timings.published()
        self.assertEqual(page, timings.README.read_text(encoding="utf-8"), "repeat timings --write")
        if missing:
            reason = "NOT MEASURED YET: " + ", ".join(missing)
            print("\n" + reason, file=sys.stderr)
            self.skipTest(reason)

    def test_replays(self):
        folder = lab.HERE / "verification"
        for name in ("", "-glibc"):
            with self.subTest(name=name):
                suites = json.loads((folder / f"summary{name}.json").read_bytes())["suites"]
                with gzip.open(folder / f"original-v-original{name}.jsonl.gz", "rt", encoding="utf-8") as file:
                    rows = [json.loads(line) for line in file]
                fields = Counter(row["suite"] for row in rows)
                steps = Counter(suite for suite, _ in {(row["suite"], row["case"]) for row in rows})
                self.assertEqual({s["suite"]: (s["mismatchedSteps"], s["differences"]) for s in suites if s["differences"]},
                                 {suite: (steps[suite], fields[suite]) for suite in fields})
                total = sum(s["steps"] for s in suites)
                self.assertIn(f"**{total - steps.total():,} of {total:,} steps**",
                              (folder / "README.md").read_text(encoding="utf-8"))
        self.assertTrue(all(row.keys() & {"simultaneous", "bankWriters", "previousBatch"} for row in rows),
                        "on glibc a step without competing requests differs")


class PeopleTests(unittest.TestCase):
    """Invented results of people who pause. Nobody measured these numbers."""

    servers = timings.SERVERS

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def plan(self, run=1, *sizes, **changes):
        """Add steps to the plan of a run and change parts of it. In the runs 2 and NAME-2 the other server goes first."""
        file = self.folder / str(run) / "run.json"
        file.parent.mkdir(exist_ok=True)
        plan = json.loads(file.read_text()) if file.exists() else {
            "run": f"number of {run}", "steps": [],
            "people": {"pauseMs": 5000, "warmMs": 10_000, "measuredMs": 50_000, "timeoutMs": 10_000, "live": True, "trials": 1},
            "client": {"cpu": "Processor", "logicalCpus": 16, "memoryGiB": 32},
            "servers": {name: {"image": {"image": "sha256:1"}, "settings": {}} for name in self.servers},
            "storage": {"kind": "disk"}, "lab": {"sha256": "3", "machine": {"cpus": 0.5, "memoryMiB": 2048}}}
        plan |= {part: plan[part] | change for part, change in changes.items()}
        sizes = {*sizes, *(step["size"] for step in plan["steps"])}
        plan["steps"] = [{"size": n, "order": self.order(run)} for n in sorted(sizes)]
        file.write_text(json.dumps(plan))

    def order(self, run):
        return self.servers[::-1] if str(run).endswith("2") else self.servers

    def step(self, name, n, slow=0, busy=0, unsent=0, late=0, delay=2, run=1, change=None, **fields):
        """1000 requests within 50 seconds, most of them answered 100 ms after the click."""
        rows = [{"actor": i % n, "wanted": i * 50, "delay": delay, "late": False,
                 "route": "GET /api/v1/turns", "code": "200", "us": 98_000} for i in range(1000)]
        for row in rows[:slow]:
            row["us"] = 598_000
        for row in rows[slow:slow + busy]:
            row["code"] = "503:BUSY"
        for row in rows[1000 - unsent:]:
            row.update(delay=None, late=True, code="unsent", us=None)
        for row in rows[100:100 + late]:
            row.update(delay=900.0, late=True)
        # The warm-up doesn't count, only the answer that arrives after it.
        warm = [rows[0] | {"actor": i, "wanted": -100 - i, "delay": 0.0, "code": "200", "us": 100_000 + 2000 * i}
                for i in range(n)]
        arrived = n + sum(row["code"] == "200" and row["wanted"] + row["delay"] + row["us"] / 1000 < 50_000 for row in rows)
        waits = [row | {"us": row["us"] and row["us"] + round(row["delay"] * 1000)} for row in rows]
        part = {"cpuMs": 5000, "memoryMiB": 30}
        trial = {
            "turn": 1 + self.order(run).index(name), "threads": 1, "busiestThread": 0.1, **timings.calculate(waits),
            "late": unsent + late,
            "requestsPerSec": 20, "successesPerSec": arrived / 50, "clientDelayP99Ms": delay, "useMs": 50_000,
            "sockets": {"connected": n, "disconnected": 3, "events": {}},
            "use": {"server": part, "redis": part if name == "original" else None, "postgresql": part, "client": part},
        } | (change or {})
        self.write(name, n, run, [trial], [warm + rows], **fields)

    def write(self, name, n, run=1, trials=(), samples=(), **fields):
        self.plan(run, n)
        folder = self.folder / str(run) / name
        folder.mkdir(exist_ok=True)
        (folder / f"{n}.json").write_text(json.dumps(
            {"run": f"number of {run}", "server": name, "people": n, "trials": trials} | fields))
        with gzip.open(folder / f"{n}.samples.json.gz", "wt") as file:
            json.dump([{key: [row[key] for row in rows] for key in rows[0]} for rows in samples], file)

    def both(self, *sizes, run=1):
        for name in self.servers:
            for n in sizes:
                self.step(name, n, run=run)

    def page(self, *limits, runs=1):
        return timings.people([self.folder / str(run) for run in range(1, runs + 1)], *limits)

    def test_the_highest_step_within_both_limits(self):
        self.plan(servers={"original": {"image": {"glibc": "sha256:1"}, "commit": "4b", "settings": {"LOG_LEVEL": "error"}}})
        for n, change in [(20, {}), (100, {"busy": 1}), (250, {"slow": 51})]:
            self.step("original", n, **change)
        for n, change in [(20, {}), (100, {"busy": 1}), (250, {"busy": 2, "unsent": 1})]:
            self.step("candidate", n, **change)
        about, second = self.page().split("**Candidate**\n")
        about, first = about.split("**Original**\n")
        self.assertIn("A server gets 0.5 processors and 2,048 MiB. PostgreSQL keeps its data on disk.", about)
        self.assertIn("Everybody clicks every 5 s on average. 50 s count, after 10 s of warm-up.", about)
        self.assertIn("* Original: commit `4b`, image `glibc`. Settings that differ from its defaults: `LOG_LEVEL=error`", about)
        self.assertIn("* Candidate: image `image`. Settings that differ from its defaults: none", about)
        self.assertIn("| 20 | 1 | 1 | 20.0 | 20.4 | 100.00% | 100.0 | 100.0 | 100.0 | 0 | 3 | 2.0 | "
                      "10% | 10% | 10% | 10% | 30 | 30 | 30 | 30 |", first)
        self.assertIn("| 250 | 1 | 1 | 20.0 | 25.0 | 100.00% | 100.0 | 600.0 | 600.0 |", first)
        self.assertIn("| 250 | 1 | 2 | 20.0 | 24.9 | 99.70% | 100.0 | 100.0 | 100.0 | 1 | 3 | 2.0 | "
                      "10% | none | 10% | 10% | 30 | none | 30 | 30 |", second)
        self.assertIn("* 250 people in run 1: 2 × 503:BUSY, 1 × unsent", second)
        # A share of exactly 99.9% is enough.
        for part in (first, second):
            self.assertIn("p95 below 500 ms and at least 99.9% of the requests answered: **100 people**.", part)
            self.assertNotIn("may bear more", part)
        self.assertIn("p95 below 700 ms and at least 99% of the requests answered: **250 people**. No higher step",
                      self.page(700, 99))
        self.assertIn("No finished step has p95 below 100 ms", self.page(100))

    def test_time_counts_from_the_click_and_an_unsent_request_waits_longest(self):
        self.servers = ("candidate",)
        # Sent at once, these requests took 98 ms. Their people had waited 900 ms for the answer before.
        self.step("candidate", 20, late=51)
        self.assertIn("| 100.00% | 100.0 | 998.0 | 998.0 | 51 |", self.page())
        self.step("candidate", 20, unsent=51)
        page = self.page(500, 90)
        self.assertIn("| 94.90% | 100.0 | – | – | 51 |", page)
        self.assertIn("No finished step has", page)

    def test_a_step_counts_only_if_every_run_reached_it(self):
        for n, slow in [(20, 0), (100, 0), (250, 51)]:
            self.step("candidate", n)
            self.step("candidate", n, run=2, slow=slow)
            self.step("original", n, slow=slow)
            self.step("original", n, run=2, slow=51 if n == 20 else 0)
        first, second = self.page(runs=2).split("**Candidate**\n")
        self.assertIn("**100 people**. These lower steps are outside the limits: 20 people in run 2.\n", first)
        self.assertTrue(second.endswith("of the requests answered in every run: **100 people**."), second)
        self.assertIn("| 20 | 1 | 2 |", second)
        self.assertIn("| 20 | 2 | 1 |", second)
        self.assertIn("**250 people**. No higher step", self.page())

    def test_what_a_server_bears_for_other_texts(self):
        self.servers = ("candidate",)
        folders = [self.folder / "1", self.folder / "2"]
        for run, memory, postgresql in [(1, 15.5, 10_000), (2, 14, 12_500)]:
            use = {"server": {"cpuMs": 5000, "memoryMiB": memory}, "redis": None, "postgresql": {"cpuMs": postgresql, "memoryMiB": 1},
                   "client": {"cpuMs": 1, "memoryMiB": 1}}
            self.step("candidate", 20, run=run, slow=51)
            self.step("candidate", 100, run=run, change={"use": use})
            self.step("candidate", 250, run=run, slow=51)
        for runs, memory, share in [(folders, 15.5, 2.25), (folders[1:], 14, 2.5)]:
            plan = timings.read_plan(runs[0])
            self.assertEqual(timings.bears(runs, "candidate"), (100, plan, memory, share))
        self.step("candidate", 100, run=2, slow=51)
        with self.assertRaisesRegex(AssertionError, "no step of the candidate is within the limits"):
            timings.bears(folders, "candidate")

    def test_a_client_near_its_limit(self):
        self.servers = ("candidate",)
        note = "* 20 people in run 1: the client itself was late or busy, so it may have been the limit\n"
        # The answers come 98 ms after the request, so with a delay of 98 ms half of the p95 is the client's own.
        # One of its threads can be the limit while the others still have time.
        for fields, limit in [({"change": {"threads": 2, "busiestThread": 0.79}}, False), ({"change": {"threads": 2, "busiestThread": 0.8}}, True),
                              ({"delay": 97}, False), ({"delay": 98}, True)]:
            with self.subTest(fields=fields):
                self.step("candidate", 20, **fields)
                self.assertEqual(note in self.page(), limit)

    def test_a_breakdown_takes_the_place_of_a_higher_step(self):
        self.step("candidate", 20)
        self.step("candidate", 100)
        self.write("original", 20, broken="never ready")
        first, second = self.page().split("**Candidate**\n")
        self.assertTrue(first.endswith("**Original**\n\nNo finished step has p95 below 500 ms and at least 99.9% of the requests answered. "
                                       "In run 1 it broke down at 20 people: never ready.\n\n"), first)
        self.assertIn("**100 people**. No higher step was measured", second)
        # What is known about the last step is checked too, but it isn't a result.
        self.step("candidate", 250, broken="the server exited")
        self.assertTrue(self.page().endswith("**100 people**. In run 1 it broke down at 250 people: the server exited."))
        self.assertNotIn("| 250 |", self.page())
        self.step("candidate", 250, broken="the server exited", change={"successes": 1})
        with self.assertRaises(AssertionError):
            self.page()

    def published(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            timings.main([*args])
        return output.getvalue()

    def readme(self, text):
        path = self.folder / "README.md"
        path.write_text(text)
        self.enterContext(mock.patch.multiple(timings, ROOT=self.folder, README=path))
        return path

    def test_published_tables_come_from_the_files(self):
        readme = self.readme("# Title\n<!-- timings summary half-1 half-2 one-1 -->\n<!-- end -->\nText\n"
                             "<!-- timings images half-1 musl-1 -->\n<!-- end -->\n"
                             "### 0.5 processors and 2,048 MiB\n<!-- timings people half-1 half-2 -->\nold\n<!-- end -->\nEnd\n")
        for run in ("half-1", "half-2"):
            self.both(20, 500, run=run)
            self.step("original", 500, run=run, slow=51)
        self.servers = ("original",)
        self.plan("musl-1", servers={"original": {"image": {"musl": "sha256:2"}, "settings": {}}})
        self.step("original", 500, run="musl-1", busy=2, delay=98)
        for option in ("--write", "--check"):
            with self.assertRaisesRegex(SystemExit, "^NOT MEASURED YET: one-1$"):
                self.published(option)
        self.assertIn("# Title\n<!-- timings summary half-1 half-2 one-1 -->\n**Not measured yet.**\n<!-- end -->\nText\n", readme.read_text())
        self.servers = timings.SERVERS
        self.plan("one-1", lab={"machine": {"cpus": 1}})
        self.both(20, run="one-1")
        with self.assertRaisesRegex(SystemExit, "doesn't fit the published files"):
            self.published("--check")
        self.published("--write")
        self.assertIn("fit the published files", self.published("--check"))
        page = readme.read_text(encoding="utf-8")
        self.assertIn("| 0.5 processors and 2,048 MiB | 20 | 500 or more |\n| 1 processor | 20 or more | 20 or more |\n<!-- end -->", page)
        self.assertIn(timings.people([self.folder / "half-1", self.folder / "half-2"]), page)
        # The rows of the images have the same remarks as all others.
        self.assertRegex(page, r"\n\| `image` \| 1 \| 20.0 .*\n\| `musl` \| 1 \| 20.0 .*\n\n\* `musl` in run 1: 2 × 503:BUSY\n"
                               r"\* `musl` in run 1: the client itself was late or busy, .*\n<!-- end -->\n### 0.5 processors")
        readme.write_text(page.replace("| 600.0 |", "| 60.0 |"), encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "doesn't fit the published files"):
            self.published("--check")
        # A server that broke down with fewer people wasn't tried with 500.
        self.servers = ("original",)
        for n in (500, 20):
            shutil.rmtree(self.folder / "musl-1/original")
            self.step("original", n, run="musl-1", broken="out of memory")
            self.published("--write")
            self.assertRegex(readme.read_text(encoding="utf-8"),
                             r"\n\| `image` \| 1 \| 20.0 .*\n\| `musl` \| 1 \| broke down (\| – ){16}\|\n\n"
                             rf"\* `musl` in run 1: broke down at {n} people, because out of memory\n<!-- end -->\n###")
        shutil.rmtree(self.folder / "musl-1")
        self.plan("musl-1", servers={"original": {"image": {"musl": "sha256:2"}, "settings": {}}})
        self.step("original", 20, run="musl-1")
        with self.assertRaisesRegex(AssertionError, "musl-1 has neither a result at step 500 nor a breakdown before it"):
            self.published("--check")

    def test_all_tables_of_the_page_belong_together(self):
        readme = self.readme("# Title\n<!-- timings summary half-1 one-1 -->\n<!-- end -->\n"
                             "<!-- timings images one-1 musl-1 musl-2 -->\n<!-- end -->\n"
                             "### 1 processor\n<!-- timings people one-1 -->\n<!-- end -->\n")

        def everything():
            for run in ("half-1", "one-1", "musl-1", "musl-2"):
                shutil.rmtree(self.folder / run, ignore_errors=True)
                self.servers = timings.SERVERS[:1] if "musl" in run else timings.SERVERS
                self.plan(run, lab={"machine": {"cpus": 0.5 if run == "half-1" else 1}})
                if "musl" in run:
                    self.plan(run, servers={"original": {"image": {"musl": "sha256:2"}, "settings": {}}})
                self.both(500, run=run)

        def refused(message):
            with self.assertRaisesRegex(AssertionError, message):
                self.published("--check")

        everything()
        self.published("--write")
        candidate = json.loads((self.folder / "one-1/run.json").read_text())["servers"]["candidate"]
        for run, change, message in [
            ("one-1", {"servers": {"candidate": candidate | {"sha256": "other"}}}, "in parts of candidate$"),
            ("one-1", {"servers": {"candidate": candidate | {"settings": {"WORKERS": "2"}}}}, "in candidate.settings$"),
            ("one-1", {"people": {"pauseMs": 1000}}, "in people.pauseMs$"),
            ("one-1", {"storage": {"kind": "memory"}}, "in storage.kind$"),
            ("one-1", {"lab": {"sha256": "other"}}, "in lab.sha256$"),
            ("musl-1", {"servers": {"original": {"image": {"musl": "sha256:2"}, "settings": {}, "commit": "4b"}}}, "in parts of original$"),
            ("musl-1", {"lab": {"machine": {}}}, "in lab.machine$"),
        ]:
            with self.subTest(change=change):
                everything()
                self.servers = timings.SERVERS[:1] if "musl" in run else timings.SERVERS
                self.plan(run, **change)
                refused(f"{run} differs from the other runs {message}")
                # That shows up before all runs of the table are there.
                shutil.rmtree(self.folder / "musl-2")
                if run == "one-1":
                    shutil.rmtree(self.folder / "musl-1")
                refused(f"{run} differs from the other runs {message}")
        everything()
        readme.write_text(readme.read_text(encoding="utf-8").replace("### 1 processor", "### 0.5 processors"), encoding="utf-8")
        refused("one-1 belongs below the heading '1 processor', not below '0.5 processors'")
        # The original alone is no comparison, and a copy is no second run, also under the name of another table.
        self.servers = timings.SERVERS[:1]
        shutil.rmtree(self.folder / "half-1")
        self.both(500, run="half-1")
        refused("half-1 differs from the other runs in servers$")
        for source, target in [("musl-1", "musl-2"), ("one-1", "musl-1")]:
            with self.subTest(source=source, target=target):
                everything()
                shutil.rmtree(self.folder / target)
                shutil.copytree(self.folder / source, self.folder / target)
                refused(f"{target} is a copy of .*{source}$")

    def test_an_external_server(self):
        self.servers = ("external",)
        self.step("external", 20)
        self.plan(servers={"external": {}})
        plan, report = self.folder / "1/run.json", self.folder / "1/external/20.json"
        # Nothing is known about it and what surrounds it.
        for path, remove in [(plan, lambda found: (found.pop("storage"), found.pop("lab"))), (report, lambda found: found["trials"][0].pop("use"))]:
            found = json.loads(path.read_text())
            remove(found)
            path.write_text(json.dumps(found))
        page = self.page()
        self.assertIn("**External**", page)
        self.assertIn("| 20 | 1 | 1 | 20.0 | 20.4 | 100.00% | 100.0 | 100.0 | 100.0 | 0 | 3 | 2.0 |\n", page)

    def test_reports_that_do_not_fit_their_samples(self):
        self.servers = ("candidate",)
        for change in ({"late": 1}, {"p95Ms": 99}, {"requests": 999}, {"successesPerSec": 25}, {"clientDelayP99Ms": 1},
                       {"sockets": {"connected": 19, "disconnected": 0}}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                self.step("candidate", 20, change=change)
                self.page()

    def test_runs_that_do_not_belong_together(self):
        for run, changes, message in [
            (2, {"storage": {"kind": "memory"}}, "in storage.kind$"),
            (2, {"lab": {"sha256": "other"}}, "in lab.sha256$"),
            (2, {"lab": {"machine": {"cpus": 1}}}, "in lab.machine$"),
            (2, {"people": {"pauseMs": 1000}}, "in people.pauseMs$"),
            (2, {"servers": {"candidate": {"image": {"image": "sha256:2"}, "settings": {}}}}, "in candidate.image$"),
        ]:
            with self.subTest(changes=changes):
                shutil.rmtree(self.folder / "2", ignore_errors=True)
                self.both(20)
                self.both(20, run=2)
                self.page(runs=2)
                self.plan(run, **changes)
                with self.assertRaisesRegex(AssertionError, f"2 differs from the other runs {message}"):
                    self.page(runs=2)

    def test_only_whole_runs_count(self):
        """A run can stop at any moment. Later somebody can repeat, copy, rename or mix its files."""
        def remove(*names):
            for name in names:
                path = self.folder / name
                shutil.rmtree(path) if path.is_dir() else path.unlink()

        def copy(source, target):
            source, target = self.folder / source, self.folder / target
            if source.is_file():
                shutil.copy(source, target)
                return
            shutil.rmtree(target, ignore_errors=True)
            shutil.copytree(source, target)

        def swap(one, other):
            for suffix in ("", ".json", ".samples.json.gz"):
                paths = [self.folder / (name + suffix) for name in (one, other)]
                if paths[0].exists():
                    paths[0].rename(self.folder / "aside")
                    paths[1].rename(paths[0])
                    (self.folder / "aside").rename(paths[1])

        def step(name, n):
            return f"{name}/{n}.json", f"{name}/{n}.samples.json.gz"

        def fails(runs, message):
            with self.assertRaisesRegex(AssertionError, message):
                timings.people([self.folder / run for run in runs])

        pair, other = ("1", "2"), "comes from another run or place$"
        # In run 2 the candidate goes first. The runs 1 and 11 have the same order.
        for what, change, runs, message in [
            ("it stopped before its plan", lambda: remove("2/run.json", "2/original", "2/candidate"), pair, "2 has no run.json"),
            ("before the first result", lambda: remove("2/original", "2/candidate"), pair, "2 is incomplete: the original has no result at step 20$"),
            ("before the second server's first result", lambda: remove("1/candidate", *step("1/original", 100)), pair,
             "1 is incomplete: the original has no result at step 100$"),
            ("before the second server's first result, with one step", lambda: remove("1/candidate"), pair,
             "1 is incomplete: the candidate has no result at step 20$"),
            ("between the servers", lambda: remove(*step("2/original", 100)), pair, "2 is incomplete: the original has no result at step 100$"),
            ("while it wrote a result", lambda: remove(step("2/original", 100)[1]), pair, "2 is incomplete: the original has no result at step 100$"),
            ("between two steps", lambda: self.plan(2, 250), pair, "2 is incomplete: the original has no result at step 250$"),
            ("both runs between the same steps", lambda: (self.plan(1, 250), self.plan(2, 250)), pair,
             "1 is incomplete: the original has no result at step 250$"),
            ("one server comes from another run in the same order", lambda: copy("11/original", "1/original"), pair, "20.json " + other),
            ("one step comes from another run", lambda: [copy("11/" + name, "1/" + name) for name in step("candidate", 100)], pair, "100.json " + other),
            ("the plan comes from another run", lambda: copy("11/run.json", "1/run.json"), pair, "20.json " + other),
            ("a step that wasn't planned", lambda: self.write("original", 250, run=11) or [
                copy("11/" + name, "1/" + name) for name in step("original", 250)], pair, "250.json.* can't come from this run"),
            ("a result above a breakdown", lambda: self.step("original", 20, run=2, broken="out of memory"), pair,
             "original.100.json.* can't come from this run: not planned, or above a breakdown$"),
            ("renamed servers", lambda: swap("1/original", "1/candidate"), pair, "20.json " + other),
            ("renamed steps", lambda: swap("1/original/20", "1/original/100"), pair, "20.json " + other),
            ("a copy instead of the second run", lambda: copy("1", "2"), pair, "1, .*2: one run counts twice$"),
            ("a copy as the third run", lambda: copy("2", "3"), (*pair, "3"), "one run counts twice$"),
            ("the same run twice", lambda: None, ("1", "1"), "one run counts twice$"),
            ("the same order", lambda: None, ("1", "11"), "1, .*11: every second run needs --reverse$"),
            ("other steps", lambda: self.both(250, run=2), pair, "2 differs from the other runs in steps$"),
            ("another lab", lambda: self.plan(2, lab={"sha256": "other"}), pair, "2 differs from the other runs in lab.sha256$"),
            ("the other benchmark", lambda: (self.folder / "1/run.json").write_text('{"players": {}}'), pair, "1 holds the other benchmark$"),
        ]:
            with self.subTest(what):
                remove(*(path.name for path in self.folder.iterdir()))
                for run in (1, 2, 11):
                    self.both(20, 100, run=run)
                timings.people([self.folder / run for run in ("1", "2", "11")])
                change()
                fails(runs, message)
        # A server that broke down has no higher step. The other one goes on.
        remove("1", "2", "11")
        for run in (1, 2):
            self.both(20, 100, run=run)
        remove("2/original")
        self.step("original", 20, run=2, broken="out of memory")
        self.assertIn("In run 2 it broke down at 20 people: out of memory.", self.page(runs=2))
        # Without another server there are no turns, but two runs are still two.
        self.servers = ("original",)
        remove("1", "2")
        self.both(20)
        self.both(20, run=2)
        self.page(runs=2)
        copy("1", "2")
        fails(pair, "one run counts twice$")

    def test_a_server_out_of_its_turn(self):
        self.both(20)
        self.step("original", 20, change={"turn": 2})
        with self.assertRaisesRegex(AssertionError, "original.20.json: the original didn't take its turns$"):
            self.page()


class ComparisonTests(unittest.TestCase):
    """The published samples of the original stand in for both servers."""

    earlier = timings.ROOT / "earlier/http"

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.run = self.folder / "disk"
        self.measure()

    def measure(self, *sizes, **changes):
        """Both servers did the steps 1 and 10 of these."""
        shutil.rmtree(self.run, ignore_errors=True)
        servers = [*timings.SERVERS]
        plan = {"run": self.run.name, "steps": [{"size": n, "order": servers[::i % 2 * -2 + 1]} for i, n in enumerate(sizes or (1,))],
                "players": {"timeoutMs": 180_000, "live": False, "trials": 3}, "client": {"cpu": "Processor", "logicalCpus": 16, "memoryGiB": 32},
                "servers": {name: {"image": {}, "settings": {}} for name in servers},
                "storage": {"kind": self.run.name}, "lab": {"machine": {}}}
        plan |= {part: change if part == "steps" else plan[part] | change for part, change in changes.items()}
        for name in servers:
            (self.run / name).mkdir(parents=True)
            for step in plan["steps"]:
                source = self.earlier / f"original/{step['size']}"
                if step["size"] > 10:
                    continue
                shutil.copy(f"{source}.samples.json.gz", self.run / name)
                report = json.loads(source.with_suffix(".json").read_bytes())
                part = {"cpuMs": 12, "memoryMiB": 30}
                for i, trial in enumerate(report["trials"]):
                    trial["turn"] = 2 * i + step["order"].index(name) + 1
                    trial["use"] = {"server": part, "redis": part if name == "original" else None, "postgresql": part, "client": part}
                    if plan["players"]["live"]:
                        trial["sockets"] = {"connected": step["size"], "disconnected": 0, "events": {}}
                (self.run / name / f"{step['size']}.json").write_text(json.dumps(
                    {"run": plan["run"], "server": name} | {key: report[key] for key in ("players", "trials", "combined")}))
        (self.run / "run.json").write_text(json.dumps(plan))

    def change(self, name, trial=None, **fields):
        path = self.run / name / "1.json"
        report = json.loads(path.read_bytes())
        (report if trial is None else report["trials"][trial]).update(fields)
        path.write_text(json.dumps(report))

    def refused(self, message):
        with self.assertRaisesRegex(AssertionError, message):
            timings.work(self.run)

    def test_comparison(self):
        page = timings.work(self.run)
        # Redis counts only for the server that uses it: 2 * 3 * 12 ms for 36 requests, and 2 * 30 MiB.
        self.assertRegex(page, r"\| 1 \| original \| 36 \| 36 \| 0 \| 21.98 \|.* \| 2.00 \| 1.00 \| 60 \| 2% \|")
        self.assertRegex(page, r"\| 1 \| candidate \| 36 \| 36 \| 0 \| 21.98 \|.* \| 1.00 \| 1.00 \| 30 \| 2% \|")
        self.assertIn("A server gets the whole machine. PostgreSQL keeps its data on disk.", page)
        self.assertIn("| `GET /api/v1/turns` | 6.88 / 6.88 |", page)
        self.assertNotIn("live", page)
        self.measure(1, 10, players={"live": True})
        page = timings.work(self.run)
        self.assertIn("* Each player has a live connection.", page)
        self.assertIn("| 10 | candidate | 360 |", page)

    def test_only_one_server_finished(self):
        self.change("candidate", broken="the server exited")
        page = timings.work(self.run)
        self.assertIn("* 1 player, candidate: broke down, because the server exited", page)
        self.assertNotIn("| 1 | candidate |", page)
        self.assertIn("| `GET /api/v1/turns` | 6.88 / – |", page)
        self.change("original", broken="never ready")
        self.assertTrue(timings.work(self.run).endswith("because never ready\n* 1 player, candidate: broke down, "
                                                        "because the server exited"))

    def test_trials_that_do_not_fit_the_plan(self):
        for trial, fields, message in [
            (1, {"turn": 4}, "original.1.json: the original didn't take its turns$"),
            (0, {"sockets": {"connected": 1, "disconnected": 0}}, "the live connections don't fit the plan"),
            (0, {"use": {"redis": None}}, "only some trials used Redis"),
        ]:
            with self.subTest(fields=fields):
                self.measure()
                self.change("original", trial, **fields)
                self.refused(message)
        self.measure(players={"trials": 4})
        self.refused("the original didn't take its turns$")

    def test_the_rounded_time_of_a_fast_trial(self):
        report = {"requestsPerSec": 1051.55, "successesPerSec": 1051.55}
        timings.verify_rates(report, 114.118, 120, 120)
        for ms in (114.116, 114.12):
            with self.subTest(ms=ms), self.assertRaises(AssertionError):
                timings.verify_rates(report, ms, 120, 120)

    def test_an_interrupted_comparison(self):
        # Results are written after the last trial of a step, so an end in the first or second one leaves no trace of it.
        self.measure(1, 10, 100)
        self.refused("disk is incomplete: the original has no result at step 100$")

    def test_the_page_compares_all_settings_of_its_tables(self):
        readme = self.folder / "README.md"
        self.enterContext(mock.patch.multiple(timings, ROOT=self.folder, README=readme))
        text = "### {}\n<!-- timings work disk -->\n<!-- end -->\n### In memory\n<!-- timings work memory -->\n<!-- end -->\n"
        readme.write_text(text.format("On disk"))
        self.run = self.folder / "memory"
        self.measure()
        self.assertIn(timings.work(self.run), timings.published()[0])
        for sizes, changes, message in [
            ((1,), {"players": {"live": True}}, "memory differs from the other runs in players.live$"),
            ((1, 10), {}, "memory differs from the other runs in steps, turns$"),
            ((1,), {"steps": [{"size": 1, "order": ["candidate", "original"]}]}, "memory differs from the other runs in turns$"),
            ((1,), {"storage": {"kind": "disk"}}, "memory belongs below the heading 'on disk', not below 'In memory'"),
        ]:
            with self.subTest(changes=changes):
                self.measure(*sizes, **changes)
                with self.assertRaisesRegex(AssertionError, message):
                    timings.published()
        self.measure()
        readme.write_text(text.format("In memory"))
        with self.assertRaisesRegex(AssertionError, "disk belongs below the heading 'on disk', not below 'In memory'"):
            timings.published()

    def test_the_earlier_laboratory_wrote_no_plan(self):
        self.assertIn("| 1,000 | original | 36,000 | 35,980 | 20 |", timings.history(self.earlier))
        with self.assertRaisesRegex(AssertionError, "http has no run.json, so nobody knows what was planned"):
            timings.work(self.earlier)


if __name__ == "__main__":
    unittest.main()
