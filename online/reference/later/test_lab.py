"""What can be checked without Docker: what is refused, where the files go, and that the page fits the recordings."""
from collections import Counter
import contextlib
import gzip
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest import mock

from online.reference import lab as usual
from online.reference.later import lab

HERE = Path(__file__).parent
SUITE = "later-raid-sets"
VERSION = next(version for version in lab.VERSIONS if SUITE in version.suites)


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
                output = Path(argv[argv.index("--output") + 1])
                (output / f"{SUITE}.json.gz").write_bytes(b"new")
                (output / "environment.json").write_text('{"node": "v0"}')
            return code

        with mock.patch.object(usual, "main", main), mock.patch.object(usual, "copy_code") as copy, \
                mock.patch.object(lab, "_run") as run, mock.patch.object(lab, "image", return_value="later:1"):
            self.assertEqual(lab.main(list(words)), code)
            self.assertIs(usual.copy_code, copy)
        copy.assert_called_once_with(["docker"], "node", True)
        self.assertEqual(run.call_args.args[:4], ("docker", "exec", "-i", "node"))
        with tarfile.open(fileobj=io.BytesIO(run.call_args.kwargs["data"])) as archive:
            self.assertEqual({name: archive.extractfile(name).read() for name in archive.getnames()}, lab.files(VERSION))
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
        old = {VERSION.commit: {"node": "old"}, "another": {"node": "v1"}}
        for code in (1, 0):
            with tempfile.TemporaryDirectory() as folder, mock.patch.object(lab, "files", return_value={"case": b"play"}), \
                    mock.patch.object(lab, "suites", return_value=[SUITE]), mock.patch.object(lab, "HERE", Path(folder)):
                (Path(folder) / "environment.json").write_text(json.dumps(old))
                _, image = self.run_lab("--game", "repo", "record", SUITE, code=code)
                made = {path.name: path.read_bytes() for path in Path(folder).iterdir()}
            self.assertEqual(image, "later:1")
            self.assertEqual(json.loads(made.pop("environment.json")), old if code else old | {VERSION.commit: {"node": "v0"}})
            self.assertEqual(made, {} if code else {f"{SUITE}.json.gz": b"new"})

    def test_every_recording_belongs_to_one_later_version(self):
        self.assertEqual(sorted(suite for version in lab.VERSIONS for suite in version.suites), lab.suites())
        made = json.loads((HERE / "environment.json").read_text(encoding="utf8"))
        self.assertEqual(list(made), [version.commit for version in lab.VERSIONS])
        for commit, environment in made.items():
            self.assertIn(f"pocketrealm-reference:{commit[:8]}", environment["images"])

    def test_every_version_plays_its_own_cases(self):
        with mock.patch.object(lab, "play", side_effect=[1, 0]) as play:
            self.assertEqual(lab.main(["replay", "later-announced", "later-costs", SUITE]), 1)
        self.assertEqual([call.args[1:] for call in play.call_args_list],
                         [(lab.VERSIONS[0], ["later-costs", SUITE]), (lab.VERSIONS[2], ["later-announced"])])

    def test_a_version_brings_its_tables_and_routes_and_the_lists_without_an_order(self):
        for version, tables, routes, lists in [(lab.VERSIONS[0], 1, 0, 2), (lab.VERSIONS[1], 3, 4, 2), (lab.VERSIONS[2], 8, 0, 3),
                                               (lab.VERSIONS[3], 6, 7, 3)]:
            files = lab.files(version)
            self.assertIn(f"{87 + tables}, 'expected the original 87 tables and {tables} more'".encode(), files["reference/storage.mjs"])
            known = json.loads((usual.HERE / "recordings/routes.json").read_bytes())["included"]
            self.assertEqual(len(json.loads(files["reference/recordings/routes.json"])["included"]), len(known) + routes)
            unordered = files["reference/compare.mjs"].split(b"const unordered = new Set([")[1].split(b"])")[0]
            self.assertEqual(len(unordered.split(b", ")), lists)

    def test_the_page_tells_what_is_recorded(self):
        page = (HERE / "README.md").read_text(encoding="utf8")
        for version in lab.VERSIONS:
            self.assertIn(version.commit, page)
        for suite in lab.suites():
            with gzip.open(HERE / f"{suite}.json.gz") as stream:
                recording = json.load(stream)
            self.assertEqual(recording["suite"], suite)
            self.assertIn(f"| [{suite}]({suite}.mjs) | {len(recording['steps'])} |", page)

    def test_the_page_counts_second_hits_and_splashes(self):
        with gzip.open(HERE / f"{SUITE}.json.gz") as stream:
            recording = json.load(stream)
        lines = set()

        def look(value, moment=None):
            """Answers and rows repeat the rounds of a room, so each line of the log counts once."""
            if isinstance(value, dict):
                if "phases" in value:
                    moment = value["roomIndex"], value["round"]
                if str(value.get("actionLabel")).endswith((" (double hit)", " (splash)")):
                    action, bonus = value["actionLabel"][:-1].split(" (")
                    lines.add((bonus, moment, value["playerId"], action, value.get("targetMobId") or value.get("targetPlayerId")))
                value = list(value.values())
            for one in value if isinstance(value, list) else ():
                look(one, moment)

        look(recording["steps"])
        page = (HERE / "README.md").read_text(encoding="utf8")
        hits, splashes = ([line for line in lines if line[0] == bonus] for bonus in ("double hit", "splash"))
        most = max(Counter(line[:4] for line in hits).values())
        self.assertIn(f"- {len(hits)} second hits after all four kinds of attack in the archer's plan. One shot hits {most} enemies twice.", page)
        self.assertEqual({line[3] for line in hits}, {"Aimed Shot", "Scatter Shot", "Barbed Arrow", "Normal Attack"})
        self.assertIn(f"- {len(splashes)} splashes after both kinds of heals", page)
        self.assertEqual({line[3] for line in splashes}, {"Heal Ally", "Minor Heal"})


if __name__ == "__main__":
    unittest.main()
