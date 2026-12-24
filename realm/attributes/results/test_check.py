"""Character evidence checks with real observations and synthetic builds and timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.attributes.results import check

GAME = "a"*64
PROBES = ("attributes_replay", "duels_replay", "formation_replay", "fortune_replay")
GAMES = ("build_compare", "build_restart")


def timings(scale=1):
    history = check.attribute_bench.schedule()[2]
    processes = []
    for i in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = (16*(i-1) + cycle-4)*scale*10**6
            rows.append(dict(cycle=cycle, allocate=ns, character=2*ns))
        processes.append(dict(history, process=i, ready_ns=100, first_character_ns=200, elapsed_ns=50*10**9,
                              peak_kib=1000+i, responses_sha256="b"*64, samples_ns=rows))
    return dict(binary_sha256=GAME, warmups=4, processes=processes)


class Timings(unittest.TestCase):
    def test_character_pair(self):
        first, repeat = timings(), timings(2)
        samples, _ = check.validate(first)
        self.assertEqual(tuple(samples), ("allocate", "character", "ready_ns", "first_character_ns",
                                          "elapsed_ns", "peak_kib"))
        lines = check.table(first, repeat)
        self.assertIn("128 | 64.5000 | 122.0000 | 129.0000 | 244.0000", lines[2])
        self.assertIn("128 | 129.0000 | 244.0000 | 258.0000 | 488.0000", lines[3])
        for group in repeat["processes"]:
            group["responses_sha256"] = "c"*64
        with self.assertRaisesRegex(ValueError, "responses on repeat"):
            check.table(first, repeat)

    def test_final_allocation(self):
        run = timings()
        last = run["processes"][-1]
        for change in (dict(process=9), dict(final_attributes=False), dict(final_rev=56),
                       dict(final_stats=[9, 3, 3, 3, 4, 12]), dict(counts=dict(last["counts"], spent=28)),
                       dict(saves_sha256=last["save_sha256"]), dict(first_character_ns=last["ready_ns"])):
            with self.subTest(change=change), patch.dict(last, change), self.assertRaises(ValueError):
                check.validate(run)
        row = last["samples_ns"][-1]
        row["allocate"] = row.pop("allocate")
        with self.assertRaisesRegex(ValueError, "request order"):
            check.validate(run)


class Evidence(unittest.TestCase):
    def setUp(self):
        probes = {name: str(i)*64 for i, name in enumerate(PROBES, 1)}
        entries = {}
        for name in (*PROBES, *GAMES):
            raw = (check.HERE / f"{name}.json").read_bytes()
            entries[name] = dict(binary_sha256=probes.get(name, GAME), result_sha256=sha256(raw).hexdigest())
        self.build = dict(binary_sha256=GAME, probe_sha256=probes, observations=entries,
                          source_count=len(check.SOURCES), source_sha256=dict.fromkeys(check.SOURCES, "f"*64))
        self.enterContext(patch.object(check, "SOURCE_COUNT", len(check.SOURCES)))

    def test_bindings(self):
        self.assertEqual((check.PROBES, check.GAMES), (PROBES, GAMES))
        check.verify_build(self.build)
        check.observations(self.build)
        probes = self.build["probe_sha256"]
        entries = self.build["observations"]
        for name, entry in entries.items():
            other = GAME if name in PROBES else probes["attributes_replay"]
            with self.subTest(name=name), patch.dict(entry, binary_sha256=other), self.assertRaises(ValueError):
                check.verify_build(self.build)
            with patch.dict(entry, result_sha256="0"*64), self.assertRaisesRegex(ValueError, "recorded " + name):
                check.observations(self.build)
        duplicate = probes["duels_replay"]
        with patch.dict(probes, formation_replay=duplicate), \
                patch.dict(entries["formation_replay"], binary_sha256=duplicate), \
                self.assertRaisesRegex(ValueError, "distinct probes"):
            check.verify_build(self.build)

    def test_sources(self):
        with patch.object(Path, "read_bytes", return_value=b"changed source") as read, \
                patch.object(Path, "is_file", return_value=True):
            check.verify_build(self.build)
            read.assert_not_called()
            with self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        for path in ("realm/app/src/profile.rt", "realm/checks/attribute_bench.py", "realm/roster/src/data.rt"):
            with patch.dict(sources), self.assertRaises(ValueError):
                sources["unrelated.py"] = sources.pop(path)
                check.verify_build(self.build)

    def test_rebound_observations(self):
        # Recompute the outer hash so only the independent transcript checks can fail.
        read_bytes = Path.read_bytes
        for name, change in (
            ("attributes_replay", dict(smoke=True)), ("attributes_replay", dict(compared=1)),
            ("attributes_replay", dict(originalRows=116073, localRows=28)),
            ("duels_replay", dict(compared=False)), ("duels_replay", dict(output_sha256="e"*64)),
            ("formation_replay", dict(sizes=[17, 884, 955, 883, 882])),
            ("fortune_replay", dict(boundaryPairs=420.0)), ("fortune_replay", dict(cacheCalls=524)),
            ("build_compare", dict(replayed=False)), ("build_compare", dict(sample=True)),
            ("build_compare", dict(input_sha256="e"*64)), ("build_restart", dict(rejected=31)),
        ):
            raw = json.dumps(dict(check.read(name, check.HERE), **change)).encode()
            entry = self.build["observations"][name]
            with self.subTest(name=name, change=change), patch.dict(entry, result_sha256=sha256(raw).hexdigest()), \
                    patch.object(Path, "read_bytes", lambda p: raw if p.stem == name else read_bytes(p)), \
                    self.assertRaisesRegex(ValueError, "^" + name + " "):
                check.observations(self.build)

    def test_coverage(self):
        for name in (*PROBES, *GAMES):
            data = check.read(name, check.HERE)
            for key in data:
                with self.subTest(name=name, missing=key), self.assertRaises(ValueError):
                    check.evidence(name, {k: v for k, v in data.items() if k != key})
        for name, key, a, b in (("duels_replay", "counts", "hunts", "elite"),
                                ("formation_replay", "counts", "clears", "partialLosses"),
                                ("build_compare", "points_spent", "evasion", "strength"),
                                ("build_compare", "accepted", "allocate", "recover")):
            data = check.read(name, check.HERE)
            data[key][a] -= 1
            data[key][b] += 1
            with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                check.evidence(name, data)
        for field, value in ((1, 9), (2, True), (3, 123)):
            data = check.read("build_restart", check.HERE)
            data["fights"][-1][field] = value
            with self.assertRaisesRegex(ValueError, "fights"):
                check.evidence("build_restart", data)

    def test_report(self):
        files = dict(build=self.build, timing=timings(), repeat=timings(2))
        report = "\n".join(check.table(files["timing"], files["repeat"]))
        read_bytes = Path.read_bytes

        def read(path):
            return json.dumps(files[path.stem]).encode() if path.stem in files else read_bytes(path)

        with patch.object(sys, "argv", ["check.py"]), patch.object(Path, "read_bytes", read), \
                patch.object(Path, "read_text", return_value=report) as text, patch("builtins.print") as output:
            check.main()
            self.assertEqual(output.call_args.args, tuple(report.splitlines()))
            text.return_value = report.replace("64.5000", "64.0000")
            with self.assertRaisesRegex(ValueError, "stale timings"):
                check.main()


if __name__ == "__main__":
    unittest.main()
