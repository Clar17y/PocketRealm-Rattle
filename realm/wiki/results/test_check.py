"""Offline controls for the wiki's manifest, its saved observations and its report."""
from hashlib import sha256
from pathlib import Path
import re
from secrets import token_hex
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
with patch("subprocess.Popen", side_effect=AssertionError("offline import")):
    from realm.wiki.results import check
from realm.field.results.check import read


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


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


class Wiki(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        cls.binaries = dict(zip((*check.PROBES, *check.GAMES), "baaa"))
        cls.build = dict(binary_sha256="a"*64, probe_sha256="b"*64,
                         contract_commit=check.CONTRACT,
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=len(check.SOURCES), binary_bytes=2345678,
                         observations={name: dict(binary_sha256=letter*64, result_sha256=digest(check.HERE / f"{name}.json"))
                                       for name, letter in cls.binaries.items()},
                         native_targets=60, native_tests=710, app_tests=250, added_faults=34, added_witnesses=13,
                         successful_builds=[dict(run="trial", revision="1"*40, wall_s=1.5, peak_kib=7),
                                            dict(run="last", revision="2"*40, wall_s=1234.5, peak_kib=7654321)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567,
                                           faults_refused=410))

    def test_manifest(self):
        check.verify_build(self.build, verify_sources=True)
        sources = self.build["source_sha256"]
        self.assertEqual((len(check.ADDED), len(sources)), (26, len(check.PRIOR) + 26))
        ours = {path.relative_to(check.REALM.parent).as_posix() for path in (check.REALM / "wiki").rglob("*")
                if path.suffix in (".rt", ".antt", ".bazel")}
        self.assertLess(ours, set(check.ADDED))
        for path in (*check.ADDED, "realm/app/src/main.rt", "realm/app/src/page.rt", "realm/app/src/party.rt",
                     "realm/assets.py", "realm/style.css", "realm/land/src/lib.rt", "realm/smith/src/lib.rt",
                     "realm/tactics/src/lib.rt"):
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
        for change in (dict(contract_commit="f"*40), dict(source_count=887), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256="c"*64), dict(probe_sha256=dict(wiki_replay="b"*64))):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        records = self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                with patch.dict(record, binary_sha256="e"*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = "wiki_read" if name == "arrival_compare" else "arrival_compare"
                with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                      self.assertRaisesRegex(ValueError, name)):
                    check.recorded.observations(self.build, check.HERE, check.evidence)
                with patch.dict(records), self.assertRaisesRegex(ValueError, "observations"):
                    del records[name]
                    check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("mail_restart", {})

    def test_changed_observations(self):
        for name in check.EXPECTED:
            data = read(name, check.HERE)
            for wrong in (*changes(data), dict(data, csrf=token_hex(32))):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    check.evidence(name, wrong)

    def test_accounting(self):
        compared, opened = read("wiki_replay", check.HERE), read("wiki_read", check.HERE)
        script = (check.REALM / "checks/wiki_replay.mjs").read_text(encoding="utf-8")
        self.assertTrue(compared["compared"] and compared["expected_sha256"] in script)
        self.assertIn(compared["source_sha256"], (check.REALM / "checks/wiki-original.mjs").read_text(encoding="utf-8"))
        self.assertIn(compared["revision"], check.PINNED)
        # Every part that is missing still has its numbers in the library, and no other part does.
        stand_ins = (check.REALM / "wiki/src/missing.rt").read_text(encoding="utf-8")
        self.assertEqual(compared["missing"], re.findall(r"^pub mod (\w+)", stand_ins, re.M))
        pages = compared["pages"]
        self.assertEqual((len(pages), opened["pages"]), (35, 35))
        for key, value in compared["total"].items():
            self.assertEqual(value, sum(page[key] for page in pages.values()))
        # A number can stand in a cell or a line of its own and in a heading of a table.
        self.assertGreaterEqual(compared["changed_numbers_noticed"], compared["total"]["numbers"])
        self.assertEqual(len({page["sha256"] for page in pages.values()}), 35)
        # The program reads the file that was compared. Only two shields have no text, and no text is left over.
        told = read("lore_read", check.HERE)
        compared = told["compared"]
        self.assertIn(compared["sha256"], (check.REALM / "assets.py").read_text(encoding="utf-8"))
        self.assertIn(compared["revision"], check.PINNED)
        self.assertEqual((compared["without"], compared["unused"]), (["Wayfarer Aegis", "Spiritbound Aegis"], []))
        self.assertEqual([told[kind] for kind in ("creatures", "places")],
                         [compared[kind]["described"] for kind in ("creatures", "places")])
        # The additions change what the pages of the earlier path say and nothing that they do.
        now, before = (read("arrival_compare", check.REALM / area / "results") for area in ("wiki", "worldevents"))
        self.assertEqual([key for key in before if now[key] != before[key]], ["replay_sha256"])
        self.assertEqual(now.keys(), before.keys())

    def test_report(self):
        text = (check.HERE / "REPORT.md").read_text(encoding="utf8")
        # The draft already states what does not depend on the build.
        check.check_report(text, ())
        sentences = check.figures(self.build)
        whole = "\n".join([text, *sentences])
        check.check_report(whole, sentences)
        rows = [line for line in text.splitlines() if check.STATEMENT.fullmatch(line)]
        # No row of the tables misses its page or its line of code.
        self.assertEqual(len(rows), sum(line.startswith("| [") and check.PINNED in line for line in text.splitlines()))
        for row in rows:
            with self.subTest(row=row[:80]), self.assertRaisesRegex(ValueError, "stale figure"):
                check.check_report(text.replace(row + "\n", ""), ())
        lines = check.coverage_table()
        for line in lines:
            with self.subTest(line=line), self.assertRaisesRegex(ValueError, "coverage"):
                check.check_report(text.replace(line + "\n", ""), ())
        for sentence in (*check.statements(text), *sentences):
            for wrong in (whole.replace(sentence, ""), whole + sentence):
                with self.subTest(sentence=sentence), self.assertRaisesRegex(ValueError, "stale figure"):
                    check.check_report(wrong, sentences)


if __name__ == "__main__":
    unittest.main()
