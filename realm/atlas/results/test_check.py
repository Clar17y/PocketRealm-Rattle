"""Offline checks against the compact atlas records and synthetic HTTP timings."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.atlas.results import check


ACTIONS = ("outward", "travel-log", "return", "map")
GAME = "a"*64


def timings(scale=1):
    history = check.world_bench.schedule()[2]
    processes = []
    for i in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = (16*(i-1) + cycle-4)*scale*10**6
            rows.append(dict(cycle=cycle, **{key: ns*j for j, key in enumerate(ACTIONS, 1)}))
        processes.append(dict(process=i, **deepcopy(history), ready_ns=100, first_map_ns=200,
                              peak_kib=1000+i, elapsed_ns=50*10**9, responses_sha256="b"*64, samples_ns=rows))
    return dict(binary_sha256=GAME, warmups=4, processes=processes)


class Timings(unittest.TestCase):
    def test_table(self):
        lines = check.table(timings(), timings(2))
        self.assertEqual(tuple(check.MODES), ACTIONS)
        self.assertEqual(lines[2:6], [
            "| Paid departure (ms) | 128 | 64.5000 | 122.0000 | 129.0000 | 244.0000 |",
            "| Travel log (ms) | 128 | 129.0000 | 244.0000 | 258.0000 | 488.0000 |",
            "| Free return (ms) | 128 | 193.5000 | 366.0000 | 387.0000 | 732.0000 |",
            "| Map (ms) | 128 | 258.0000 | 488.0000 | 516.0000 | 976.0000 |",
        ])
        self.assertEqual(lines[7], "| First map response (ms) | 8 | 0.0002 | 0.0002 | 0.0002 | 0.0002 |")
        self.assertEqual(lines[-1], "| Server peak (KiB) | 8 | 1004.5 | 1008 | 1004.5 | 1008 |")

    def test_process_history_and_order(self):
        good = timings()
        for change in (
            lambda p: p.pop(), lambda p: p.reverse(), lambda p: p[0].update(process=True),
            lambda p: p[0].update(final_previous=8), lambda p: p[0].pop("final_home"),
            lambda p: p[0]["counts"].update(spent=6500.0), lambda p: p[0].update(failures=1),
            lambda p: p[0].update(ready_ns=200), lambda p: p[0]["samples_ns"].pop(),
            lambda p: p[0]["samples_ns"].reverse(), lambda p: p[0]["samples_ns"][0].update(cycle=4),
            lambda p: p[0]["samples_ns"][0].pop("map"),
            lambda p: p[0]["samples_ns"][0].update(outward=p[0]["samples_ns"][0].pop("outward")),
        ):
            bad = deepcopy(good)
            change(bad["processes"])
            with self.assertRaises(ValueError):
                check.validate(bad)

        group = good["processes"][0]
        group["elapsed_ns"] = group["first_map_ns"] + sum(row[k] for row in group["samples_ns"] for k in ACTIONS)
        with self.assertRaisesRegex(ValueError, "elapsed"):
            check.validate(good)

    def test_numeric_types_and_bounds(self):
        run = timings()
        group = run["processes"][0]
        for key in (*check.METRICS, "cycle", *ACTIONS):
            target = group if key in check.METRICS else group["samples_ns"][0]
            for value in (True, 0, -1, 5.0, "1", 2**63):
                with self.subTest(key=key, value=value), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    check.validate(run)

    def test_pairing(self):
        a, b = timings(), timings(2)
        for other in (a, dict(b, warmups=3), dict(b, warmups=4.0), dict(b, binary_sha256="c"*64)):
            with self.assertRaises(ValueError):
                check.table(a, other)
        for key in ("save_sha256", "saves_sha256", "responses_sha256"):
            for n in (1, 8):
                other = deepcopy(b)
                for group in other["processes"][:n]:
                    group[key] = "c"*64
                with self.subTest(key=key, n=n), self.assertRaises(ValueError):
                    check.table(a, other)

    def test_external_cli_before_build(self):
        external = check.HERE / "external"
        files = {external / "timing.json": json.dumps(timings()).encode(),
                 external / "repeat.json": json.dumps(timings(2)).encode()}
        with patch.object(Path, "read_bytes", lambda path: files[path]), \
                patch.object(sys, "argv", ["check.py", "--timings", str(external)]), patch("builtins.print") as output:
            check.main()
            self.assertEqual(output.call_args.args, tuple(check.table(timings(), timings(2))))
            files[external / "repeat.json"] = b'{"warmups":4,"warmups":4}'
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                check.main()


class Evidence(unittest.TestCase):
    def setUp(self):
        probes = {name: str(i)*64 for i, name in enumerate(check.PROBES, 1)}
        observations = {}
        for name in (*check.PROBES, *check.GAMES):
            raw = (check.HERE / f"{name}.json").read_bytes()
            observations[name] = dict(binary_sha256=probes.get(name, GAME), result_sha256=sha256(raw).hexdigest())
        self.build = dict(binary_sha256=GAME, probe_sha256=probes, observations=observations,
                          source_count=len(check.SOURCES), source_sha256=dict.fromkeys(check.SOURCES, "f"*64))
        self.enterContext(patch.object(check, "SOURCE_COUNT", len(check.SOURCES)))

    def test_compact_records(self):
        check.verify_build(self.build)
        check.observations(self.build)
        with patch.object(check, "SOURCE_COUNT", None):
            check.verify_build(self.build)
            with self.assertRaises(ValueError):
                check.verify_build(dict(self.build, source_count=True))
        for name in self.build["observations"]:
            data = check.read(name, check.HERE)
            with self.assertRaises(ValueError):
                check.evidence(name, dict(data, unexpected=True))
            for key in ("revision", "input_sha256", "output_sha256"):
                if key not in data:
                    continue
                with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                    check.evidence(name, dict(data, **{key: "f"*len(data[key])}))

    def test_inconsistent_results(self):
        for name, path, value in (
            ("atlas_replay", ("rows",), 3299), ("atlas_replay", ("reachableMasks",), 33.0),
            ("land_replay", ("zones",), 1), ("land_replay", ("prefixRolePairs", 1), 21),
            ("land_replay", ("mobs", 0), 106), ("land_replay", ("tapeDraws",), 9441973),
            ("frontier_replay", ("focusedOnly",), True), ("frontier_replay", ("masks",), 15),
            ("frontier_replay", ("counts", "rounds"), 531901), ("frontier_replay", ("counts", "draws"), 2),
            ("frontier_replay", ("counts", "invalid"), 17), ("frontier_replay", ("effects", 0), "other"),
            ("harvest_replay", ("transitions",), 49), ("harvest_replay", ("counts", "4"), 90.0),
            ("places_replay", ("smoke",), True), ("places_replay", ("bosses", 2), "6/26"),
            ("places_replay", ("slots",), 20*28140+1), ("places_replay", ("eventRows",), 5489),
            ("relics_replay", ("smoke",), 0), ("relics_replay", ("fallbackGear",), 35),
            ("relics_replay", ("caches",), 46439), ("relics_replay", ("gearOverflow",), 0),
            ("world_compare", ("replayed",), False), ("world_compare", ("free_edges",), 19),
            ("world_compare", ("paid_edges",), 20), ("world_compare", ("games",), 158),
            ("world_compare", ("submissions",), 263), ("world_compare", ("locations", "10"), 0),
            ("world_compare", ("routes", "paid"), 46), ("world_compare", ("refused", "INVALID_MOB"), True),
            ("world_compare", ("refunds", "travel"), 31), ("world_compare", ("events", "combat"), 130),
            ("world_restart", ("passed", 5), "inventory"), ("world_restart", ("rejected",), 44),
            ("world_restart", ("sweep", "saves_sha256"), "d"*64), ("world_restart", ("sweep", "largest"), 65537),
            ("world_restart", ("sweep", "total"), 447), ("world_restart", ("sweep", "knockouts"), 260),
        ):
            data = check.read(name, check.HERE)
            target = data
            for key in path[:-1]:
                target = target[key]
            target[path[-1]] = value
            with self.subTest(name=name, path=path), self.assertRaises(ValueError):
                check.evidence(name, data)

        for name in check.PROBES[1:]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                check.evidence(name, dict(check.read(name, check.HERE), compared=False))
        # Preserve row and outcome totals while redistributing the cohorts.
        for name, key, a, b in (("atlas_replay", "counts", "3", "4"),
                                ("frontier_replay", "counts", "hunts", "ambushes"),
                                ("world_compare", "travel", "victory", "knockout")):
            data = check.read(name, check.HERE)
            data[key][a] -= 1
            data[key][b] += 1
            with self.subTest(name=name), self.assertRaises(ValueError):
                check.evidence(name, data)

    def test_executables_and_result_hashes(self):
        for name in self.build["observations"]:
            record = self.build["observations"][name]
            other = "2"*64 if name == "atlas_replay" else "1"*64
            with self.subTest(name=name), patch.dict(record, binary_sha256=other), self.assertRaises(ValueError):
                check.verify_build(self.build)
            with patch.dict(record, result_sha256="0"*64), self.assertRaisesRegex(ValueError, "recorded " + name):
                check.observations(self.build)
        for change in (lambda b: b.update(probe_sha256="1"*64), lambda b: b["probe_sha256"].pop("land_replay"),
                       lambda b: b["observations"].pop("world_restart")):
            bad = deepcopy(self.build)
            change(bad)
            with self.assertRaises(ValueError):
                check.verify_build(bad)
        for duplicate in (GAME, "1"*64):
            bad = deepcopy(self.build)
            bad["probe_sha256"]["land_replay"] = duplicate
            bad["observations"]["land_replay"]["binary_sha256"] = duplicate
            with self.assertRaises(ValueError):
                check.verify_build(bad)

    def test_sources_only_on_request(self):
        sources = self.build["source_sha256"]
        sources["unrelated.py"] = sources.pop("realm/checks/world-reference.mjs")
        with self.assertRaises(ValueError):
            check.verify_build(self.build)
        sources["realm/checks/world-reference.mjs"] = sources.pop("unrelated.py")
        with patch.object(Path, "read_bytes", return_value=b"later checkout") as read, \
                patch.object(Path, "is_file", return_value=True):
            check.verify_build(self.build)
            read.assert_not_called()
            with self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(self.build, True)
            self.build["source_sha256"] = dict.fromkeys(check.SOURCES, sha256(b"later checkout").hexdigest())
            check.verify_build(self.build, True)

    def test_recorded_cli(self):
        a, b = timings(), timings(2)
        files = {"build": self.build, "timing": a, "repeat": b}
        report = "\n".join(check.table(a, b))
        read_bytes = Path.read_bytes

        def read(path):
            return json.dumps(files[path.stem]).encode() if path.stem in files else read_bytes(path)

        with patch.object(Path, "read_bytes", read), patch.object(sys, "argv", ["check.py"]), \
                patch.object(Path, "read_text", return_value=report) as text, patch("builtins.print") as output:
            check.main()
            self.assertEqual(output.call_args.args, tuple(report.splitlines()))
            with patch.object(sys, "argv", ["check.py", "--verify-sources"]), \
                    patch.object(check, "verify_build") as verify:
                check.main()
                verify.assert_called_once_with(self.build, True)
            for bad in ("", report + "\n" + report, report.replace("244.0000", "244.0001")):
                text.return_value = bad
                with self.assertRaises(ValueError):
                    check.main()
            a["binary_sha256"] = b["binary_sha256"] = "c"*64
            with self.assertRaisesRegex(ValueError, "recorded binary"):
                check.main()


if __name__ == "__main__":
    unittest.main()
