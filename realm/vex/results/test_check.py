"""Offline controls for the trade manifest, six saved observations, the report and the timings."""
from copy import deepcopy
from hashlib import sha256
from itertools import count
import json
from pathlib import Path
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.vex.results import check
    from boss_stress import CAUGHT
from realm.field.results.check import read


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Trades(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        binaries = dict(zip((*check.PROBES, check.SECOND, *check.GAMES), "bcdeba"))
        cls.build = dict(binary_sha256="a"*64, probe_sha256={name: binaries[name]*64 for name in check.PROBES},
                         contract_commit=check.CONTRACT,
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=len(check.SOURCES), binary_bytes=2345678,
                         observations={name: dict(binary_sha256=letter*64, result_sha256=digest(check.HERE / f"{name}.json"))
                                       for name, letter in binaries.items()},
                         native_targets=60, native_tests=710, app_tests=250, added_faults=40, added_witnesses=35,
                         successful_builds=[dict(run="trial", revision="1"*40, wall_s=1.5, peak_kib=7),
                                            dict(run="last", revision="2"*40, wall_s=1234.5, peak_kib=7654321)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567,
                                           faults_refused=410))

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources, probes = self.build["source_sha256"], self.build["probe_sha256"]
        self.assertEqual((len(check.ADDED), len(sources)), (22, len(check.PRIOR) + 22))
        for path in (*check.ADDED, "realm/app/src/deliveries.rt", "realm/app/src/boss_log.rt", "realm/forge/src/lib.rt",
                     "realm/artisan/src/lib.rt", "realm/rest/src/lib.rt", "realm/checks/boss_stress.py"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(path)
                check.verify_build(self.build)
        for path in check.ADDED:
            wrong = {path: "0"*64, **{k: v for k, v in sources.items() if k != path}}
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(dict(self.build, source_sha256=wrong), verify_sources=True)
        # Another area of the same release adds a file, and the count has to follow.
        with patch.dict(sources, {"other.rt": "1"*64}):
            check.verify_build(dict(self.build, source_count=len(sources)))
            with self.assertRaisesRegex(ValueError, "inputs"):
                check.verify_build(self.build)
        for change in (dict(contract_commit="f"*40), dict(source_count=None), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256="b"*64), dict(observations=[]),
                       dict(probe_sha256=dict(probes, vex_forge="b"*64)), dict(probe_sha256=dict(probes, rank_replay="e"*64))):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                with patch.dict(record, binary_sha256="f"*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                with patch.dict(record, result_sha256="1"), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "vex_replay" if name == "vex_outfit" else "vex_outfit"
                with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                      self.assertRaisesRegex(ValueError, name)):
                    check.recorded.observations(self.build, check.HERE, check.evidence)
                with patch.dict(records), self.assertRaisesRegex(ValueError, "observations|vex_outfit"):
                    del records[name]
                    check.verify_build(self.build)
        with patch.dict(records, arrival_compare=records["vex_restart"]), self.assertRaisesRegex(ValueError, "observations"):
            check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("mail_restart", {})

    def test_changed_observations(self):
        def changes(value):
            """The value with one leaf changed, for each leaf."""
            if isinstance(value, dict):
                for key, item in value.items():
                    for wrong in changes(item):
                        yield value | {key: wrong}
                    yield {k: v for k, v in value.items() if k != key}
            elif isinstance(value, list):
                yield value[::-1] if value != value[::-1] else [*value, None]
            elif isinstance(value, str):
                yield value + "0"
            else:
                yield int(value) if type(value) is bool else value + 1
        for name in check.EXPECTED:
            for wrong in (*changes(read(name, check.HERE)), dict(read(name, check.HERE), csrf=token_hex(32))):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, wrong)

    def test_accounting(self):
        rules, worn, played = (read(name, check.HERE) for name in ("vex_replay", "vex_outfit", "vex_restart"))
        self.assertEqual(set(rules["refused"]), {
            "INVALID_EXCHANGE", "BACKPACK_FULL", "TARGET_REQUIRED", "NOT_FOUND", "ITEM_STASHED", "INVALID_TARGET",
            "AUGMENT_ALREADY_APPLIED", "INSUFFICIENT_GOLD", "INSUFFICIENT_ITEMS"})
        self.assertLess(sum(rules["refused"].values()), rules["counts"]["BUY"])
        # Each of these reasons also reached a player, and all three asked the same files of the original.
        self.assertLessEqual(set(rules["refused"]), set(played["refused"]))
        self.assertEqual(len({result["source_sha256"] for result in (rules, worn, played)}), 1)
        self.assertEqual((worn["largest"]["health"], worn["limits"]["health"]), (137, 137))
        self.assertEqual((played["kills"], len(played["bosses"])), (CAUGHT, 2))
        for boss in played["bosses"]:
            self.assertTrue(len(boss["trophies"]) == 3 and set(boss["trophies"]) <= {2, 3, 4})

    def test_report_table_and_figures(self):
        # The draft already states what does not depend on the build.
        draft = (check.HERE / "REPORT.md").read_text(encoding="utf8")
        check.check_report(draft, check.statements())
        lines, sentences = check.coverage_table(), check.statements() + check.figures(self.build)

        def observe(text, build=self.build):
            with patch.object(Path, "read_text", return_value="\n".join(text)):
                check.observations(build)
        with patch.object(check, "read", side_effect=lambda name, root: json.loads((root / f"{name}.json").read_bytes())):
            observe(lines + sentences)
            for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
                with self.assertRaisesRegex(ValueError, "coverage"):
                    observe(damaged + sentences)
            for sentence in sentences:
                for damaged in (sentences + [sentence], [s for s in sentences if s != sentence]):
                    with self.subTest(sentence=sentence), self.assertRaisesRegex(ValueError, "stale figure"):
                        observe(lines + damaged)
            full = self.build["verification"]
            for change in (dict(added_faults=41), dict(added_witnesses=34), dict(binary_bytes=2345679), dict(app_tests=251),
                           *(dict(verification=dict(full, **{key: full[key]+1})) for key in full)):
                with self.subTest(keys=list(change)), self.assertRaisesRegex(ValueError, "stale figure"):
                    observe(lines + sentences, self.build | change)


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        counts = [dict(page=20*n, guide=20*n, ranking=20*n, trade=20*n, start=20) for n in (2, 8, 32)]
        return dict(binary_sha256="a"*64, repeats=20, blades=20, sizes=[
            dict(members=n, saves_sha256=str(i)*64, counts=c, samples_ns={k: [next(time) for _ in range(v)] for k, v in c.items()})
            for i, (n, c) in enumerate(zip((2, 8, 32), counts))])

    def test_workload(self):
        self.assertEqual((check.bench.SIZES, check.bench.REPEATS, check.bench.BLADES), ((2, 8, 32), 20, 20))
        self.assertEqual(set(check.MODES), {*check.bench.PAGES, "trade", "start"})
        self.assertEqual(check.validate(self.recording()), ("a"*64, ["0"*64, "1"*64, "2"*64]))

    def test_timing_mutations(self):
        run = self.recording()
        size = run["sizes"][1]
        samples = size["samples_ns"]
        for target, changes in (
                (run, dict(binary_sha256="bad", repeats=19, blades=21, sizes=run["sizes"][::-1])),
                (run, dict(repeats=True, blades=None, sizes=run["sizes"][:2], extra=1)),
                (size, dict(members=9, saves_sha256="bad", counts=dict(size["counts"], page=161), samples_ns=[])),
                (size, dict(members=8.0, counts={}, samples_ns=dict(samples, extra=[1]), csrf=token_hex(32))),
                (samples, dict(page=samples["page"][1:], trade=samples["trade"] * 2, start=[0]*20, guide=[1.5]*160)),
                (samples, dict(page=[True]*160, trade=[2**63]*160, start=["1"]*20, ranking=None))):
            for key, value in changes.items():
                with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    check.validate(run)

    def test_repeat(self):
        first = self.recording()
        repeat = deepcopy(first)
        with self.assertRaisesRegex(ValueError, "duplicate timings"):
            check.table(first, repeat)
        for size in repeat["sizes"]:
            for times in size["samples_ns"].values():
                times[0] += 1
        lines = check.table(first, repeat)
        self.assertEqual(len(lines), 2 + 3*len(check.MODES))
        self.assertIn("| Vex's six offers, 2 members (ms) | 40 | 1.0000 | 1.0000 | 1.0000 | 1.0000 |", lines)
        for size in repeat["sizes"]:
            with patch.dict(size, saves_sha256="d"*64), self.assertRaisesRegex(ValueError, "saves on repeat"):
                check.table(first, repeat)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
