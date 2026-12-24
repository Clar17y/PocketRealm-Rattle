"""Check source and executable bindings and the exact reward transcripts offline."""
from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.rewards.results import check


def identity():
    records = {}
    for name in ("reward_replay", "reward_restart", "arrival_compare"):
        raw = (check.HERE / f"{name}.json").read_bytes()
        records[name] = dict(binary_sha256=("b" if name == "reward_replay" else "a")*64,
                             result_sha256=sha256(raw).hexdigest())
    manifest = dict.fromkeys(check.SOURCES, "c"*64)
    manifest.update({f"prior/{i}.rt": "d"*64 for i in range(773 - len(manifest))})
    return dict(binary_sha256="a"*64, probe_sha256={"reward_replay": "b"*64},
                source_sha256=manifest, source_count=773, observations=records)


class Rewards(unittest.TestCase):
    def test_required_sources(self):
        build = identity()
        check.verify_build(build)
        sources = build["source_sha256"]
        self.assertEqual(len(set(check.ADDED) - set(check.PRIOR)), 15)
        for name in (*check.ADDED, "resources/src/lib.rt", "resources/src/tests.rt",
                     "realm/app/src/profile.rt", "realm/badges/src/data.rt",
                     "realm/checks/fortune-reference.mjs", "realm/checks/arrival_compare.py"):
            with self.subTest(name=name), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(name)
                check.verify_build(build)
        with patch.dict(build, source_count=758), self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build(build)

    def test_source_bytes(self):
        build = identity()
        wrong = sha256((check.REALM / "rewards/src/lib.rt").read_bytes()).hexdigest()
        for name in ("resources/src/lib.rt", "realm/rewards/probe/proofs/Lib.antt",
                     "realm/app/src/attribute_awards.rt", "realm/checks/reward_restart.py"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                # Check the substituted digest before reaching any synthetic inputs.
                sources = {name: wrong}
                for path, digest in build["source_sha256"].items():
                    sources.setdefault(path, digest)
                check.verify_build(dict(build, source_sha256=sources), verify_sources=True)

    def test_executables_and_observations(self):
        build = identity()
        records = build["observations"]
        check.recorded.observations(build, check.HERE, check.evidence)
        for name, record in records.items():
            swapped = "a" if name == "reward_replay" else "b"
            with patch.dict(record, binary_sha256=swapped*64), self.assertRaisesRegex(ValueError, name):
                check.verify_build(build)
            other = "reward_restart" if name == "arrival_compare" else "arrival_compare"
            with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                  self.assertRaisesRegex(ValueError, name)):
                check.recorded.observations(build, check.HERE, check.evidence)
        for change in (dict(binary_sha256="f"*64), dict(probe_sha256={"reward_replay": "f"*64}),
                       dict(probe_sha256={"reward_replay": "a"*64}), dict(probe_sha256={"badge_replay": "b"*64})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check.verify_build(dict(build, **change))

    def test_same_totals_wrong_outcomes(self):
        for name, changes in {
            "reward_replay": [
                ("verbs", dict(BASIS=333, ALLOC=503)), ("local", dict(BASIS=92, ALLOC=123)),
                ("errors", dict(INSUFFICIENT_ATTRIBUTE_POINTS=87, INVALID_STATE=105)),
                ("earned", 55), ("limit", 159), ("compared", 1), ("negativeControls", 40),
                ("wrong_sha256", check.EXPECTED["reward_replay"]["output_sha256"])],
            "reward_restart": [
                ("projected_points", dict(named=2, trip=4)), ("negative_saves", 24),
                ("http", False), ("saves_sha256", "f"*64)],
            "arrival_compare": [("replay_sha256", "a"*64), ("replayed", False), ("revision", "0"*40)],
        }.items():
            for key, value in changes:
                data = check.EXPECTED[name].copy()
                data[key] = data[key] | value if isinstance(value, dict) else value
                with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, data)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("badge_restart", {})

    def test_report_coverage(self):
        lines = check.coverage_table()
        build = identity()
        with patch.object(Path, "read_text", return_value="\n".join(lines)):
            check.observations(build)
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with (patch.object(Path, "read_text", return_value="\n".join(damaged)),
                  self.assertRaisesRegex(ValueError, "coverage")):
                check.observations(build)
        with patch.object(check, "OUTINGS", "f"*64), self.assertRaisesRegex(ValueError, "outings record"):
            check.observations(build)
        read = check.read
        for key in ("binary_sha256", "script_sha256"):
            changed = lambda name, root: read(name, root) | ({key: "f"*64} if name == "outings" else {})
            with (self.subTest(key=key), patch.object(check, "read", changed),
                  self.assertRaisesRegex(ValueError, "outings record")):
                check.observations(build)


if __name__ == "__main__":
    unittest.main()
