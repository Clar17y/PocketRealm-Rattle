"""Offline checks using the five recorded results and in-memory builds and timings."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from realm.vault.results import check


GAME = "a"*64
PROBES = ("arena_replay", "vault_replay", "advance_replay")
GAMES = ("vault_world", "vault_restart")


def timings(scale=1):
    history = check.vault_bench.schedule()[2]
    processes = []
    for i in range(1, 9):
        rows = []
        for cycle in range(5, 21):
            ns = (16*(i-1) + cycle-4)*scale*10**6
            rows.append({"cycle": cycle, "room": ns, "room-log": 2*ns})
        processes.append(dict(process=i, **deepcopy(history), ready_ns=100, first_sites_ns=200,
                              peak_kib=1000+i, elapsed_ns=50*10**9, responses_sha256="b"*64, samples_ns=rows))
    return dict(binary_sha256=GAME, warmups=4, processes=processes)


class Timings(unittest.TestCase):
    def test_distributions(self):
        first, repeat = timings(), timings(2)
        samples, identity = check.validate(first)
        self.assertEqual(identity, (GAME, "b"*64))
        self.assertEqual(tuple(check.MODES), ("room", "room-log"))
        self.assertEqual(samples["room"], [i*10**6 for i in range(1, 129)])
        self.assertEqual(samples["room-log"], [2*n for n in samples["room"]])
        table = check.table(first, repeat)
        self.assertEqual(len(table), 2 + len(check.MODES) + len(check.METRICS))
        self.assertIn("128 | 64.5000 | 122.0000 | 129.0000 | 244.0000", table[2])
        self.assertIn("128 | 129.0000 | 244.0000 | 258.0000 | 488.0000", table[3])
        self.assertIn("8 | 1004.5 | 1008", table[-1])

    def test_order_and_history(self):
        good = timings()
        for change in (
            lambda p: p.pop(), lambda p: p.reverse(), lambda p: p[0].update(process=True),
            lambda p: p[0].pop("final_rev"), lambda p: p[0].update(final_turns=1),
            lambda p: p[0].update(final_sites=False), lambda p: p[0].update(final_recipes=33),
            lambda p: p[0].update(final_recipes=1 << 32), lambda p: p[0].update(final_recipes=1 | (1 << 33)),
            lambda p: p[0]["counts"].update(logs=16), lambda p: p[0]["counts"].update(rooms=20.0),
            lambda p: p[0]["counts"].update(cleared=4), lambda p: p[0]["counts"].update(spent=1600),
            lambda p: p[0].update(ready_ns=200), lambda p: p[0].pop("first_sites_ns"),
            lambda p: p[0]["samples_ns"].pop(), lambda p: p[0]["samples_ns"].reverse(),
            lambda p: p[0]["samples_ns"][0].update(cycle=4),
            lambda p: p[0]["samples_ns"][0].pop("room-log"),
            lambda p: p[0]["samples_ns"][0].update(room=p[0]["samples_ns"][0].pop("room")),
        ):
            bad = deepcopy(good)
            change(bad["processes"])
            with self.subTest(change=change), self.assertRaises(ValueError):
                check.validate(bad)
        group = good["processes"][0]
        group["elapsed_ns"] = group["first_sites_ns"] + sum(r["room"] + r["room-log"] for r in group["samples_ns"])
        with self.assertRaisesRegex(ValueError, "elapsed"):
            check.validate(good)

    def test_numeric_fields(self):
        run = timings()
        group = run["processes"][0]
        for key in (*check.METRICS, "cycle", *check.MODES):
            target = group if key in check.METRICS else group["samples_ns"][0]
            for value in (True, 0, -1, 5.0, "1", 2**63):
                with self.subTest(key=key, value=value), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    check.validate(run)

    def test_pairing(self):
        first, repeat = timings(), timings(2)
        duplicate = deepcopy(first)
        duplicate["processes"][0]["peak_kib"] += 1
        for bad in (duplicate, dict(repeat, warmups=3), dict(repeat, warmups=4.0), dict(repeat, binary_sha256="d"*64)):
            with self.assertRaises(ValueError):
                check.table(first, bad)
        for key in ("save_sha256", "saves_sha256", "responses_sha256"):
            for count in (1, 8):
                bad = deepcopy(repeat)
                for p in bad["processes"][:count]:
                    p[key] = "c"*64
                with self.subTest(key=key, count=count), self.assertRaises(ValueError):
                    check.table(first, bad)
            if key != "responses_sha256":
                # Even a consistent pair must match the projected saves.
                with self.assertRaises(ValueError):
                    check.validate(bad)


class Evidence(unittest.TestCase):
    def setUp(self):
        probes = {name: str(i)*64 for i, name in enumerate(PROBES, 1)}
        observations = {}
        for name in (*PROBES, *GAMES):
            raw = (check.HERE / f"{name}.json").read_bytes()
            observations[name] = dict(binary_sha256=probes.get(name, GAME), result_sha256=sha256(raw).hexdigest())
        self.build = dict(binary_sha256=GAME, probe_sha256=probes, observations=observations,
                          source_count=len(check.SOURCES), source_sha256=dict.fromkeys(check.SOURCES, "f"*64))
        self.enterContext(patch.object(check, "SOURCE_COUNT", len(check.SOURCES)))

    def test_observations(self):
        self.assertEqual((check.PROBES, check.GAMES), (PROBES, GAMES))
        check.verify_build(self.build)
        check.observations(self.build)
        for name in self.build["observations"]:
            data = check.read(name, check.HERE)
            if name == "arena_replay":
                self.assertEqual(data["rooms"], sum(data["sizes"]))
                self.assertEqual(data["rooms"], data["counts"]["cleared"] + data["counts"]["defeated"])
            if name == "vault_world":
                self.assertEqual(data["submissions"], sum(data["accepted"].values()) + sum(data["refused"].values()))
                for key in ("zones", "rooms", "outcomes"):
                    self.assertEqual(sum(data[key].values()), data["accepted"]["world-room"])
                rewards = data["rewards"]
                self.assertLessEqual(rewards["recipe"] + rewards["gear"], data["outcomes"]["site_cleared"])
            for bad in (None, [], dict(data, unexpected=True)):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    check.evidence(name, bad)
            for key in data:
                bad = data.copy()
                del bad[key]
                with self.subTest(name=name, missing=key), self.assertRaises(ValueError):
                    check.evidence(name, bad)
            if name != "vault_restart":
                for key in ("revision", "input_sha256", "output_sha256"):
                    with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                        check.evidence(name, dict(data, **{key: "f"*len(data[key])}))

    def test_damaged_records(self):
        for name, path, value in (
            ("arena_replay", ("rooms",), 7086), ("arena_replay", ("rejected",), 17),
            ("arena_replay", ("variants",), 107*11*2), ("arena_replay", ("masks",), 15),
            ("arena_replay", ("sizes", 0), 3537.0), ("arena_replay", ("counts", "zeroHpWins"), True),
            ("arena_replay", ("counts", "partialDefeats"), 6595), ("arena_replay", ("draws",), 18*82111+1),
            ("arena_replay", ("actions", "elite_maul"), 328.0),
            ("arena_replay", ("actions", "mini_boss_venom_strike"), 0),
            ("arena_replay", ("actions", "elite_root"), 1),
            ("advance_replay", ("rows",), 1920), ("advance_replay", ("coverage", "retry"), 0),
            ("advance_replay", ("coverage", "fourClears"), 33), ("advance_replay", ("coverage", "expired"), 164.0),
            ("vault_replay", ("smoke",), True), ("vault_replay", ("compared",), False),
            ("vault_replay", ("compared",), 1), ("vault_replay", ("recipes",), 1 << 35),
            ("vault_replay", ("gear",), 35), ("vault_replay", ("paired",), 27),
            ("vault_replay", ("rejected",), 351), ("vault_replay", ("rows",), 36035),
            ("vault_replay", ("layouts",), 108), ("vault_replay", ("cutoffs",), 28),
            ("vault_replay", ("merges",), 0), ("vault_replay", ("phaseRepeats",), 0),
            ("vault_world", ("sample",), True), ("vault_world", ("replayed",), False),
            ("vault_world", ("games",), 16), ("vault_world", ("submissions",), 103),
            ("vault_world", ("accepted", "world-room"), 41), ("vault_world", ("accepted", "recover"), True),
            ("vault_world", ("refused", "NO_HP"), True), ("vault_world", ("restarts",), 0),
            ("vault_world", ("partial",), 7), ("vault_world", ("rooms", "4"), 10),
            ("vault_world", ("zones", "10"), 0), ("vault_world", ("rewards", "recipe"), 36),
            ("vault_world", ("rewards", "merged"), 29), ("vault_world", ("rewards", "gear"), True),
            ("vault_restart", ("passed", 1), "retries"), ("vault_restart", ("rejected",), 55),
        ):
            data = check.read(name, check.HERE)
            target = data
            for k in path[:-1]:
                target = target[k]
            target[path[-1]] = value
            with self.subTest(name=name, path=path, value=value), self.assertRaises(ValueError):
                check.evidence(name, data)

    def test_redistribution(self):
        for name, key, a, b in (
            ("arena_replay", "sizes", 2, 3), ("arena_replay", "counts", "cleared", "defeated"),
            ("arena_replay", "actions", "elite_maul", "mini_boss_maul"),
            ("advance_replay", "coverage", "defeatedElite", "defeatedMini"),
            ("vault_world", "accepted", "abandon-world", "recover"),
            ("vault_world", "refused", "STALE_FORM", "WRONG_ZONE"),
            ("vault_world", "outcomes", "cleared", "site_cleared"),
            ("vault_world", "rewards", "recipe", "gear"),
        ):
            data = check.read(name, check.HERE)
            data[key][a] -= 1
            data[key][b] += 1
            with self.subTest(name=name, key=key), self.assertRaises(ValueError):
                check.evidence(name, data)

    def test_bindings(self):
        probes, entries = self.build["probe_sha256"], self.build["observations"]
        wrong_role = probes.copy()
        wrong_role["sitegate"] = wrong_role.pop("advance_replay")
        for bad in (None, {}, "1"*64, wrong_role, dict(probes, extra="4"*64), dict(probes, arena_replay="")):
            with self.assertRaises(ValueError):
                check.verify_build(dict(self.build, probe_sha256=bad))
        for name in entries:
            missing = entries.copy()
            del missing[name]
            with self.subTest(missing=name), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, observations=missing))
            with patch.dict(entries[name], result_sha256="0"*64), \
                    self.assertRaisesRegex(ValueError, "recorded " + name):
                check.observations(self.build)
            for other in {*probes.values(), GAME} - {entries[name]["binary_sha256"]}:
                with self.subTest(name=name, other=other), patch.dict(entries[name], binary_sha256=other), \
                        self.assertRaises(ValueError):
                    check.verify_build(self.build)
        for duplicate in (GAME, probes["arena_replay"]):
            with patch.dict(probes, vault_replay=duplicate), \
                    patch.dict(entries["vault_replay"], binary_sha256=duplicate), \
                    self.assertRaises(ValueError):
                check.verify_build(self.build)

    def test_rebound_result(self):
        # Even an updated file hash cannot turn reference-only results into a comparison.
        raw = json.dumps(dict(check.read("vault_replay", check.HERE), compared=False)).encode()
        self.build["observations"]["vault_replay"]["result_sha256"] = sha256(raw).hexdigest()
        read_bytes = Path.read_bytes
        with patch.object(Path, "read_bytes", lambda p: raw if p.stem == "vault_replay" else read_bytes(p)), \
                self.assertRaisesRegex(ValueError, "vault_replay compared"):
            check.observations(self.build)

    def test_sources(self):
        with patch.object(check, "SOURCE_COUNT", None):
            check.verify_build(self.build)
            with self.assertRaises(ValueError):
                check.verify_build(dict(self.build, source_count=True))
        sources = self.build["source_sha256"]
        for name in ("realm/sitegate/probe/src/main.rt", "realm/vault/src/data.rt",
                     "realm/checks/vault-world.mjs", "realm/app/src/ruins.rt"):
            with patch.dict(sources), self.assertRaises(ValueError):
                sources["unrelated.py"] = sources.pop(name)
                check.verify_build(self.build)
        with patch.object(Path, "read_bytes", return_value=b"later checkout") as read, \
                patch.object(Path, "is_file", return_value=True):
            check.verify_build(self.build)
            read.assert_not_called()
            with self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(self.build, True)
            self.build["source_sha256"] = dict.fromkeys(check.SOURCES, sha256(b"later checkout").hexdigest())
            check.verify_build(self.build, True)

    def test_external_timings(self):
        root = check.HERE / "external"
        files = {root / "timing.json": json.dumps(timings()).encode(),
                 root / "repeat.json": json.dumps(timings(2)).encode()}
        argv = ["check.py", "--timings", str(root)]
        with patch.object(Path, "read_bytes", lambda path: files[path]), patch.object(sys, "argv", argv), \
                patch("builtins.print") as output:
            check.main()
            self.assertEqual(output.call_args.args, tuple(check.table(timings(), timings(2))))
            files[check.HERE / "build.json"] = json.dumps(self.build).encode()
            with patch.object(sys, "argv", [*argv, "--verify-sources"]), patch.object(check, "verify_build") as verify:
                check.main()
                verify.assert_called_once_with(self.build, True)
            files[root / "repeat.json"] = b'{"warmups":4,"warmups":4}'
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                check.main()

    def test_recorded_report(self):
        first, repeat = timings(), timings(2)
        files = {"build": self.build, "timing": first, "repeat": repeat}
        report = "\n".join(check.table(first, repeat))
        read_bytes = Path.read_bytes

        def read(path):
            return json.dumps(files[path.stem]).encode() if path.stem in files else read_bytes(path)

        with patch.object(Path, "read_bytes", read), patch.object(sys, "argv", ["check.py"]), \
                patch.object(Path, "read_text", return_value=report) as text, patch("builtins.print") as output:
            check.main()
            self.assertEqual(output.call_args.args, tuple(report.splitlines()))
            for bad in ("", report + "\n" + report, report.splitlines()[0]):
                text.return_value = bad
                with self.assertRaises(ValueError):
                    check.main()
            first["binary_sha256"] = repeat["binary_sha256"] = "c"*64
            with self.assertRaisesRegex(ValueError, "recorded binary"):
                check.main()


if __name__ == "__main__":
    unittest.main()
