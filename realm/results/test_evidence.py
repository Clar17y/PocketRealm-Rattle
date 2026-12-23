"""Reject incomplete or incompatible samples before comparing run times."""
import unittest

from check import read, table, validate, validate_sources


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.data = read("timing")
        self.binary = read("build")["binary_sha256"]

    def test_complete_pair(self):
        self.assertEqual(len(table([self.data, read("repeat")], self.binary)), 7)

    def test_wrong_program_or_incomplete_process(self):
        with self.assertRaisesRegex(ValueError, "binary"):
            validate(self.data, "0" * 64)
        self.data["processes"][3]["samples_ns"].pop()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            validate(self.data, self.binary)

    def test_phase_and_duration(self):
        row = self.data["processes"][0]["samples_ns"][0]
        row["turns"] = True
        with self.assertRaisesRegex(ValueError, "time"):
            validate(self.data, self.binary)
        row["turns"] = row.pop("turns")
        with self.assertRaisesRegex(ValueError, "order"):
            validate(self.data, self.binary)

    def test_state_and_replay_mismatch(self):
        for field in ("save_sha256", "responses_sha256"):
            changed = read("repeat")
            for g in changed["processes"][::4]:
                g[field] = "a" * 64
            with self.assertRaisesRegex(ValueError, "different"):
                table([self.data, changed], self.binary)

    def test_short_or_invalid_manifest(self):
        build = read("build")
        paths = build["source_sha256"]
        prior = paths.pop("realm/rest/src/tests.rt")
        with self.assertRaisesRegex(ValueError, "source manifest"):
            validate_sources(build, False)
        paths["../outside"] = prior
        with self.assertRaisesRegex(ValueError, "bad source"):
            validate_sources(build, False)
