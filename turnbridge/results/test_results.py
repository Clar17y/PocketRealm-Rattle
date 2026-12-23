"""Exercise the offline reader against copies of the recorded results."""

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import check


class ResultsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name in ("build", "comparison", "outage", "vitest", "timing", "repeat"):
            path = check.RESULTS_DIR / f"{name}.json"
            (self.folder / path.name).write_bytes(path.read_bytes())

    def reject(self, name, keys, value):
        path = self.folder / f"{name}.json"
        original = path.read_bytes()
        data = target = json.loads(original)
        for key in keys[:-1]:
            target = target[key]
        target[keys[-1]] = value
        path.write_text(json.dumps(data), encoding="utf-8")
        with self.subTest(name=name, keys=keys), self.assertRaises(check.ValidationError):
            check.check_results(self.folder)
        path.write_bytes(original)

    def test_saved_results_read_only_named_files(self):
        (self.folder / "report.md").write_text("Report")
        (self.folder / "other.json").write_text("unrelated")
        comp, summaries = check.check_results(self.folder)
        self.assertEqual(comp["acceptedWrites"], 11)
        self.assertEqual(set(summaries), {"timing.json", "repeat.json"})

    def test_worker_and_receipt_links(self):
        for name in ("timing", "repeat"):
            self.reject(name, ["worker_sha256"], "0" * 64)
            for phase in ("fresh", "warm"):
                self.reject(name, [phase, "runs", 0, "receipt_sha256"], "0" * 64)

    def test_comparison(self):
        self.reject("comparison", ["serviceSha256"], "0" * 64)
        self.reject("comparison", ["observed", "free", "responses", 0, "ok", "currentTurns"], 99)
        self.reject("comparison", ["acceptedWrites"], 12)
        self.reject("comparison", ["serviceCalls", 1], 30)
        self.reject("comparison", ["bulk", "outputSha256"], "0" * 64)
        self.reject("comparison", ["mismatches"], False)

    def test_outage_matrix(self):
        rows = json.loads((self.folder / "outage.json").read_bytes())
        with self.assertRaises(check.ValidationError):
            check.validate_outage(rows[:-1])
        self.reject("outage", [0], rows[4])
        self.reject("outage", [1, "afterRetry"], 7)
        self.reject("outage", [2, "accepted"], False)
        self.reject("outage", [5, "counts", 4], 0)
        self.reject("outage", [7, "stored"], 10)

    def test_vitest(self):
        for mode in ("replacement", "persistent"):
            self.reject("vitest", [mode, "originalCalculatorStaged"], True)
            self.reject("vitest", [mode, "nativeEvidence", "turnCalculator.test.ts", 0], 6)
        self.reject("vitest", ["baseline", "suites", "turnBankService.test.ts", "failed"], False)

    def test_controls_and_attempts(self):
        self.reject("build", ["faults", 0], "unknown")
        self.reject("build", ["without_witness", 0], "champion-rate")
        self.reject("build", ["attempts", -1, "result"], "failed")
        self.reject("build", ["attempts", 1, "link_s"], True)

    def test_source_manifest(self):
        path = self.folder / "build.json"
        sources = json.loads(path.read_bytes())["source_sha256"]
        digest = sources.pop(".bazelversion")
        for name in ("../escape", "turnbridge/results/check.py", "README.md"):
            with self.subTest(name=name), self.assertRaises(check.ValidationError):
                check.validate_sources({**sources, name: digest}, self.folder, False)
        path.write_text(path.read_text(encoding="utf-8").replace(
            '"source_sha256": {', '"source_sha256": {".bazelversion": "duplicate",'
        ), encoding="utf-8")
        with self.assertRaisesRegex(check.ValidationError, "Duplicate JSON key"):
            check.check_results(self.folder)

    def test_optional_source_verification(self):
        root = self.folder / "checkout"
        for name in check.SOURCE_PATHS:
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"test input")
        digest = hashlib.sha256(b"test input").hexdigest()
        sources = dict.fromkeys(check.SOURCE_PATHS, digest)
        check.validate_sources(sources, root, True)
        (root / "accrual/src/lib.rt").write_bytes(b"changed")
        check.validate_sources(sources, root, False)
        with self.assertRaisesRegex(check.ValidationError, "accrual/src/lib.rt"):
            check.validate_sources(sources, root, True)
