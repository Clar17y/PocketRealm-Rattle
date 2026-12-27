"""Challenge rotation captures without running the game or the timing driver."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.rotations.results import check


class Recording(unittest.TestCase):
    def setUp(self):
        game, probe = "a"*64, "b"*64
        self.raw = {n: (check.HERE / (n+".json")).read_bytes() for n in check.EXPECTED}
        self.results = {
            n: dict(binary_sha256=probe if n in check.PROBES else game, result_sha256=sha256(data).hexdigest())
            for n, data in self.raw.items()
        }
        self.sources = dict.fromkeys(check.SOURCES, "c"*64)
        self.sources.update({f"more/{i}.rt": "f"*64 for i in range(check.SOURCE_COUNT - len(self.sources))})
        self.build = dict(binary_sha256=game, probe_sha256={"choice_replay": probe},
                          observations=self.results, source_sha256=self.sources, source_count=588)

    def test_transcript_owner(self):
        check.verify_build(self.build)
        for name in self.results:
            with patch.dict(self.results[name], binary_sha256="e"*64), self.assertRaises(ValueError):
                check.verify_build(self.build)
        with patch.dict(self.build, probe_sha256={"choice_replay": "a"*64}), self.assertRaises(ValueError):
            check.verify_build(self.build)
        del self.results["rotations_restart"]
        with self.assertRaises(ValueError):
            check.verify_build(self.build)

    def test_measured_inputs(self):
        self.assertEqual(len(check.ADDED), 17)
        for name in (*check.ADDED, "realm/talents/src/lib.rt", "realm/app/src/study.rt"):
            with self.subTest(name=name), patch.dict(self.sources), self.assertRaisesRegex(ValueError, "inputs"):
                self.sources["other.rt"] = self.sources.pop(name)
                check.verify_build(self.build)
        with patch.dict(self.build, source_count=587), self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "Recorded source differs"):
            check.verify_build(self.build, True)

    def test_resolver_evidence(self):
        for name, raw in self.raw.items():
            original = json.loads(raw)
            check.evidence(name, original)
            for field in original:
                with self.subTest(field=field), self.assertRaises(ValueError):
                    check.evidence(name, dict(original, **{field: None}))
            with self.assertRaises(ValueError):
                check.evidence(name, dict(original, unexpected=True))
        original = json.loads(self.raw["choice_replay"])
        changed = deepcopy(original)
        changed["branches"]["has_debuff"].reverse()
        for result in [changed, dict(original, compared=1), dict(original, rows=2749.0)]:
            with self.assertRaises(ValueError):
                check.evidence("choice_replay", result)

    def test_only_the_measured_game_keeps_its_plan(self):
        run = json.loads((check.HERE / "timing.json").read_bytes())
        check.validate(run)
        with self.assertRaisesRegex(ValueError, "process history"):
            check.validate(dict(run, binary_sha256="f"*64))

    def test_report_and_files(self):
        lines = check.coverage_table()
        with TemporaryDirectory() as tmp, patch.object(check, "HERE", Path(tmp)):
            for name, raw in self.raw.items():
                (Path(tmp) / (name+".json")).write_bytes(raw)
            report = Path(tmp) / "REPORT.md"
            report.write_text("\n".join(lines), encoding="utf8")
            check.observations(self.build)
            for changed in (lines+lines, lines[1:], lines[:-1], [lines[0], *reversed(lines[1:])]):
                with self.assertRaisesRegex(ValueError, "coverage"):
                    report.write_text("\n".join(changed), encoding="utf8")
                    check.observations(self.build)
            altered = self.raw["choice_replay"] + b" "
            (Path(tmp) / "choice_replay.json").write_bytes(altered)
            with self.assertRaisesRegex(ValueError, "recorded choice_replay"):
                check.observations(self.build)
            wrong = json.dumps(dict(check.EXPECTED["choice_replay"], actions=49)).encode()
            (Path(tmp) / "choice_replay.json").write_bytes(wrong)
            self.results["choice_replay"]["result_sha256"] = sha256(wrong).hexdigest()
            with self.assertRaisesRegex(ValueError, "choice_replay"):
                check.observations(self.build)


if __name__ == "__main__":
    unittest.main()
