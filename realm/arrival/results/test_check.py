"""Exercise the offline arrival reader without a native build, report or timing archive."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.arrival.results import check

GAME, PROBE = "a"*64, "1"*64
BINARIES = {"birth_replay": PROBE, "arrival_compare": GAME, "arrival_restart": GAME}
MODES = ("create", "character", "allocate", "replay")


def timings(scale=1):
    history = check.arrival_bench.schedule()[2]
    groups = []
    for i in range(8):
        rows = []
        for cycle in range(5, 21):
            ns = (16*i + cycle-4)*scale*10**6
            rows.append(dict(cycle=cycle, **{key: ns*n for n, key in enumerate(MODES, 1)}))
        groups.append(dict(history, process=i+1, ready_ns=100, first_characters_ns=200, elapsed_ns=60*10**9,
                           peak_kib=1000+i, responses_sha256="b"*64, samples_ns=rows))
    return dict(binary_sha256=GAME, warmups=4, processes=groups)


class Timings(unittest.TestCase):
    def test_distributions(self):
        first, repeat = timings(), timings(2)
        samples, identity = check.validate(first)
        self.assertEqual(identity, (GAME, "b"*64))
        self.assertEqual(tuple(samples), (*MODES, "ready_ns", "first_characters_ns", "elapsed_ns", "peak_kib"))
        lines = check.table(first, repeat)
        for n, mode in enumerate(MODES, 1):
            self.assertEqual(len(samples[mode]), 128)
            self.assertIn(f"128 | {64.5*n:.4f} | {122*n:.4f} | {129*n:.4f} | {244*n:.4f}", lines[n+1])
        self.assertIn("8 | 1003.5 | 1007 | 1003.5 | 1007", lines[-1])
        with patch.dict(first["processes"][0], peak_kib=2000), self.assertRaisesRegex(ValueError, "duplicate request"):
            check.table(first, timings())
        with patch.dict(repeat, binary_sha256="d"*64), self.assertRaisesRegex(ValueError, "binary or responses"):
            check.table(first, repeat)
        for group in repeat["processes"]:
            group["responses_sha256"] = "c"*64
        with self.assertRaisesRegex(ValueError, "responses on repeat"):
            check.table(first, repeat)

    def test_history_and_samples(self):
        run = timings()
        groups = run["processes"]
        last = groups[-1]
        rows = last["samples_ns"]
        total = last["first_characters_ns"] + sum(row[key] for row in rows for key in MODES)
        with patch.dict(run, processes=groups[:-1]), self.assertRaisesRegex(ValueError, "process count"):
            check.validate(run)
        with patch.dict(run, warmups=3), self.assertRaisesRegex(ValueError, "warmups"):
            check.validate(run)
        for change in (dict(process=7), dict(counts=dict(last["counts"], creations=19, allocations=21)),
                       dict(final_characters=19), dict(final_rev=2.0), dict(final_turns=64800),
                       dict(final_attributes=False), dict(final_stats=[5, 0, 0, 0, 0, 0]),
                       dict(saves_sha256=last["save_sha256"]), dict(responses_sha256="c"*64),
                       dict(ready_ns=0), dict(first_characters_ns=100), dict(elapsed_ns=total), dict(peak_kib=True),
                       dict(samples_ns=rows[:-1]), dict(samples_ns=rows[::-1])):
            with self.subTest(field=next(iter(change))), patch.dict(last, change), self.assertRaises(ValueError):
                check.validate(run)
        for key, value in (("create", True), ("character", 0), ("allocate", 2**63), ("replay", -1)):
            with self.subTest(key=key), patch.dict(rows[-1], {key: value}), self.assertRaises(ValueError):
                check.validate(run)
        rows[-1]["character"] = rows[-1].pop("character")
        with self.assertRaisesRegex(ValueError, "request order"):
            check.validate(run)

    def test_external_timings_need_no_archive(self):
        fresh = check.HERE / "fresh"
        runs = {fresh / "timing.json": timings(), fresh / "repeat.json": timings(2)}
        with patch.object(sys, "argv", ["check.py", "--timings", str(fresh)]), \
                patch.object(Path, "read_bytes", lambda p: json.dumps(runs[p]).encode()), \
                patch.object(Path, "read_text", side_effect=AssertionError("unexpected report read")), \
                patch("builtins.print") as output:
            check.main()
            output.assert_called_once_with(*check.table(*runs.values()), sep="\n")


class Evidence(unittest.TestCase):
    def setUp(self):
        self.files = {name: (check.HERE / f"{name}.json").read_bytes() for name in BINARIES}
        self.entries = {name: dict(binary_sha256=BINARIES[name], result_sha256=sha256(raw).hexdigest())
                        for name, raw in self.files.items()}
        sources = dict.fromkeys(check.SOURCES, "f"*64)
        sources.update({f"extra/{i}.rt": "e"*64 for i in range(556-len(sources))})
        self.build = dict(binary_sha256=GAME, probe_sha256={"birth_replay": PROBE}, observations=self.entries,
                          source_count=556, source_sha256=sources)

    def test_bindings(self):
        check.verify_build(self.build)
        for name, entry in self.entries.items():
            other = GAME if name == "birth_replay" else PROBE
            with self.subTest(name=name), patch.dict(entry, binary_sha256=other), self.assertRaises(ValueError):
                check.verify_build(self.build)
        for probes in (PROBE, {"arrival_compare": PROBE}, {"birth_replay": GAME}, {"birth_replay": "bad"}):
            with self.subTest(probes=probes), patch.dict(self.build, probe_sha256=probes), \
                    self.assertRaisesRegex(ValueError, "distinct probes|game used as probe"):
                check.verify_build(self.build)
        del self.entries["arrival_restart"]
        with self.assertRaisesRegex(ValueError, "observations"):
            check.verify_build(self.build)

    def test_sources(self):
        sources = self.build["source_sha256"]
        for path in ("realm/duels/probe/src/main.rt", "realm/styles/src/lib.rt", "realm/checks/styles_bench.py",
                     "realm/save/probe/src/main.rt", "realm/save/test_localsave.py", "realm/arrival/CONTRACT.md",
                     "realm/arrival/src/lib.rt", "realm/arrival/probe/src/main.rt", "realm/app/src/characters.rt",
                     "realm/app/src/origin.rt", "realm/checks/birth-reference.mjs", "realm/checks/birth_replay.mjs",
                     "realm/checks/arrival-reference.mjs", "realm/checks/arrival_bench.py",
                     "realm/checks/arrival_compare.py", "realm/checks/arrival_restart.py"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "recorded inputs"):
                sources["unrelated.py"] = sources.pop(path)
                check.verify_build(self.build)
        with patch.dict(self.build, source_count=555), self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build(self.build)
        with patch.dict(sources, extra="f"*64), self.assertRaisesRegex(ValueError, "recorded inputs"):
            check.verify_build(self.build)
        with patch.dict(sources, {"realm/arrival/src/lib.rt": "bad"}), self.assertRaisesRegex(ValueError, "manifest"):
            check.verify_build(self.build)

    def test_external_timings_with_strict_sources(self):
        fresh = check.HERE / "fresh"
        files = {fresh / "timing.json": timings(), fresh / "repeat.json": timings(2),
                 check.HERE / "build.json": self.build}

        def read_bytes(path):
            return json.dumps(files[path]).encode() if path in files else b"changed source"

        with patch.object(sys, "argv", ["check.py", "--timings", str(fresh), "--verify-sources"]), \
                patch.object(Path, "read_bytes", read_bytes), self.assertRaisesRegex(ValueError, "Recorded source differs"):
            check.main()

    def test_fields(self):
        for name, raw in self.files.items():
            data = json.loads(raw)
            check.evidence(name, data)
            for key in data:
                with self.subTest(name=name, missing=key), self.assertRaisesRegex(ValueError, name + " fields"):
                    check.evidence(name, {k: v for k, v in data.items() if k != key})
                if key == "revision" or key.endswith("_sha256"):
                    with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, name + " " + key):
                        check.evidence(name, dict(data, **{key: "0"*len(data[key])}))

    def test_replaced_results(self):
        for name, change in (
            ("birth_replay", dict(compared=1)), ("birth_replay", dict(smoke=True)),
            ("birth_replay", dict(rows=17309)), ("birth_replay", dict(bySpent=[True, 6, 21, 56, 126, 252])),
            ("birth_replay", dict(shields=dict(removed=3259, working=3264, broken=3257))),
            ("arrival_compare", dict(writes=7)), ("arrival_compare", dict(skills=15.0)),
            ("arrival_compare", dict(replayed=1)), ("arrival_restart", dict(passed=["duplicate"])),
            ("arrival_restart", dict(corruptions=27)), ("arrival_restart", dict(extra=True)),
        ):
            raw = json.dumps(dict(json.loads(self.files[name]), **change)).encode()
            with self.subTest(name=name, change=change), patch.dict(self.files, {name: raw}), \
                    patch.object(Path, "read_bytes", lambda p: self.files[p.stem]):
                with self.assertRaisesRegex(ValueError, "recorded " + name):
                    check.observations(self.build)
                # A replacement hash cannot authorize different outcomes.
                with patch.dict(self.entries[name], result_sha256=sha256(raw).hexdigest()), \
                        self.assertRaisesRegex(ValueError, "^" + name + " "):
                    check.observations(self.build)

    def test_report(self):
        first, repeat = timings(), timings(2)
        for name, data in (("build", self.build), ("timing", first), ("repeat", repeat)):
            self.files[name] = json.dumps(data).encode()
        rows = check.coverage_table()
        for name, headline, row in zip(BINARIES, ("17,310 rows", "16 snapshots", "28 invalid saves"),
                                       rows[2:], strict=True):
            self.assertIn(f"]({name}.json) |", row)
            self.assertIn(headline, row)
        coverage = "\n".join(rows)
        lines = check.table(first, repeat)
        report = coverage + "\n\n" + "\n".join(lines)
        with patch.object(sys, "argv", ["check.py"]), patch.object(Path, "read_bytes", lambda p: self.files[p.stem]), \
                patch.object(Path, "read_text", return_value=report) as text, patch("builtins.print") as output:
            check.main()
            output.assert_called_once_with(*lines, sep="\n")
            for wrong, reason in ((report.replace(coverage, ""), "missing"), (coverage+"\n"+report, "duplicate"),
                                  (report.replace("16 snapshots", "15 snapshots"), "stale coverage"),
                                  (report.replace("64.5000", "64.0000"), "stale timings"),
                                  (report+"\n"+lines[0], "duplicate timing")):
                text.return_value = wrong
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                    check.main()
            text.return_value = report
            for name, run in (("timing", first), ("repeat", repeat)):
                self.files[name] = json.dumps(dict(run, binary_sha256="d"*64)).encode()
            with self.assertRaisesRegex(ValueError, "recorded binary"):
                check.main()
