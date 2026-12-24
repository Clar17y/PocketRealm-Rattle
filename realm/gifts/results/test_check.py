"""Exercise the gift reader against saved captures and substituted evidence."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.gifts.results import check


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def identity():
    # Borrow only the older manifest's path names. The game sources have changed since then.
    earlier = json.loads((check.REALM / "tokens/results/build.json").read_bytes())["source_sha256"]
    sources = {path: digest(check.REALM.parent / path) for path in sorted(earlier.keys() | set(check.SOURCES))}
    records = {}
    for name in ("gift_replay", "gift_restart", "arrival_compare"):
        records[name] = dict(binary_sha256=("b" if name == "gift_replay" else "a")*64,
                             result_sha256=digest(check.HERE / f"{name}.json"))
    return dict(binary_sha256="a"*64, probe_sha256={"gift_replay": "b"*64},
                contract_commit="93af20ff27a3a3f8638d6c47f72e45fb1a242e5d",
                source_sha256=sources, source_count=791, observations=records)


class Gifts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = identity()

    def test_required_sources(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        self.assertEqual(len(set(check.ADDED) - set(check.PRIOR)), 18)
        for name in (*check.ADDED, "realm/rewards/probe/proofs/Lib.antt", "realm/app/src/attribute_awards.rt",
                     "realm/styles/src/lib.rt", "realm/outfit/src/lib.rt", "realm/checks/arrival_compare.py"):
            with self.subTest(name=name), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(name)
                check.verify_build(self.build)
        for change in (dict(source_count=773), dict(contract_commit="f"*40), dict(native_tests=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_source_bytes(self):
        sources = self.build["source_sha256"]
        for name in check.ADDED:
            # Check the replaced input first, keeping the real path set.
            wrong = {name: sources["realm/rewards/src/lib.rt"]}
            wrong.update((k, v) for k, v in sources.items() if k != name)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                check.verify_build(dict(self.build, source_sha256=wrong), verify_sources=True)

    def test_executables_and_captures(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            swapped = "a" if name == "gift_replay" else "b"
            with patch.dict(record, binary_sha256=swapped*64), self.assertRaisesRegex(ValueError, name):
                check.verify_build(self.build)
            other = "gift_restart" if name == "arrival_compare" else "arrival_compare"
            with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                  self.assertRaisesRegex(ValueError, name)):
                check.recorded.observations(self.build, check.HERE, check.evidence)
        for change in (dict(binary_sha256="f"*64), dict(probe_sha256={"gift_replay": "f"*64}),
                       dict(probe_sha256={"gift_replay": "a"*64}), dict(probe_sha256={"reward_replay": "b"*64}),
                       dict(observations={k: v for k, v in records.items() if k != "gift_restart"})):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_equal_totals_wrong_identity(self):
        replay = check.EXPECTED["gift_replay"]
        bounds = replay["bounds"]
        for stat, pieces in bounds["examples"].items():
            self.assertEqual(sum(p["total"] for p in pieces), bounds["mixed"][stat])
            wrong = deepcopy(pieces)
            wrong[0]["kind"], wrong[1]["kind"] = wrong[1]["kind"], wrong[0]["kind"]
            examples = dict(bounds["examples"], **{stat: wrong})
            with self.subTest(stat=stat), self.assertRaisesRegex(ValueError, "gift_replay"):
                check.evidence("gift_replay", dict(replay, bounds=dict(bounds, examples=examples)))
        for key in ("verbs", "refused"):
            counts = replay[key]
            swapped = dict(counts, GET=counts["ID"], ID=counts["GET"])
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "gift_replay"):
                check.evidence("gift_replay", dict(replay, **{key: swapped}))

    def test_reject_changed_observations(self):
        for name, changes in {
            "gift_replay": {
                "rows": 8545, "compared": 1, "negativeControls": 19, "revision": "f"*40,
                "claims.definitions_sha256": "d"*64, "claims.slots": 10, "claims.families": 18,
                "claims.capacity": 25, "claims.after": 42, "bounds.mixed.armor": 249,
                "bounds.mixed.health": 129, "bounds.mixed.critDamage": 344, "bounds.exceeds": [],
                "bounds.repeatedStatCases": 667, "bounds.hpWithGear": 1014, "bounds.hpWithoutGear": 899,
                "bounds.includingUnconfirmedVex.withVex.health": 115, "bounds.includingUnconfirmedVex.kinds": [137],
                "bounds.scope": "", "source_sha256": "a"*64, "coverage_sha256": "b"*64,
                "output_sha256": "c"*64, "input_sha256": "d"*64, "wrong_sha256": "e"*64},
            "gift_restart": {
                "award": 57, "item": "Ratcatcher's Gloves #1000001725", "durability_hundredths": 20000,
                "hits_taken": 8, "http": False, "forecast_posts": 15, "negative_saves": 39,
                "supplied": ["hunt", "hunt"], "saves_sha256": "f"*64},
            "arrival_compare": {"games": 1, "replayed": 1, "replay_sha256": "d"*64},
        }.items():
            for path, value in changes.items():
                data = deepcopy(check.EXPECTED[name])
                target = data
                *parents, key = path.split(".")
                for parent in parents:
                    target = target[parent]
                target[key] = value
                with self.subTest(name=name, path=path), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, data)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("reward_restart", {})

    def test_report_coverage(self):
        lines = check.coverage_table()
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with (patch.object(Path, "read_text", return_value="\n".join(damaged)),
                  self.assertRaisesRegex(ValueError, "coverage")):
                check.observations(self.build)

    def test_release_and_collection_records(self):
        # The Friends tests cover the rules shared by every release record.
        build = check.read("build", check.HERE)
        check.observations(build)
        for name in ("RELEASE", "COLLECTION"):
            with patch.object(check, name, "0"*64), self.assertRaisesRegex(ValueError, name.lower() + " record"):
                check.observations(build)
        read = check.read
        for key in ("binary_sha256", "script_sha256"):
            changed = lambda name, root: read(name, root) | ({key: "f"*64} if name == "collection" else {})
            with (self.subTest(key=key), patch.object(check, "read", changed),
                  self.assertRaisesRegex(ValueError, "collection record")):
                check.observations(build)

    def test_changed_page_digest(self):
        """One campaign also hashes its pages. Only that digest may differ, and the report must name it."""
        build, record = check.read("build", check.HERE), check.read("release", check.HERE)
        report = (check.HERE / "REPORT.md").read_text(encoding="utf8")

        def verify(report, **change):
            raw = json.dumps(record | change).encode()
            check.release.verify(raw, sha256(raw).hexdigest(), build, report)

        verify(report)
        replays, pages = record["replay_sha256"], record["page_sha256"]
        self.assertEqual(list(pages), ["arrival_compare"])
        recorded = replays | {"arrival_compare": digest(check.HERE / "arrival_compare.json")}
        page = check.EXPECTED["arrival_compare"]["replay_sha256"]
        # No area has recorded these pages. A later one may have recorded the released pages.
        fresh = (check.HERE / "arrival_compare.json").read_bytes().replace(page.encode(), b"a"*64)
        repainted = replays | {"arrival_compare": sha256(fresh).hexdigest()}
        verify(report, replay_sha256=repainted, page_sha256={"arrival_compare": "a"*64})
        for change, label in [
            (dict(replay_sha256=repainted, page_sha256={}), "release arrival_compare"),
            (dict(page_sha256={"arrival_compare": "a"*64}), "release arrival_compare"),
            (dict(replay_sha256=replays | {"gift_restart": "a"*64}), "release gift_restart"),
            # A listed campaign must belong to this area and have a page digest that changed.
            (dict(replay_sha256=recorded, page_sha256={"arrival_compare": page}), "release arrival_compare"),
            (dict(page_sha256=pages | {"gift_restart": "a"*64}), "release gift_restart"),
            (dict(page_sha256=pages | {"site_compare": "a"*64}), "release pages"),
            (dict(page_sha256={"arrival_compare": "a"*63}), "release pages"),
        ]:
            with self.subTest(change=change.keys(), label=label), self.assertRaisesRegex(ValueError, label):
                verify(report, **change)
        with self.assertRaisesRegex(ValueError, "lacks `arrival_compare`"):
            verify(report.replace("`arrival_compare`", "another campaign"))


if __name__ == "__main__":
    unittest.main()
