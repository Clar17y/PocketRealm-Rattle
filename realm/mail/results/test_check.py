"""Offline controls for the mail release reader and its four saved captures."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from secrets import token_hex
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.mail.results import check
import mail_restart
import mail_stress


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def identity():
    records = {}
    for name in ("mail_replay", "arrival_compare", "mail_restart", "mail_stress"):
        records[name] = dict(binary_sha256=("b" if name == "mail_replay" else "a")*64,
                             result_sha256=digest(check.HERE / f"{name}.json"))
    return dict(binary_sha256="a"*64, probe_sha256={"mail_replay": "b"*64},
                contract_commit="07b856d80dd8b54651c527f78b82e71d4fec4661",
                source_sha256={name: digest(check.REALM.parent / name) for name in check.SOURCES},
                source_count=809, observations=records)


class Mail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        cls.build = identity()

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        earlier = check.read("build", check.REALM / "tokens/results")["source_sha256"]
        self.assertEqual(len(earlier.keys() | set(check.PRIOR)), 791)
        self.assertEqual(len(set(check.ADDED) - set(check.PRIOR)), 18)
        self.assertEqual(len(sources), 809)
        for name in (*check.ADDED, "realm/http/src/lib.rt", "realm/http/src/tests.rt", "realm/save/src/lib.rt",
                     "realm/app/src/party.rt", "realm/app/src/state.rt", "realm/style.css",
                     "realm/checks/arrival_compare.py", "realm/gifts/src/tests.rt", "realm/checks/friends_bench.py"):
            with self.subTest(name=name), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(name)
                check.verify_build(self.build)
        for name in check.ADDED:
            wrong = {name: "0"*64}
            wrong.update((k, v) for k, v in sources.items() if k != name)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(dict(self.build, source_sha256=wrong), verify_sources=True)
        for change in (dict(contract_commit="f"*40), dict(source_count=791), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256={"gift_replay": "b"*64})):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                swapped = "a" if name == "mail_replay" else "b"
                with patch.dict(record, binary_sha256=swapped*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "mail_restart" if name == "arrival_compare" else "arrival_compare"
                with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                      self.assertRaisesRegex(ValueError, name)):
                    check.recorded.observations(self.build, check.HERE, check.evidence)
                with patch.dict(records), self.assertRaisesRegex(ValueError, "observations"):
                    del records[name]
                    check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("gift_restart", {})

    def test_local_forecasts(self):
        # Supply only the count from the separate original-service comparison.
        # The Python fixture still constructs and hashes every state itself.
        with patch.object(mail_restart.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout=b"10")):
            restart = mail_restart.run(None)
        keys = ("checkpoints", "damaged", "recoveries", "saves_sha256")
        self.assertEqual(restart, {"http": False, **{k: check.EXPECTED["mail_restart"][k] for k in keys}})
        stress = mail_stress.run(["--reference-only"])
        saved = {k: v for k, v in check.EXPECTED["mail_stress"].items() if k not in ("pages", "refused")}
        self.assertEqual(stress, dict(saved, mode="reference"))

    def test_service_accounting(self):
        data = check.read("mail_replay", check.HERE)
        histories, verbs = data["histories"], data["verbs"]
        self.assertEqual(sum(verbs.values()), data["rows"])
        self.assertEqual(sum(h["rows"] for h in histories), data["rows"])
        self.assertEqual(sum(h["refused"] for h in histories), sum(data["errors"].values()))
        self.assertEqual(verbs["START"], len(histories))
        # A revision follows each start and mutation attempt, plus two final retention checks.
        self.assertEqual(verbs["REV"], sum(verbs[k] for k in ("START", "SEND", "READ", "DEL")) + 2)
        coverage = {k: data[k] for k in ("histories", "verbs", "errors", "peakUnread", "repeatedDeletes",
                                         "aborted", "hiddenBoth", "observations")}
        raw = json.dumps(coverage, separators=(",", ":"), ensure_ascii=False).encode()
        self.assertEqual(sha256(raw).hexdigest(), data["coverage_sha256"])

    def test_equal_totals_wrong_history(self):
        for field in ("name", "rows", "read", "refused"):
            data = check.read("mail_replay", check.HERE)
            a, b = data["histories"][-2:]
            a[field], b[field] = b[field], a[field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "mail_replay"):
                check.evidence("mail_replay", data)
        for key, x, y in (("verbs", "GET", "COUNT"), ("errors", "NOT_FRIENDS", "BLOCKED"),
                          ("negativeControls", 0, 1), ("observations", "sameAccount", "missingSender")):
            data = check.read("mail_replay", check.HERE)
            data[key][x], data[key][y] = data[key][y], data[key][x]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "mail_replay"):
                check.evidence("mail_replay", data)

    def test_changed_observations(self):
        for name, expected in check.EXPECTED.items():
            for key, value in expected.items():
                if type(value) is bool:
                    wrong = int(value)
                elif type(value) is int:
                    wrong = value + 1
                elif key.endswith("_sha256"):
                    wrong = "d"*64
                else:
                    wrong = {"mode": "reference", "revision": "f"*40}.get(key)
                with self.subTest(name=name, field=key), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, dict(expected, **{key: wrong}))
        for field in ("players", "rows", "sent", "read", "deleted", "refused"):
            data = deepcopy(check.EXPECTED["mail_replay"])
            data["histories"][0][field] = float(data["histories"][0][field])
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "mail_replay"):
                check.evidence("mail_replay", data)

    def test_private_fields_with_matching_hash(self):
        for name in check.EXPECTED:
            data = deepcopy(check.EXPECTED[name])
            target = data["histories"][0] if name == "mail_replay" else data
            target["body"] = token_hex(32)
            raw = json.dumps(data).encode()
            record = dict(result_sha256=sha256(raw).hexdigest())
            with patch.object(Path, "read_bytes", return_value=raw), self.assertRaises(ValueError) as failure:
                check.recorded.observations(dict(observations={name: record}), check.HERE, check.evidence)
            self.assertTrue(str(failure.exception) == name)

    def test_report_coverage(self):
        lines = check.coverage_table()
        for damaged in (lines*2, lines[1:], lines[:-1], [*lines[:2], *reversed(lines[2:])]):
            with (patch.object(Path, "read_text", return_value="\n".join(damaged)),
                  self.assertRaisesRegex(ValueError, "coverage")):
                check.observations(self.build)

    def test_release_record(self):
        # The Friends and Legendary family gear tests cover the rules shared by every release record.
        build = check.read("build", check.HERE)
        check.observations(build)
        with patch.object(check, "RELEASE", "0"*64), self.assertRaisesRegex(ValueError, "release record"):
            check.observations(build)


if __name__ == "__main__":
    unittest.main()
