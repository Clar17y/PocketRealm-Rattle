"""Check recipe alignment, retained quantities, source identity and report drift."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.smith.results import check


class EquipmentEvidence(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        capture = {}
        for key in check.EXPECTED:
            raw = (check.HERE / f"{key}.json").read_bytes()
            (self.folder / f"{key}.json").write_bytes(raw)
            capture[key] = dict(binary_sha256=("b" if key in check.PROBES else "a")*64,
                                result_sha256=sha256(raw).hexdigest())
        self.report = self.folder / "REPORT.md"
        self.table = "\n".join(check.coverage_table())
        self.report.write_text(self.table, encoding="utf8")
        manifest = dict.fromkeys(check.SOURCES, "d"*64)
        manifest.update({f"prior/{i}.rt": "c"*64 for i in range(check.SOURCE_COUNT - len(manifest))})
        self.record = dict(binary_sha256="a"*64, probe_sha256={"smith_replay": "b"*64},
                           observations=capture, source_sha256=manifest, source_count=check.SOURCE_COUNT)
        context = patch.object(check, "HERE", self.folder)
        context.start()
        self.addCleanup(context.stop)

    def test_manifest(self):
        check.verify_build(self.record)
        check.observations(self.record)
        sources = self.record["source_sha256"]
        for target in (*check.ADDED, "realm/app/src/rack.rt", "realm/app/src/attire.rt"):
            with self.subTest(target=target), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(target)
                check.verify_build(self.record)
        with self.assertRaisesRegex(ValueError, "source differs"):
            check.verify_build(self.record, True)

    def test_program_and_byte_identity(self):
        for name, entry in self.record["observations"].items():
            with self.subTest(name=name), patch.dict(entry, binary_sha256="d"*64), self.assertRaisesRegex(ValueError, name):
                check.verify_build(self.record)
            path = self.folder / f"{name}.json"
            data = path.read_bytes()
            path.write_bytes(data + b" ")
            with self.assertRaisesRegex(ValueError, "recorded " + name):
                check.observations(self.record)
            path.write_bytes(data)

    def test_consistent_counts_can_still_be_wrong(self):
        cases = deepcopy(check.EXPECTED)
        cases["smith_replay"]["counts"].update(rare=4005, epic=3425)
        cases["smith_restart"]["planned"].update(orders=13, pieces=24)
        cases["arrival_compare"] = check.WORKSHOP["arrival_compare"]
        for name, change in cases.items():
            path = self.folder / f"{name}.json"
            raw = path.read_bytes()
            new = json.dumps(change).encode()
            path.write_bytes(new)
            entry = self.record["observations"][name]
            with patch.dict(entry, result_sha256=sha256(new).hexdigest()), self.assertRaisesRegex(ValueError, name):
                check.observations(self.record)
            path.write_bytes(raw)

    def test_report(self):
        for text in ("", self.table+"\n"+self.table, self.table.replace("12,074", "12,075")):
            self.report.write_text(text, encoding="utf8")
            with self.assertRaisesRegex(ValueError, "coverage"):
                check.observations(self.record)


if __name__ == "__main__":
    unittest.main()
