"""Local regression tests for source provenance and the two legacy readers."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from evidence.sources import audit

ROOT = Path(__file__).resolve().parents[1]
BODY = b"original\n\x00bytes"
DIGEST = sha256(BODY).hexdigest()


class HistoryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "repo"
        self.root.mkdir()
        self.git("init", "-q")

    def git(self, *args, data=None):
        return subprocess.run(["git", *args], cwd=self.root, input=data, capture_output=True,
                              check=True).stdout.decode().strip()

    def fixture(self, sources, names=("result.json",)):
        # Import exact bytes without depending on Git identity, hooks or newline settings.
        files = {"z": BODY, "lib/a": BODY}
        for name in names:
            files[name] = json.dumps({"samples": [1], "source_sha256": sources}).encode()
        commands = bytearray(b"commit refs/heads/sample\n"
                             b"committer Test <test@example.org> 1000000000 +0000\n"
                             b"data 0\n\ndeleteall\n")
        for name, content in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
            commands.extend(f"M 100644 inline {name}\ndata {len(content)}\n".encode() + content + b"\n")
        self.git("fast-import", "--quiet", "--force", data=commands + b"\ndone\n")
        return dict.fromkeys(names, self.git("rev-parse", "refs/heads/sample"))

    def test_drift_and_repeated_references(self):
        pins = self.fixture({"z": DIGEST, "lib/a": DIGEST}, ("one.json", "two.json"))
        self.assertEqual(audit(self.root, pins), (4, []))
        (self.root / "z").write_bytes(b"later")
        (self.root / "lib/a").unlink()
        self.assertEqual(audit(self.root, pins), (4, ["lib/a", "z"]))

    def test_altered_or_missing_result(self):
        pins = self.fixture({"z": DIGEST})
        result = self.root / "result.json"
        result.write_bytes(result.read_bytes().replace(b"[1]", b"[2]"))
        with self.assertRaisesRegex(ValueError, "differs"):
            audit(self.root, pins)
        result.unlink()
        with self.assertRaisesRegex(ValueError, "missing"):
            audit(self.root, pins)

    def test_bad_history(self):
        pins = self.fixture({"z": DIGEST})
        for pin in ["HEAD", "f" * 40, self.git("rev-parse", "sample^{tree}")]:
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                audit(self.root, {"result.json": pin})
        with self.assertRaisesRegex(ValueError, "Missing Git object"):
            audit(self.root, {"absent.json": pins["result.json"]})

    def test_bad_manifests(self):
        for sources in [{}, None, {"z": "A" * 64}, {"z": 123}, {"z": "abc"},
                        {"lib": DIGEST}, {"absent": DIGEST}, {"z": sha256(b"later").hexdigest()}]:
            with self.subTest(sources=sources):
                pins = self.fixture(sources)
                (self.root / "absent").write_bytes(BODY)
                (self.root / "z").write_bytes(b"later")
                with self.assertRaises(ValueError):
                    audit(self.root, pins)

    def test_historical_symlink_is_not_a_source(self):
        # The link points at another tracked file. Its blob bytes would also
        # match the recorded digest, so checking object type alone would pass.
        data = json.dumps({"source_sha256":{"link":sha256(b"z").hexdigest()}}).encode()
        lines = (b"commit refs/heads/link-test\ncommitter Test <test@example.org> 1000000000 +0000\n"
                 b"data 0\n\nM 100644 inline result.json\ndata "+str(len(data)).encode()+b"\n"+data+
                 b"\nM 100644 inline z\ndata 1\nx\nM 120000 inline link\ndata 1\nz\n\ndone\n")
        self.git("fast-import","--quiet",data=lines)
        (self.root / "result.json").write_bytes(data)
        pin = self.git("rev-parse","refs/heads/link-test")
        with self.assertRaisesRegex(ValueError, "regular Git blob"):
            audit(self.root, {"result.json":pin})

    def test_standalone_records_are_pinned_without_inflating_counts(self):
        pins = self.fixture({"z": DIGEST}, ("timing.json","build.json"))
        samples = {"timing.json":pins["timing.json"]}
        records = {"build.json":pins["build.json"]}
        self.assertEqual(audit(self.root,samples,records=records), (1,[]))
        with self.assertRaisesRegex(ValueError,"Conflicting"):
            audit(self.root,pins,records=records)
        (self.root / "build.json").write_text("{}")
        with self.assertRaisesRegex(ValueError,"differs"):
            audit(self.root,samples,records=records)

    def test_empty_input(self):
        self.assertEqual(audit(self.root, {}), (0, []))

    def test_unsafe_paths(self):
        for path in ["../outside", "/absolute", "a/../b", "C:/drive", r"a\b", "a\nb", ".git/config"]:
            with self.subTest(path=path):
                pins = self.fixture({path: DIGEST})
                with self.assertRaisesRegex(ValueError, "Unsafe"):
                    audit(self.root, pins)
                with self.assertRaisesRegex(ValueError, "Unsafe"):
                    audit(self.root, {path + ".json": pins["result.json"]})

    def test_escaping_link(self):
        pins = self.fixture({"lib/a": DIGEST})
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "a").write_bytes(BODY)
        link = self.root / "lib"
        (link / "a").unlink()
        link.rmdir()
        try:
            link.symlink_to(outside, target_is_directory=True)
        except OSError as error:
            if getattr(error, "winerror", None) not in (5, 1314):
                raise
            # Restricted Windows accounts cannot create links. Simulate resolution only.
            resolve = Path.resolve

            def redirected(path, strict=False):
                if path == link / "a":
                    return outside / "a"
                return resolve(path, strict=strict)

            with patch.object(Path, "resolve", redirected), self.assertRaisesRegex(ValueError, "escapes"):
                audit(self.root, pins)
            return
        with self.assertRaisesRegex(ValueError, "escapes"):
            audit(self.root, pins)


class ReaderTests(unittest.TestCase):
    def test_readers(self):
        for folder in ("regen", "raid"):
            with self.subTest(folder=folder), TemporaryDirectory() as temp:
                root = Path(temp)
                results = root / folder / "results"
                results.mkdir(parents=True)
                original = ROOT / folder / "results"
                reader = shutil.copy(original / "check.py", results)
                data = json.loads((original / "samples.json").read_bytes())
                sources = data["source_sha256"]
                for name in sources:
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(BODY)
                    sources[name] = DIGEST
                sample = results / "custom.json"
                sample.write_text(json.dumps(data), encoding="utf-8")

                def read(strict=False, success=True):
                    command = [sys.executable, "-B", reader, sample]
                    if strict:
                        command.append("--verify-sources")
                    result = subprocess.run(command, capture_output=True, text=True)
                    self.assertEqual(result.returncode == 0, success, result.stderr)
                    return result.stdout

                expected = read()
                self.assertIn("shuffled", expected)
                self.assertEqual(read(strict=True), expected)
                first = next(iter(sources))
                (root / first).write_bytes(b"later")
                self.assertEqual(read(), expected)
                read(strict=True, success=False)
                (root / first).write_bytes(BODY)
                for bad in [{**sources, first: "G" * 64}, {**sources, first: None},
                            {**sources, "extra": DIGEST}, {k: v for k, v in sources.items() if k != first}]:
                    data["source_sha256"] = bad
                    sample.write_text(json.dumps(data), encoding="utf-8")
                    for strict in (False, True):
                        read(strict=strict, success=False)
