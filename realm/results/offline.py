"""Offline controls that the result tests of several areas share. A test class names the check module of its area."""
from hashlib import sha256
from pathlib import Path
from secrets import token_hex
from unittest.mock import patch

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


class Recorded:
    """For an area with one probe. The build record is invented, everything else is the saved one."""
    check = None
    # How many files the area adds, and earlier files that it cannot do without.
    added, needed = 0, ()

    @classmethod
    def setUpClass(cls):
        for target in ("subprocess.Popen", "socket.socket"):
            cls.enterClassContext(patch(target, side_effect=AssertionError("offline reader")))
        check = cls.check
        binaries = dict.fromkeys(check.PROBES, "b"*64) | dict.fromkeys(check.GAMES, "a"*64)
        cls.build = dict(binary_sha256="a"*64, probe_sha256="b"*64, contract_commit=check.CONTRACT,
                         source_sha256={p: digest(check.REALM.parent / p) for p in check.SOURCES},
                         source_count=len(check.SOURCES), binary_bytes=2345678,
                         observations={name: dict(binary_sha256=binary, result_sha256=digest(check.HERE / f"{name}.json"))
                                       for name, binary in binaries.items()},
                         native_targets=60, native_tests=710, app_tests=250, added_faults=40, added_witnesses=26,
                         successful_builds=[dict(run="trial", revision="1"*40, wall_s=1.5, peak_kib=7),
                                            dict(run="last", revision="2"*40, wall_s=1234.5, peak_kib=7654321)],
                         verification=dict(parts=40, wall_s=2345.6, total_s=6789.1, peak_kib=1234567, faults_refused=410))

    def test_manifest(self):
        check, sources = self.check, self.build["source_sha256"]
        check.verify_build(self.build, verify_sources=True)
        self.assertEqual((len(check.ADDED), len(sources)), (self.added, len(check.PRIOR) + self.added))
        # Another area of the same release adds a file, and the count has to follow.
        with patch.dict(sources, {"other.rt": "1"*64}):
            check.verify_build(dict(self.build, source_count=len(sources)))
            with self.assertRaisesRegex(ValueError, "inputs"):
                check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "source count"):
            check.verify_build({k: v for k, v in self.build.items() if k != "source_count"})
        for path in (*check.ADDED, *self.needed):
            with self.subTest(path=path), patch.dict(sources), self.assertRaisesRegex(ValueError, "inputs"):
                sources["other.rt"] = sources.pop(path)
                check.verify_build(self.build)
        for path in check.ADDED:
            wrong = {path: "0"*64, **{k: v for k, v in sources.items() if k != path}}
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Recorded source differs"):
                check.verify_build(dict(self.build, source_sha256=wrong), verify_sources=True)
        for change in (dict(contract_commit="f"*40), dict(source_count=len(sources) + 1), dict(native_tests=True),
                       dict(binary_sha256="b"*64), dict(probe_sha256="c"*64), dict(probe_sha256=dict.fromkeys(check.PROBES, "b"*64))):
            with self.subTest(keys=list(change)), self.assertRaises(ValueError):
                check.verify_build(dict(self.build, **change))

    def test_executable_and_result_bindings(self):
        check, records = self.check, self.build["observations"]
        check.recorded.observations(self.build, check.HERE, check.evidence)
        for name, record in records.items():
            with self.subTest(name=name):
                with patch.dict(record, binary_sha256="e"*64), self.assertRaisesRegex(ValueError, name):
                    check.verify_build(self.build)
                other = next(n for n in records if n != name)
                with (patch.dict(record, result_sha256=records[other]["result_sha256"]),
                      self.assertRaisesRegex(ValueError, name)):
                    check.recorded.observations(self.build, check.HERE, check.evidence)
                with patch.dict(records), self.assertRaisesRegex(ValueError, "observations"):
                    del records[name]
                    check.verify_build(self.build)
        with self.assertRaisesRegex(ValueError, "unknown observation"):
            check.evidence("mail_restart", {})

    def test_changed_observations(self):
        self.assertEqual(set(self.check.EXPECTED), {*self.check.PROBES, *self.check.GAMES})
        for name in self.check.EXPECTED:
            data = read(name, self.check.HERE)
            for wrong in (*changes(data), dict(data, csrf=token_hex(32))):
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                    self.check.evidence(name, wrong)

    def test_report_table_and_figures(self):
        check, build = self.check, self.build
        lines, known = check.coverage_table(), check.statements()
        # These sentences do not depend on the build, so a draft has them too.
        check.recorded.check_report((check.HERE / "REPORT.md").read_text(encoding="utf8"), lines, known)
        sentences = known + check.figures(build)

        def observe(text, build=build):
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
        full, builds = build["verification"], build["successful_builds"]
        changed = [{key: build[key]+1} for key in ("added_faults", "added_witnesses", "binary_bytes", "native_targets",
                                                   "native_tests", "app_tests", "source_count")]
        changed += [dict(verification=dict(full, **{key: full[key]+1})) for key in full]
        changed += [dict(successful_builds=[dict(builds[0], wall_s=1.6), builds[1]]),
                    dict(successful_builds=[builds[0], dict(builds[1], revision="3"*40)])]
        for change in changed:
            with self.subTest(keys=list(change)), self.assertRaisesRegex(ValueError, "stale figure"):
                observe(lines + sentences, build | change)
