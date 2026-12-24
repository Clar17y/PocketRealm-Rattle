"""Check direct-hunt reports against frozen captures and synthetic identities."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.tactics.results import check


class HuntEvidence(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        game = "a"*64
        probes = {"tactics_replay": "b"*64, "shares_replay": "c"*64}
        entries = {}
        for name in check.EXPECTED:
            raw = (check.HERE / (name+".json")).read_bytes()
            (self.folder / (name+".json")).write_bytes(raw)
            entries[name] = dict(binary_sha256=probes.get(name, game), result_sha256=sha256(raw).hexdigest())
        self.plans = self.folder / "hunt-plans.json"
        self.plans.write_bytes((check.HERE / self.plans.name).read_bytes())
        self.coverage = "\n".join(check.coverage_table())
        self.report = self.folder / "REPORT.md"
        self.report.write_text(self.coverage, encoding="utf8")
        self.inputs = dict.fromkeys(check.SOURCES, "f"*64)
        self.inputs.update({f"existing/{i}.rt": "0"*64 for i in range(612-len(self.inputs))})
        self.build = dict(binary_sha256=game, probe_sha256=probes, observations=entries,
                          source_sha256=self.inputs, source_count=612)
        location = patch.object(check, "HERE", self.folder)
        location.start()
        self.addCleanup(location.stop)

    def test_distinct_binaries(self):
        check.verify_build(self.build)
        check.observations(self.build)
        for key in check.PROBES:
            with patch.dict(self.build["probe_sha256"], {key: "a"*64}), self.assertRaises(ValueError):
                check.verify_build(self.build)
        swapped = dict(zip(check.PROBES, reversed(list(self.build["probe_sha256"].values()))))
        with patch.dict(self.build, probe_sha256=swapped), self.assertRaisesRegex(ValueError, "tactics_replay"):
            check.verify_build(self.build)

    def test_inputs(self):
        self.assertEqual(len(check.ADDED), 24)
        for name in (*check.ADDED, "realm/rotations/src/lib.rt", "realm/app/src/study.rt"):
            with self.subTest(name=name), patch.dict(self.inputs), self.assertRaisesRegex(ValueError, "inputs"):
                self.inputs["other.rt"] = self.inputs.pop(name)
                check.verify_build(self.build)
        with patch.dict(self.build, source_count=611), self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "source differs"):
            check.verify_build(self.build, True)

    def test_transcript_identity_and_values(self):
        for name, original in check.EXPECTED.items():
            with self.subTest(name=name):
                path = self.folder / f"{name}.json"
                old = path.read_bytes()
                path.write_bytes(old + b" ")
                with self.assertRaisesRegex(ValueError, "recorded " + name):
                    check.observations(self.build)
                changed = dict(original)
                changed.pop(next(iter(changed)))
                raw = json.dumps(changed).encode()
                path.write_bytes(raw)
                entry = self.build["observations"][name]
                with patch.dict(entry, result_sha256=sha256(raw).hexdigest()), self.assertRaisesRegex(ValueError, name):
                    check.observations(self.build)
                path.write_bytes(old)

    def test_counts_with_the_same_total(self):
        battle = deepcopy(check.EXPECTED["tactics_replay"])
        battle["counts"]["victories"] -= 1
        battle["counts"]["draws"] += 1
        for data in [battle, dict(check.EXPECTED["tactics_replay"], compared=1)]:
            with self.assertRaisesRegex(ValueError, "tactics_replay"):
                check.evidence("tactics_replay", data)
        with self.assertRaisesRegex(ValueError, "shares_replay"):
            check.evidence("shares_replay", dict(check.EXPECTED["shares_replay"], originalRows=30019, localRows=3))
        with self.assertRaisesRegex(ValueError, "arrival_compare"):
            check.evidence("arrival_compare", check.TALENTS["arrival_compare"])

    def test_reference_and_coverage(self):
        for text in ("", self.coverage+"\n"+self.coverage, self.coverage.replace("1,124", "1,125")):
            self.report.write_text(text, encoding="utf8")
            with self.assertRaisesRegex(ValueError, "coverage"):
                check.observations(self.build)
        self.report.write_text(self.coverage, encoding="utf8")
        self.plans.write_text(json.dumps(dict(check.PLANS, rounds=130)), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "reference plans"):
            check.observations(self.build)


if __name__ == "__main__":
    unittest.main()
