"""Offline controls for the account manifest, three saved observations and the timings."""
from copy import deepcopy
from hashlib import pbkdf2_hmac, sha256
from itertools import count
import json
from pathlib import Path
import re
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.accounts.results import check
    import friend_restart as party
from realm.field.results.check import read


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class Accounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        cls.binaries = dict(zip((*check.PROBES, *check.GAMES), "bca"))
        cls.build = dict(binary_sha256="a"*64, probe_sha256={name: cls.binaries[name]*64 for name in check.PROBES},
                         contract_commit=check.CONTRACT,
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=len(check.SOURCES), binary_bytes=2345678,
                         observations={name: dict(binary_sha256=letter*64, result_sha256=digest(check.HERE / f"{name}.json"))
                                       for name, letter in cls.binaries.items()},
                         native_targets=60, native_tests=710, app_tests=250, added_faults=35, added_witnesses=20,
                         successful_builds=[dict(run="trial", revision="1"*40, wall_s=1.5, peak_kib=7),
                                            dict(run="last", revision="2"*40, wall_s=1234.5, peak_kib=7654321)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567,
                                           faults_refused=410))

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        self.assertEqual((len(check.ADDED), len(sources)), (33, len(check.PRIOR) + 33))
        for path in (*check.ADDED, "realm/app/src/session.rt", "realm/app/src/party.rt", "realm/app/src/casino_store.rt",
                     "realm/app/src/bosses.rt", "realm/save/src/lib.rt", "realm/checks/friend_restart.py"):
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
        with self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build({k: v for k, v in self.build.items() if k != "source_count"})
        probes = self.build["probe_sha256"]
        for change in (dict(contract_commit="f"*40), dict(source_count=887), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256="b"*64),
                       dict(probe_sha256=dict(probes, digest_replay="b"*64)), dict(probe_sha256=dict(probes, rank_replay="e"*64))):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                with patch.dict(record, binary_sha256="e"*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "account_replay" if name == "account_restart" else "account_restart"
                with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                      self.assertRaisesRegex(ValueError, name)):
                    check.recorded.observations(self.build, check.HERE, check.evidence)
                with patch.dict(records), self.assertRaisesRegex(ValueError, "observations"):
                    del records[name]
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
            data = read(name, check.HERE)
            for wrong in (*changes(data), dict(data, csrf=token_hex(32))):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, wrong)

    def test_accounting(self):
        rules, hashes = (read(name, check.HERE) for name in check.PROBES)
        for name, report in zip(check.PROBES, (rules, hashes)):
            source = (check.REALM / f"checks/{name}.mjs").read_text(encoding="utf-8")
            self.assertTrue(report["compared"])
            self.assertTrue(all(report[stream] in source for stream in ("input_sha256", "output_sha256")))
            self.assertEqual(len(set(report["negativeControls"])), len(report["negativeControls"]))
        kinds = ("passwords", "attemptWindows", "recoveryWindows", "signIns", "entries", "codes", "sessions", "settings",
                 "unknownSettings", "defaults", "rarities", "health", "rests", "comparisons")
        self.assertTrue(all(rules[kind] > 0 for kind in kinds))
        self.assertEqual(sum(rules[kind] for kind in kinds), rules["rows"])
        self.assertTrue(0 < rules["taxedRests"] < rules["rests"])
        self.assertEqual(hashes["sha256"] + hashes["hmac"] + hashes["pbkdf2"], hashes["rows"])

    def test_the_campaign_report_holds_only_counts(self):
        played = read("account_restart", check.HERE)
        self.assertIs(played.pop("secretsSearched"), True)
        self.assertTrue(all(type(value) is int and value > 0 for value in played.values()))
        self.assertIsNone(re.search(r"[0-9a-f]{32}", json.dumps(played)))

    def test_report_table_and_figures(self):
        # The draft already states what does not depend on the build.
        draft = (check.HERE / "REPORT.md").read_text(encoding="utf8")
        check.check_report(draft, check.statements())
        lines, sentences = check.coverage_table(), check.statements() + check.figures(self.build)

        def observe(text, build=self.build):
            with patch.object(Path, "read_text", return_value="\n".join(text)):
                check.observations(build)
        observe(lines + sentences)
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with self.assertRaisesRegex(ValueError, "coverage"):
                observe(damaged + sentences)
        for sentence in sentences:
            for damaged in (sentences + [sentence], [s for s in sentences if s != sentence]):
                with self.subTest(sentence=sentence), self.assertRaisesRegex(ValueError, "stale figure"):
                    observe(lines + damaged)
        full, builds = self.build["verification"], self.build["successful_builds"]
        changed = [{key: self.build[key]+1} for key in (
            "added_faults", "added_witnesses", "binary_bytes", "native_targets", "native_tests", "app_tests", "source_count")]
        changed += [dict(verification=dict(full, **{key: full[key]+1})) for key in full]
        changed += [dict(successful_builds=[dict(builds[0], **change), builds[1]])
                    for change in (dict(revision="3"*40), dict(wall_s=1.6), dict(peak_kib=1))]
        changed += [dict(successful_builds=[builds[0], dict(builds[1], **change)])
                    for change in (dict(revision="3"*40), dict(wall_s=1234.6))]
        for change in changed:
            with self.subTest(keys=list(change)), self.assertRaisesRegex(ValueError, "stale figure"):
                observe(lines + sentences, self.build | change)


class Timings(unittest.TestCase):
    def recording(self):
        time = count(1_000_000)
        return dict(binary_sha256="a"*64, rounds=1_000_000, groups=5, members=4, samples_ns={
            mode: [next(time) for _ in range(200 if mode == "page" else 20)] for mode in check.bench.MODES})

    def test_workload(self):
        bench = check.bench
        self.assertEqual((bench.GROUPS, len(set(bench.NAMES)), bench.PAGES, bench.ROUNDS), (5, 4, 10, 1_000_000))
        self.assertEqual(set(bench.MODES), set(check.MODES))
        self.assertEqual(check.validate(self.recording()), "a"*64)
        # Importing the campaign does not put its recording of replies into the measured path.
        self.assertEqual(party.frame.__module__, "friend_restart")

    def test_a_password_counts_only_with_all_its_rounds(self):
        def stored(rounds, done, password=party.PASSWORD):
            return rounds.to_bytes(4, "little") + bytes(16) + pbkdf2_hmac("sha256", password.encode(), bytes(16), done)
        full = check.bench.ROUNDS
        self.assertTrue(check.bench.opens(stored(full, full), party.PASSWORD))
        for raw in (stored(full, 1), stored(1, 1), stored(full, full, "another password")):
            self.assertFalse(check.bench.opens(raw, party.PASSWORD))

    def test_timing_mutations(self):
        run = self.recording()
        samples = run["samples_ns"]
        for target, changes in (
                (run, dict(binary_sha256="bad", rounds=1, groups=4, members=5, samples_ns=[])),
                (run, dict(rounds=1e6, groups=5.0, members=True, extra=1)),
                (samples, dict(create=samples["create"][1:], sign_in=samples["wrong"] * 2, wrong=[0]*20, unknown=[1.5]*20)),
                (samples, dict(page=samples["page"][1:], sign_in=[True]*20, wrong=[2**63]*20, unknown=["1"]*20, create=None)),
                (samples, dict(csrf=[1]*20))):
            for key, value in changes.items():
                with self.subTest(key=key), patch.dict(target, {key: value}), self.assertRaises(ValueError):
                    check.validate(run)

    def test_repeat(self):
        first = self.recording()
        repeat = deepcopy(first)
        with self.assertRaisesRegex(ValueError, "duplicate timings"):
            check.table(first, repeat)
        for times in repeat["samples_ns"].values():
            times[0] += 1
        lines = check.table(first, repeat)
        self.assertEqual(len(lines), 2 + len(check.MODES))
        self.assertIn("| Sign in (ms) | 20 | 1.0001 | 1.0001 | 1.0001 | 1.0001 |", lines)
        with patch.dict(repeat, binary_sha256="b"*64), self.assertRaisesRegex(ValueError, "different binary"):
            check.table(first, repeat)


if __name__ == "__main__":
    unittest.main()
