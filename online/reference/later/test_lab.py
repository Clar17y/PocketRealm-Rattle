"""What can be checked without Docker: what is refused, where the files go, and that the page fits the recordings."""
import contextlib
import gzip
import io
import json
from pathlib import Path
import tarfile
import unittest
from unittest import mock

from online.reference import lab as usual
from online.reference.later import lab

HERE = Path(__file__).parent
SUITE = "later-raid-sets"


class Later(unittest.TestCase):
    def refuses(self, *words, says):
        said = io.StringIO()
        with contextlib.redirect_stderr(said), self.assertRaises(SystemExit) as end:
            lab.main(list(words))
        self.assertEqual(end.exception.code, 2)
        self.assertIn(says, said.getvalue())

    def test_refuses_what_it_does_not_know(self):
        self.refuses("replay", "guild", says="invalid choice")
        self.refuses("--server", "program", "record", SUITE, says="--server needs a replay")
        self.refuses("--server-env", "A=b", "replay", SUITE, says="--server-env needs --server")

    def run_lab(self, *words, code=0):
        """Runs a command in which the usual lab only copies its files, and maybe writes a recording."""
        calls = []

        def main(argv):
            calls.append((argv, usual.IMAGE))
            usual.copy_code(["docker"], "node", True)
            if "--output" in argv:
                (Path(argv[argv.index("--output") + 1]) / f"{SUITE}.json.gz").write_bytes(b"new")
            return code

        with mock.patch.object(usual, "main", main), mock.patch.object(usual, "copy_code") as copy, \
                mock.patch.object(lab, "_run") as run, mock.patch.object(lab, "image", return_value="later:1"):
            self.assertEqual(lab.main(list(words)), code)
            self.assertIs(usual.copy_code, copy)
        copy.assert_called_once_with(["docker"], "node", True)
        self.assertEqual(run.call_args.args[:4], ("docker", "exec", "-i", "node"))
        with tarfile.open(fileobj=io.BytesIO(run.call_args.kwargs["data"])) as archive:
            self.assertEqual({name: archive.extractfile(name).read() for name in archive.getnames()}, lab.files())
        return calls[0]

    def test_a_program_plays_the_recording_without_the_later_version(self):
        argv, image = self.run_lab("--game", "repo", "--server", "program", "--server-env", "A=b", "replay", SUITE, code=1)
        self.assertEqual(argv, ["--game", "repo", "--server", "program", "--server-env", "A=b", "replay", SUITE])
        self.assertEqual(image, usual.IMAGE)

    def test_the_later_version_plays_its_own_recording(self):
        argv, image = self.run_lab("--game", "repo", "replay", SUITE)
        self.assertEqual(argv, ["--game", "repo", "--original-image", "later:1", "replay", SUITE])
        self.assertEqual(image, usual.IMAGE)

    def test_only_a_complete_recording_takes_the_place_of_the_old_one(self):
        for code in (1, 0):
            with mock.patch.object(lab.shutil, "copy") as copy:
                _, image = self.run_lab("--game", "repo", "record", SUITE, code=code)
            self.assertEqual(image, "later:1")
            self.assertEqual([(Path(old).name, new) for old, new in (call.args for call in copy.mock_calls)],
                             [] if code else [(f"{SUITE}.json.gz", HERE)])

    def test_the_page_tells_what_is_recorded(self):
        page = (HERE / "README.md").read_text(encoding="utf8")
        self.assertIn(lab.COMMIT, page)
        for suite in lab.suites():
            with gzip.open(HERE / f"{suite}.json.gz") as stream:
                recording = json.load(stream)
            self.assertEqual(recording["suite"], suite)
            self.assertIn(f"| [{suite}]({suite}.mjs) | {len(recording['steps'])} |", page)


if __name__ == "__main__":
    unittest.main()
