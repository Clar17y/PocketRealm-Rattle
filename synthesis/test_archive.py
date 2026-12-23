"""Offline archive tests using disposable local histories."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from synthesis.archive import audit_new


DIGEST = sha256(b"source").hexdigest()


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q", "-b", "feature")

    def git(self, *args, data=None):
        return subprocess.run(["git", *args], cwd=self.root, input=data, capture_output=True,
                              check=True).stdout.decode().strip()

    def fixture(self, area="bridge", key="sources", value=None, *, existing=False):
        driver = f"{area}/lengths.py"
        name = "lengths" if area == "rotation" else "build"
        if value is None:
            value = {driver: DIGEST}
        files = {
            driver: b"source",
            f"{area}/README.md": b"scope",
            f"{area}/results/REPORT.md": b"report",
            f"{area}/results/{name}.json": json.dumps({key: value}).encode(),
            f"{area}/results/examples.json": b"[1,2]",
        }
        stream = bytearray()

        def commit(branch, mark, subject, parents=""):
            stream.extend((f"commit refs/heads/{branch}\nmark :{mark}\n"
                           f"committer Test <test@example.org> 100000000{mark} +0000\n"
                           f"data {len(subject)}\n{subject}\n{parents}").encode())

        commit("main", 1, "base")
        if existing:
            stream.extend(f"M 100644 inline {area}/results/REPORT.md\ndata 3\nold\n".encode())
        commit("study", 2, "study", "from :1\n")
        start = len(stream)
        for path, body in files.items():
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
            stream.extend(f"M 100644 inline {path}\ndata {len(body)}\n".encode() + body + b"\n")
        edits = stream[start:]
        commit("main", 3, "Study (#12)", "from :1\nmerge :2\n")
        stream.extend(edits)
        commit("feature", 4, "later work", "from :3\n")
        self.git("fast-import", "--quiet", data=stream + b"\ndone\n")
        return {area: dict(pr=12, title="Study", commit=self.git("rev-parse", "main"),
                           primary=None, additional=[name])}

    def test_bridge_on_feature_branch_and_drift(self):
        series = self.fixture()
        self.assertEqual(audit_new(self.root, series), (1, [], 1, 1))
        (self.root / "bridge/lengths.py").write_bytes(b"changed")
        self.assertEqual(audit_new(self.root, series), (1, ["bridge/lengths.py"], 1, 1))

    def test_rotation_and_archived_list(self):
        series = self.fixture("rotation", "driver_sha256", DIGEST)
        self.assertEqual(audit_new(self.root, series), (1, [], 1, 1))
        record = self.root / "rotation/results/examples.json"
        record.write_bytes(b"[1, 2]")
        with self.assertRaisesRegex(ValueError, "differs"):
            audit_new(self.root, series)
        record.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            audit_new(self.root, series)

    def test_invalid_driver(self):
        series = self.fixture("rotation", "driver_sha256", "0" * 64)
        with self.assertRaisesRegex(ValueError, "Recorded SHA-256 differs"):
            audit_new(self.root, series)

    def test_bridge_requires_sources(self):
        series = self.fixture(key="source_sha256")
        with self.assertRaisesRegex(ValueError, "source manifest"):
            audit_new(self.root, series)

    def test_wrong_study(self):
        series = self.fixture(existing=True)
        with self.assertRaisesRegex(ValueError, "did not introduce"):
            audit_new(self.root, series)

    def test_invalid_series_and_history(self):
        entry = self.fixture()["bridge"]
        for changes in [dict(pr=True), dict(pr=2), dict(commit="HEAD"),
                        dict(commit=self.git("rev-parse", "study")), dict(commit="a" * 40),
                        dict(primary="build"), dict(additional=["../build"]), dict(additional=[])]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                audit_new(self.root, {"bridge": entry | changes})
        with self.assertRaisesRegex(ValueError, "did not introduce"):
            audit_new(self.root, {"other": entry})

    def test_shallow_history(self):
        series = self.fixture()
        (self.root / ".git/shallow").write_bytes(self.git("rev-parse", "main^1").encode() + b"\n")
        with self.assertRaisesRegex(ValueError, "Full local history"):
            audit_new(self.root, series)

    def test_local_only(self):
        series = self.fixture("study", "source_sha256")
        with patch("subprocess.run", wraps=subprocess.run) as run:
            self.assertEqual(audit_new(self.root, series), (1, [], 1, 1))
        self.assertTrue(run.called)
        for call in run.call_args_list:
            env = call.kwargs["env"]
            self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "")
            self.assertEqual(env["GIT_NO_LAZY_FETCH"], "1")
            self.assertIn("--no-replace-objects", call.args[0])
