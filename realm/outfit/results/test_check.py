"""Exercise the equipment reader with saved observations and synthetic builds and timings."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.outfit.results import check

GAME = "a"*64
PROBES = ("outfit_replay", "upkeep_replay", "loadout_replay", "company_replay", "lucky_replay")
GAMES = ("outfit_compare", "outfit_restart")
MODES = ("activate", "swap", "equipment", "remove")


def timings(scale=1):
    history = check.outfit_bench.schedule()[2]
    groups = []
    for i in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = (16*(i-1) + cycle-4)*scale*10**6
            rows.append(dict(cycle=cycle, activate=ns, swap=2*ns, equipment=3*ns, remove=4*ns))
        groups.append(dict(history, process=i, ready_ns=100, first_equipment_ns=200, elapsed_ns=50*10**9,
                           peak_kib=1000+i, responses_sha256="b"*64, samples_ns=rows))
    return dict(binary_sha256=GAME, warmups=4, processes=groups)


class Timings(unittest.TestCase):
    def test_pair(self):
        first, repeat = timings(), timings(2)
        samples, _ = check.validate(first)
        self.assertEqual(tuple(samples), (*MODES, "ready_ns", "first_equipment_ns", "elapsed_ns", "peak_kib"))
        lines = check.table(first, repeat)
        for i, mode in enumerate(MODES, 1):
            self.assertEqual(len(samples[mode]), 128)
            self.assertIn(f"128 | {64.5*i:.4f} | {122*i:.4f} | {129*i:.4f} | {244*i:.4f}", lines[i+1])
        with self.assertRaisesRegex(ValueError, "duplicate request timings"):
            check.table(first, first)
        for group in repeat["processes"]:
            group["responses_sha256"] = "c"*64
        with self.assertRaisesRegex(ValueError, "responses on repeat"):
            check.table(first, repeat)

    def test_history(self):
        run = timings()
        last = run["processes"][-1]
        rows = last["samples_ns"]
        for change in (dict(process=7), dict(counts=dict(last["counts"], activations=20)),
                       dict(final_rev=96), dict(next_serial=22.0), dict(final_slots=23),
                       dict(saves_sha256=last["save_sha256"]), dict(responses_sha256="c"*64),
                       dict(first_equipment_ns=100), dict(elapsed_ns=10**9),
                       dict(samples_ns=rows[:-1]), dict(samples_ns=rows[::-1])):
            with self.subTest(change=change), patch.dict(last, change), self.assertRaises(ValueError):
                check.validate(run)
        with patch.dict(run, warmups=3), self.assertRaisesRegex(ValueError, "warmups"):
            check.validate(run)
        rows[-1]["equipment"] = rows[-1].pop("equipment")
        with self.assertRaisesRegex(ValueError, "request order"):
            check.validate(run)


class Evidence(unittest.TestCase):
    def setUp(self):
        probes = {name: str(i)*64 for i, name in enumerate(PROBES, 1)}
        entries = {}
        for name in (*PROBES, *GAMES):
            raw = (check.HERE / f"{name}.json").read_bytes()
            entries[name] = dict(binary_sha256=probes.get(name, GAME), result_sha256=sha256(raw).hexdigest())
        sources = dict.fromkeys(check.SOURCES, "f"*64)
        sources.update({f"extra/{i}.rt": "e"*64 for i in range(525-len(sources))})
        self.build = dict(binary_sha256=GAME, probe_sha256=probes, observations=entries,
                          source_count=525, source_sha256=sources)

    def test_bindings(self):
        self.assertEqual((check.PROBES, check.GAMES), (PROBES, GAMES))
        check.verify_build(self.build)
        check.observations(self.build)
        probes = self.build["probe_sha256"]
        entries = self.build["observations"]
        for name, entry in entries.items():
            other = GAME if name in probes else probes["outfit_replay"]
            with self.subTest(name=name), patch.dict(entry, binary_sha256=other), self.assertRaises(ValueError):
                check.verify_build(self.build)
            with patch.dict(entry, result_sha256="0"*64), self.assertRaisesRegex(ValueError, "recorded " + name):
                check.observations(self.build)
        with patch.dict(entries), self.assertRaisesRegex(ValueError, "observations"):
            del entries["outfit_restart"]
            check.verify_build(self.build)
        for other in (probes["loadout_replay"], GAME):
            with patch.dict(probes, company_replay=other), patch.dict(entries["company_replay"], binary_sha256=other), \
                    self.assertRaisesRegex(ValueError, "distinct probes|game used as probe"):
                check.verify_build(self.build)

    def test_sources(self):
        sources = self.build["source_sha256"]
        probes = ("outfit", "upkeep", "duels", "formation", "harvest")
        for path in (*(f"realm/{name}/probe/src/main.rt" for name in probes),
                     "realm/wardrobe/src/data.rt", "realm/app/src/attire.rt", "realm/app/src/art.rt",
                     "realm/checks/working-gear.mjs", "realm/checks/outfit-world.mjs",
                     "realm/checks/outfit_bench.py", "realm/save/src/lib.rt", "realm/arena/src/lib.rt"):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "recorded inputs"):
                sources["unrelated.py"] = sources.pop(path)
                check.verify_build(self.build)
        with patch.dict(self.build, source_count=524), self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "Recorded source differs"):
            check.verify_build(self.build, verify_sources=True)

    def test_fields(self):
        for name in (*PROBES, *GAMES):
            data = check.read(name, check.HERE)
            for key in data:
                with self.subTest(name=name, missing=key), self.assertRaisesRegex(ValueError, name + " fields"):
                    check.evidence(name, {k: v for k, v in data.items() if k != key})
            for key in ("input_sha256", "output_sha256", "revision", "compared", "smoke"):
                if key in data:
                    wrong = not data[key] if isinstance(data[key], bool) else "0"*len(data[key])
                    with self.subTest(name=name, key=key), self.assertRaisesRegex(ValueError, name + " " + key):
                        check.evidence(name, dict(data, **{key: wrong}))

    def test_rebound_results(self):
        # Replace the file and its outer digest together, leaving only the transcript checks.
        read_bytes = Path.read_bytes
        counts = check.read("company_replay", check.HERE)["counts"]
        accepted = check.read("outfit_compare", check.HERE)["accepted"]
        for name, change in (
            ("outfit_replay", dict(ok=False)), ("outfit_replay", dict(compared=1)),
            ("outfit_replay", dict(gates=[130, 13, 9, 10])), ("upkeep_replay", dict(smoke=0)),
            ("upkeep_replay", dict(rows=36244)), ("loadout_replay", dict(masks=5)),
            ("company_replay", dict(counts=dict(counts, lethalClears=True))),
            ("lucky_replay", dict(luckValues=[0, 1, 2, 3, 5, 7, 9])), ("lucky_replay", dict(checks=600.0)),
            ("outfit_compare", dict(sample=True)), ("outfit_compare", dict(replayed=False)),
            ("outfit_compare", dict(accepted=dict(accepted, equip=57, unequip=18))),
            ("outfit_restart", dict(rejected=30)), ("outfit_restart", dict(passed=["duplicate"])),
        ):
            raw = json.dumps(dict(check.read(name, check.HERE), **change)).encode()
            entry = self.build["observations"][name]
            with self.subTest(name=name, change=change), patch.dict(entry, result_sha256=sha256(raw).hexdigest()), \
                    patch.object(Path, "read_bytes", lambda p: raw if p.stem == name else read_bytes(p)), \
                    self.assertRaisesRegex(ValueError, "^" + name + " "):
                check.observations(self.build)

    def test_coverage_rows(self):
        report = (check.HERE / "REPORT.md").read_text(encoding="utf-8")
        check.check_counts(report)
        rows = report.splitlines()
        for name in check.EXPECTED:
            row, = [r for r in rows if r.startswith("| [") and f"]({name}.json) |" in r]
            for replacement in ("", row + "\n" + row, row.replace(" | ", " | 999 ", 1)):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    check.check_counts(report.replace(row, replacement))
        with self.assertRaisesRegex(ValueError, "stale company_replay"):
            check.check_counts(report.replace("139 partial losses", "188 partial losses"))

    def test_report(self):
        files = dict(build=self.build, timing=timings(), repeat=timings(2))
        timing = check.table(files["timing"], files["repeat"])
        rows = (check.HERE / "REPORT.md").read_text(encoding="utf-8").split("## Local HTTP timings")[0]
        report = rows + "\n".join(timing)
        read_bytes = Path.read_bytes

        def read(path):
            return json.dumps(files[path.stem]).encode() if path.stem in files else read_bytes(path)

        with patch.object(sys, "argv", ["check.py"]), patch.object(Path, "read_bytes", read), \
                patch.object(Path, "read_text", return_value=report) as text, patch("builtins.print") as output:
            check.main()
            self.assertEqual(output.call_args.args, tuple(timing))
            text.return_value = report.replace("64.5000", "64.0000")
            with self.assertRaisesRegex(ValueError, "stale timings"):
                check.main()
            for name in ("timing", "repeat"):
                files[name]["binary_sha256"] = "d"*64
            with self.assertRaisesRegex(ValueError, "recorded binary"):
                check.main()


if __name__ == "__main__":
    unittest.main()
