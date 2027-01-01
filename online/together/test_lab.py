"""What can be checked without Docker: names, orders for containers, and that every scenario stands on the page."""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

from online.together import lab, results

HERE = Path(__file__).parent


class Laboratory(unittest.TestCase):
    def refuses(self, *words, says):
        said = io.StringIO()
        with contextlib.redirect_stderr(said), self.assertRaises(SystemExit) as end:
            lab.main(list(words))
        self.assertEqual(end.exception.code, 2)
        self.assertIn(says, said.getvalue())

    def test_refuses_what_it_does_not_know(self):
        self.refuses("original", "blood", says="invalid choice")
        self.refuses("original", "original", "weel", says="unknown scenario weel")
        self.refuses("original", "rattle", says="needs --server")
        self.refuses("later", "later", says="needs --later")
        self.refuses("original", "later", "numbers", says="the original cannot play")

    def test_the_page_shows_the_published_counts(self):
        counts = json.loads((results.HERE / "results/commands.json").read_text(encoding="utf8"))
        page = results.PAGE.read_text(encoding="utf8")
        names = {"rattle-rattle": "Two Rattle servers", "later-rattle": "Later TypeScript server and Rattle server"}
        for run in counts["runs"]:
            sent = [run["sent"].pop(name, 0) for name in
                    ("PUBSUB CHANNELS", "PUBLISH socket.io-request", "PUBLISH socket.io-response", "PING")]
            self.assertEqual(run["sent"], {})
            row = names[run["servers"]], run["program"], "one" if run["openPages"] else "none", run["minutes"], *sent, sum(sent)
            self.assertIn("\n| " + " | ".join(map(str, row)) + " |\n", page)

    def test_the_page_shows_the_published_plays(self):
        plays = json.loads(results.PLAYS.read_text(encoding="utf8"))
        page = results.PAGE.read_text(encoding="utf8")
        self.assertEqual(results.filled(page, plays), page)
        for pair, scenes in results.together(plays).items():
            self.assertEqual(sorted(scenes), lab.playable(pair.split("-")), pair)
        with self.assertRaisesRegex(ValueError, "twice"):
            results.together(plays | {"added": [plays]})

    def test_every_scenario_is_explained(self):
        page = (HERE / "README.md").read_text(encoding="utf-8")
        for name in lab.scenarios():
            self.assertIn(f"| [{name}](scenarios/{name}.mjs) |", page)

    def test_only_finished_runs_can_be_published(self):
        pair, commit = "rattle-later", "c0"
        late = {"scenario": "words", "check": "late pin", "good": False}
        done = {"completed": [["words", 1]]}
        end = {"pair": pair, "later": commit, "requested": ["words"], "running": {"a": True, "b": True}, "exit": 1}

        def read(*records):
            with patch.object(Path, "read_text", return_value="\n".join(map(json.dumps, records))):
                return results.read(pair, "play.log", commit)

        self.assertFalse(read(late, done, end)["words"][0]["good"])
        good = late | {"good": True}
        self.assertTrue(read(good, done, end | {"exit": 0})["words"][0]["good"])
        for records in [(late, done), (late, end), (good, done, end), (late, done, end, late),
                        (late, late, done, end), (late, {"completed": []}, end),
                        (late, done, end | {"pair": "original-rattle"}), (late, done, end | {"later": None}),
                        (late, done, end | {"requested": ["words", "boss"]}),
                        (late, done, end | {"exit": 137}),
                        (late, done, end | {"running": {"a": True, "b": False}})]:
            with self.subTest(records=records), self.assertRaises(ValueError):
                read(*records)

    def test_orders_reach_only_known_containers(self):
        # A stand-in for Docker prints nothing and ends with 0. The scenario prints what it was told.
        docker = [sys.executable, "-c", "import sys; sys.exit(sys.argv[1:] != ['kill', 'second'])"]
        play = "for order in ['b kill', 'b rm', 'a kill']:\n    print('@' + order, flush=True)\n    print('told', input(), flush=True)"
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = lab.play([sys.executable, "-c", play], docker, {"a": "first", "b": "second"}, None)
        self.assertEqual((code, said.getvalue()), (0, "told done\ntold refused\ntold refused\n"))

    def test_the_database_gets_only_known_files(self):
        service = Mock()
        self.assertEqual(lab.applied(service, "balanced"), "done")
        self.assertEqual(lab.applied(service, "numbers"), "refused 'numbers'")
        service.sql.assert_called_once_with(b"\\set VERBOSITY default\n" + lab.FILES["balanced"].read_bytes(), timeout=60)
        service.sql.side_effect = lab.CommandError("ERROR:  Nothing was changed\nHINT:  Look")
        self.assertEqual(lab.applied(service, "original"), "refused ERROR: Nothing was changed HINT: Look")


if __name__ == "__main__":
    unittest.main()
