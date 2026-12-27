"""Exercise the launcher with no daemon, game checkout or network."""
import contextlib
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

from online import sandbox
from online.reference import lab


class LabTests(unittest.TestCase):
    def setUp(self):
        def patch(obj, name, **kwargs):
            return self.enterContext(mock.patch.object(obj, name, **kwargs))

        patch(lab, "local_docker", return_value=("docker",))
        self.cli = patch(sandbox, "_run")
        self.run = patch(lab, "_run", return_value="true")
        self.process = patch(subprocess, "run")
        self.compile = patch(subprocess, "check_output", return_value=b"\x7fELFclock")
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

    def removed(self):
        return [c.args[-1] for c in self.cli.call_args_list if c.args[1] == "rm"]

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

    def test_native_bench_and_image(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(lab.main([*self.native, "--server-image", "local", "--output", folder,
                                       "bench", "--live", "10"]), 0, self.stderr.getvalue())
        self.assertIn("local", [c.args for c in self.cli.call_args_list if c.args[1] == "create"][-1])
        self.assertEqual(subprocess.Popen.call_args.args[0][-3:], ["bench", "--live", "10"])

    def test_early_exit(self):
        self.run.return_value = "false"
        self.assertEqual(lab.main([*self.native, "replay"]), 2)
        self.assertIn("exited", self.stderr.getvalue())
        self.assertEqual(self.removed(), [self.ids[0], *self.ids[:0:-1]])
        self.process.assert_called_with(["docker", "logs", "--tail", "40", self.ids[-1]],
                                        stdout=sys.stderr, stderr=sys.stderr, timeout=15)

    def test_never_ready(self):
        self.run.side_effect = ["true", sandbox.CommandError("unavailable")]
        with mock.patch.object(lab.time, "monotonic", side_effect=[0, 0, 0, 30, 30]):
            self.assertEqual(lab.main(["replay", *self.native]), 2)
        self.assertIn("/health/live", self.stderr.getvalue())
        self.assertEqual(self.removed(), [self.ids[0], *self.ids[:0:-1]])
        self.assertEqual(self.process.call_args.args[0][-3:], ["--tail", "40", self.ids[-1]])

    def test_exit_during_replay(self):
        self.run.side_effect = ["true", "", "", "false"]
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
            with self.subTest(action=action, status=status):
                self.process.return_value.returncode = status
                self.assertEqual(lab.main(["--output", "unused", action, "--url", "http://test"]), expected)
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
