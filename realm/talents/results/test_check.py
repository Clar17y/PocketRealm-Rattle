"""Exercise the talent reader offline with recorded comparisons and in-memory measurements."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.talents.results import check

GAME, PROBE = "a"*64, "1"*64
BINARIES = {"lessons_replay": PROBE, "arrival_compare": GAME, "talents_restart": GAME}
MODES = ("tree", "purchase", "replay", "reset")


def timings(scale=1):
    history = check.talents_bench.schedule()[2]
    groups = []
    for i in range(8):
        rows = []
        for cycle in range(5, 21):
            ns = (16*i + cycle-4)*scale*10**6
            rows.append(dict(cycle=cycle, **{key: ns*n for n, key in enumerate(MODES, 1)}))
        groups.append(dict(history, process=i+1, ready_ns=100, first_talents_ns=200, elapsed_ns=60*10**9,
                           peak_kib=1000+i, responses_sha256="b"*64, samples_ns=rows))
    return dict(binary_sha256=GAME, warmups=4, processes=groups)


class Timings(unittest.TestCase):
    def test_distributions(self):
        first, repeat = timings(), timings(2)
        samples, identity = check.validate(first)
        self.assertEqual(identity, (GAME, "b"*64))
        self.assertEqual(tuple(samples), (*MODES, "ready_ns", "first_talents_ns", "elapsed_ns", "peak_kib"))
        lines = check.table(first, repeat)
        for n, mode in enumerate(MODES, 1):
            self.assertEqual(len(samples[mode]), 128)
            self.assertIn(f"128 | {64.5*n:.4f} | {122*n:.4f} | {129*n:.4f} | {244*n:.4f}", lines[n+1])
        self.assertIn("8 | 1003.5 | 1007 | 1003.5 | 1007", lines[-1])

    def test_repeat_identity_and_independent_samples(self):
        first, repeat = timings(), timings(2)
        with patch.dict(first["processes"][0], peak_kib=2000), self.assertRaisesRegex(ValueError, "duplicate request"):
            check.table(first, timings())
        with patch.dict(repeat, binary_sha256="d"*64), self.assertRaisesRegex(ValueError, "binary or responses"):
            check.table(first, repeat)
        for group in repeat["processes"]:
            group["responses_sha256"] = "c"*64
        with self.assertRaisesRegex(ValueError, "responses on repeat"):
            check.table(first, repeat)

    def test_process_history(self):
        run = timings()
        groups = run["processes"]
        last = groups[-1]
        with patch.dict(run, processes=groups[:-1]), self.assertRaisesRegex(ValueError, "process count"):
            check.validate(run)
        with patch.dict(run, warmups=3), self.assertRaisesRegex(ValueError, "warmups"):
            check.validate(run)
        # A one-tick change to an early save leaves the last reset intact.
        root, plans, _ = check.talents_bench.schedule()
        history = root + b"".join(p.created + p.purchased + p.reset for p in plans)
        self.assertEqual(sha256(history).hexdigest(), last["saves_sha256"])
        shifted = history.replace(b"1700000000000", b"1700000000001", 1)
        for change in (dict(process=7), dict(counts=dict(last["counts"], actions=11, passives=9)),
                       dict(counts=dict(last["counts"], spent=999_999)), dict(final_rev=3.0),
                       dict(final_turns=64_800), dict(save_sha256=last["saves_sha256"]),
                       dict(saves_sha256=sha256(shifted).hexdigest()), dict(responses_sha256="c"*64)):
            with self.subTest(change=change), patch.dict(last, change), self.assertRaisesRegex(ValueError, "history"):
                check.validate(run)

    def test_startup_memory_and_cycle_order(self):
        run = timings()
        last = run["processes"][-1]
        rows = last["samples_ns"]
        total = last["first_talents_ns"] + sum(row[key] for row in rows for key in MODES)
        for change in (dict(ready_ns=0), dict(first_talents_ns=100), dict(elapsed_ns=total),
                       dict(peak_kib=True), dict(peak_kib=0), dict(samples_ns=rows[:-1]), dict(samples_ns=rows[::-1])):
            with self.subTest(field=next(iter(change))), patch.dict(last, change), self.assertRaises(ValueError):
                check.validate(run)
        for key, value in (("cycle", 19), ("tree", True), ("purchase", 0), ("replay", 2**63), ("reset", -1)):
            with self.subTest(key=key), patch.dict(rows[-1], {key: value}), self.assertRaises(ValueError):
                check.validate(run)
        rows[-1]["purchase"] = rows[-1].pop("purchase")
        with self.assertRaisesRegex(ValueError, "request order"):
            check.validate(run)

    def test_fresh_timings_need_no_archive(self):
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
        sources.update({f"extra/{i}.rt": "e"*64 for i in range(571-len(sources))})
        self.build = dict(binary_sha256=GAME, probe_sha256={"lessons_replay": PROBE}, observations=self.entries,
                          source_count=571, source_sha256=sources)

    def test_executable_bindings(self):
        check.verify_build(self.build)
        for name, entry in self.entries.items():
            other = GAME if name == "lessons_replay" else PROBE
            with self.subTest(name=name), patch.dict(entry, binary_sha256=other), self.assertRaisesRegex(ValueError, name):
                check.verify_build(self.build)
        for probes in (PROBE, {"arrival_compare": PROBE}, {"lessons_replay": GAME}, {"lessons_replay": "bad"}):
            with self.subTest(probes=probes), patch.dict(self.build, probe_sha256=probes), \
                    self.assertRaisesRegex(ValueError, "distinct probes|game used as probe"):
                check.verify_build(self.build)
        del self.entries["talents_restart"]
        with self.assertRaisesRegex(ValueError, "observations"):
            check.verify_build(self.build)

    def test_manifest(self):
        sources = self.build["source_sha256"]
        for path in ("realm/arrival/src/lib.rt", "realm/checks/arrival_compare.py", "realm/app/src/study.rt",
                     "realm/talents/CONTRACT.md", "realm/talents/BUILD.bazel", "realm/talents/src/data.rt",
                     "realm/talents/src/lib.rt", "realm/talents/src/tests.rt", "realm/talents/proofs/Lib.antt",
                     "realm/talents/specs/Lib.antt", "realm/talents/probe/BUILD.bazel", "realm/talents/probe/src/main.rt",
                     "realm/checks/lessons-reference.mjs", "realm/checks/lessons_replay.mjs", "realm/checks/talents.mjs",
                     "realm/checks/talents_restart.py", "realm/checks/talents_bench.py"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "recorded inputs"):
                sources["unrelated.py"] = sources.pop(path)
                check.verify_build(self.build)
        with patch.dict(self.build, source_count=570), self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build(self.build)
        with patch.dict(sources, extra="f"*64), self.assertRaisesRegex(ValueError, "recorded inputs"):
            check.verify_build(self.build)
        with patch.dict(sources, {"realm/talents/src/data.rt": "bad"}), self.assertRaisesRegex(ValueError, "manifest"):
            check.verify_build(self.build)

    def test_fresh_timings_with_strict_sources(self):
        fresh = check.HERE / "fresh"
        sources = self.build["source_sha256"]
        files = {check.REALM.parent / path: path.encode() for path in sources}
        for path in sources:
            sources[path] = sha256(path.encode()).hexdigest()
        files[check.HERE / "build.json"] = json.dumps(self.build).encode()
        for name, run in (("timing", timings()), ("repeat", timings(2))):
            files[fresh / f"{name}.json"] = json.dumps(dict(run, binary_sha256="d"*64)).encode()
        with patch.object(sys, "argv", ["check.py", "--timings", str(fresh), "--verify-sources"]), \
                patch.object(Path, "read_bytes", lambda p: files[p]), patch.object(Path, "is_file", lambda p: p in files), \
                patch("builtins.print") as output:
            check.main()
            output.assert_called_once()
            files[check.REALM / "talents/src/data.rt"] += b"changed"
            with self.assertRaisesRegex(ValueError, "Recorded source differs at realm/talents/src/data.rt"):
                check.main()

    def test_exact_fields_and_hashes(self):
        for name, raw in self.files.items():
            data = json.loads(raw)
            check.evidence(name, data)
            for key, value in data.items():
                with self.subTest(name=name, missing=key), self.assertRaisesRegex(ValueError, name + " fields"):
                    check.evidence(name, {k: v for k, v in data.items() if k != key})
                if key == "revision" or key.endswith("_sha256"):
                    with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, name + " " + key):
                        check.evidence(name, dict(data, **{key: "0"*len(value)}))

    def test_replaced_comparisons(self):
        outcomes = json.loads(self.files["lessons_replay"])["outcomes"]
        for name, change in (
            ("lessons_replay", dict(compared=1)), ("lessons_replay", dict(rows=741)),
            ("lessons_replay", dict(progressionRows=113, highLevelRows=629)),
            ("lessons_replay", dict(outcomes=dict(outcomes, OK=511, ALREADY_ALLOCATED=82))),
            ("lessons_replay", dict(reference_sha256="0"*64, probe_sha256="0"*64)),
            ("arrival_compare", check.arrival.EXPECTED["arrival_compare"]),
            ("arrival_compare", dict(skills=15.0)), ("arrival_compare", dict(replayed=1)),
            ("talents_restart", dict(passed=["starters"])), ("talents_restart", dict(corruptions=22)),
            ("talents_restart", dict(extra=True)),
        ):
            raw = json.dumps(dict(json.loads(self.files[name]), **change)).encode()
            with self.subTest(name=name, change=change), patch.dict(self.files, {name: raw}), \
                    patch.object(Path, "read_bytes", lambda p: self.files[p.stem]):
                with self.assertRaisesRegex(ValueError, "recorded " + name):
                    check.observations(self.build)
                # Updating the manifest too cannot authorize a replacement transcript.
                with patch.dict(self.entries[name], result_sha256=sha256(raw).hexdigest()), \
                        self.assertRaisesRegex(ValueError, "^" + name + " "):
                    check.observations(self.build)

    def test_report(self):
        first, repeat = timings(), timings(2)
        for name, data in (("build", self.build), ("timing", first), ("repeat", repeat)):
            self.files[name] = json.dumps(data).encode()
        rows = check.coverage_table()
        for name, headline, row in zip(BINARIES, ("742 rows", "16 snapshots", "23 invalid saves"), rows[2:], strict=True):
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
                                  (report.replace("742 rows", "741 rows"), "stale coverage"),
                                  (report.replace(coverage, coverage+"\n"+rows[-1]), "stale coverage"),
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
