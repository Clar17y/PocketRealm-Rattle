"""Exercise the offline reader with recorded comparisons and synthetic builds and timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.styles.results import check

GAME = "a"*64
PROBES = {"styles_replay": "1"*64, "squad_replay": "2"*64}
GAMES = ("kessa_compare", "styles_restart")
MODES = ("claim", "equip", "equipment", "remove", "discard")


def timings(scale=1):
    history = check.styles_bench.schedule()[2]
    groups = []
    for i in range(8):
        rows = []
        for cycle in range(5, 21):
            ns = (16*i + cycle-4)*scale*10**6
            rows.append(dict(cycle=cycle, **{key: ns*n for n, key in enumerate(MODES, 1)}))
        groups.append(dict(history, process=i+1, ready_ns=100, first_weapons_ns=200, elapsed_ns=60*10**9,
                           peak_kib=1000+i, responses_sha256="b"*64, samples_ns=rows))
    return dict(binary_sha256=GAME, warmups=4, processes=groups)


class Timings(unittest.TestCase):
    def test_distributions(self):
        first, repeat = timings(), timings(2)
        samples, identity = check.validate(first)
        self.assertEqual(identity, (GAME, "b"*64))
        self.assertEqual(tuple(samples), (*MODES, "ready_ns", "first_weapons_ns", "elapsed_ns", "peak_kib"))
        lines = check.table(first, repeat)
        for n, mode in enumerate(MODES, 1):
            self.assertEqual(len(samples[mode]), 128)
            self.assertIn(f"128 | {64.5*n:.4f} | {122*n:.4f} | {129*n:.4f} | {244*n:.4f}", lines[n+1])
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            check.table(first, first)
        for group in repeat["processes"]:
            group["responses_sha256"] = "c"*64
        with self.assertRaisesRegex(ValueError, "responses on repeat"):
            check.table(first, repeat)

    def test_history_and_samples(self):
        run = timings()
        groups = run["processes"]
        last = groups[-1]
        rows = last["samples_ns"]
        with patch.dict(run, processes=groups[:-1]), self.assertRaisesRegex(ValueError, "process count"):
            check.validate(run)
        for change in (dict(process=7), dict(counts=dict(last["counts"], claims=19)), dict(final_rev=116),
                       dict(next_serial=21.0), dict(final_slots=False), dict(saves_sha256=last["save_sha256"]),
                       dict(responses_sha256="c"*64), dict(first_weapons_ns=100), dict(elapsed_ns=10**9),
                       dict(samples_ns=rows[:-1]), dict(samples_ns=rows[::-1])):
            with self.subTest(field=next(iter(change))), patch.dict(last, change), self.assertRaises(ValueError):
                check.validate(run)
        for key, value in (("claim", True), ("equipment", 0), ("discard", 2**63)):
            with self.subTest(key=key), patch.dict(rows[-1], {key: value}), self.assertRaises(ValueError):
                check.validate(run)
        rows[-1]["equipment"] = rows[-1].pop("equipment")
        with self.assertRaisesRegex(ValueError, "request order"):
            check.validate(run)

    def test_external_timings_need_no_archive(self):
        runs = {"timing": timings(), "repeat": timings(2)}
        with patch.object(sys, "argv", ["check.py", "--timings", str(check.HERE / "fresh")]), \
                patch.object(Path, "read_bytes", lambda p: json.dumps(runs[p.stem]).encode()), \
                patch.object(Path, "read_text", side_effect=AssertionError("unexpected report read")), \
                patch("builtins.print") as output:
            check.main()
            output.assert_called_once_with(*check.table(*runs.values()), sep="\n")


class Evidence(unittest.TestCase):
    def setUp(self):
        self.files = {name: (check.HERE / f"{name}.json").read_bytes() for name in (*PROBES, *GAMES)}
        self.entries = {name: dict(binary_sha256=PROBES.get(name, GAME), result_sha256=sha256(raw).hexdigest())
                        for name, raw in self.files.items()}
        sources = dict.fromkeys(check.SOURCES, "f"*64)
        sources.update({f"extra/{i}.rt": "e"*64 for i in range(539-len(sources))})
        self.build = dict(binary_sha256=GAME, probe_sha256=PROBES.copy(), observations=self.entries,
                          source_count=539, source_sha256=sources)

    def test_bindings(self):
        self.assertEqual((check.PROBES, check.GAMES), (tuple(PROBES), GAMES))
        check.verify_build(self.build)
        for name, entry in self.entries.items():
            other = GAME if name in PROBES else PROBES["styles_replay"]
            with self.subTest(name=name), patch.dict(entry, binary_sha256=other), self.assertRaises(ValueError):
                check.verify_build(self.build)
        probes = self.build["probe_sha256"]
        for other in (GAME, probes["styles_replay"]):
            with patch.dict(probes, squad_replay=other), patch.dict(self.entries["squad_replay"], binary_sha256=other), \
                    self.assertRaisesRegex(ValueError, "distinct probes|game used as probe"):
                check.verify_build(self.build)
        del self.entries["styles_restart"]
        with self.assertRaisesRegex(ValueError, "observations"):
            check.verify_build(self.build)

    def test_sources(self):
        sources = self.build["source_sha256"]
        for path in ("realm/duels/probe/src/main.rt", "realm/formation/probe/src/main.rt", "realm/styles/src/lib.rt",
                     "realm/app/src/discipline.rt", "realm/checks/styles-gear.mjs", "realm/checks/kessa-reference.mjs",
                     "realm/checks/styles_bench.py", "realm/checks/styles_restart.py"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "recorded inputs"):
                sources["unrelated.py"] = sources.pop(path)
                check.verify_build(self.build)
        with patch.dict(self.build, source_count=538), self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "Recorded source differs"):
            check.verify_build(self.build, verify_sources=True)

    def test_fields(self):
        for name, raw in self.files.items():
            data = json.loads(raw)
            check.evidence(name, data)
            for key in data:
                with self.subTest(name=name, missing=key), self.assertRaisesRegex(ValueError, name + " fields"):
                    check.evidence(name, {k: v for k, v in data.items() if k != key})
            for key in ("revision", "input_sha256", "output_sha256", "compared", "smoke", "replayed"):
                if key in data:
                    wrong = not data[key] if isinstance(data[key], bool) else "0"*len(data[key])
                    with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, name + " " + key):
                        check.evidence(name, dict(data, **{key: wrong}))

    def test_replaced_results(self):
        counts = json.loads(self.files["squad_replay"])["counts"]
        accepted = json.loads(self.files["kessa_compare"])["accepted"]
        for name, change in (
            ("styles_replay", dict(compared=1)), ("styles_replay", dict(rows=1092)),
            ("squad_replay", dict(counts=dict(counts, lethalClears=True))), ("squad_replay", dict(smoke=0)),
            ("kessa_compare", dict(accepted=dict(accepted, equip=9, unequip=7))),
            ("kessa_compare", dict(submissions=99.0)), ("kessa_compare", dict(replayed=1)),
            ("styles_restart", dict(passed=["claims"])), ("styles_restart", dict(rejected=33)),
            ("styles_restart", dict(weapons=7)), ("styles_restart", dict(extra=True)),
        ):
            raw = json.dumps(dict(json.loads(self.files[name]), **change)).encode()
            with self.subTest(name=name, change=change), patch.dict(self.files, {name: raw}), \
                    patch.object(Path, "read_bytes", lambda path: self.files[path.stem]):
                with self.assertRaisesRegex(ValueError, "recorded " + name):
                    check.observations(self.build)
                # Even a matching replacement digest cannot authorize different outcomes.
                with patch.dict(self.entries[name], result_sha256=sha256(raw).hexdigest()), \
                        self.assertRaisesRegex(ValueError, "^" + name + " "):
                    check.observations(self.build)

    def test_report(self):
        first, repeat = timings(), timings(2)
        for name, data in (("build", self.build), ("timing", first), ("repeat", repeat)):
            self.files[name] = json.dumps(data).encode()
        rows = check.coverage_table()
        headlines = ("1,093 battles", "406 battles", "99 submissions", "34 invalid saves")
        for name, headline, row in zip(self.entries, headlines, rows[2:], strict=True):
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
                                  (report.replace("99 submissions", "98 submissions"), "stale coverage"),
                                  (report.replace("64.5000", "64.0000"), "stale timings")):
                text.return_value = wrong
                with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                    check.main()
            text.return_value = report
            for name, run in (("timing", first), ("repeat", repeat)):
                self.files[name] = json.dumps(dict(run, binary_sha256="d"*64)).encode()
            with self.assertRaisesRegex(ValueError, "recorded binary"):
                check.main()
