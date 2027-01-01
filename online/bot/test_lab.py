"""Offline launcher checks. No containers or game checkout needed."""
from contextlib import redirect_stderr, redirect_stdout
import gzip
from io import StringIO
import json
import unittest
from unittest.mock import patch

from online.bot import lab, pair


class LaunchTests(unittest.TestCase):
    def test_record_requires_names_before_setup(self):
        for launcher in (lab, pair):
            with self.subTest(launcher=launcher.__name__), patch.object(launcher, "local_docker") as docker:
                docker.side_effect = AssertionError("record started setup without suite names")
                errors = StringIO()
                with redirect_stderr(errors), self.assertRaises(SystemExit) as result:
                    launcher.main(["record"])
                self.assertEqual(result.exception.code, 2)
                self.assertIn("record requires at least one suite name", errors.getvalue())
                docker.assert_not_called()

    def test_replay_status(self):
        for launcher, names in [(lab, ["start", "lookup"]), (pair, ["pair-link", "pair-duel"])]:
            with self.subTest(launcher=launcher.__name__):
                self.check_replay(launcher, names)

    def check_replay(self, launcher, names):
        with (patch.object(launcher, "local_docker", return_value=("docker",)),
              patch.object(lab.lab, "compile_clock", return_value="Y2xvY2s="),
              patch.object(lab.lab, "certificates", return_value={}),
              patch.object(lab, "container") as container,
              patch.object(lab.lab, "sandbox") as sandbox,
              patch.object(lab.lab, "copy_code"),
              patch.object(lab, "install") as install,
              patch.object(lab.subprocess, "run") as process,
              patch.object(lab, "_run") as read,
              redirect_stderr(StringIO())):
            container.return_value.__enter__.return_value = "node"
            sandbox.return_value.__enter__.return_value = ("node", None, None, None)

            def status(code, *args):
                process.return_value.returncode = code
                return lab.cli(lambda: launcher.main(args or ["replay", *names]))

            self.assertEqual(status(0), 0)
            self.assertEqual(status(2), 2)
            self.assertEqual(status(-9), 2)
            self.assertEqual(status(1, "test"), 2)
            self.assertEqual(status(1, "record", *names), 2)
            read.assert_not_called()
            read.return_value = json.dumps(names)
            self.assertEqual(status(1), 1)
            self.assertIn(f"BOT_REPLAY_MARKER={lab.MARKER}", process.call_args.args[0])
            read.assert_called_once_with("docker", "exec", "node", "cat", lab.MARKER)
            for marker in ("", "[]", "true", json.dumps(names[:1]), json.dumps(names[::-1])):
                read.return_value = marker
                self.assertEqual(status(1), 2)
            self.assertEqual(status(1, "replay"), 2)
            cases = lab.HERE / ("cases" if launcher is lab else "pairs/cases")
            read.return_value = json.dumps([p.stem for p in cases.glob("*.mjs")])
            self.assertEqual(status(1, "replay"), 1)
            read.side_effect = lab.CommandError("missing marker")
            self.assertEqual(status(1), 2)
            if launcher is pair:
                self.assertEqual(install.call_args.kwargs["recordings"], {})
                self.check_native_pair(install, status)

    def check_native_pair(self, install, status):
        from online.server import bot_replay
        suites = {"pair-trouble": [{"name": "retained card"}]}
        with (patch.object(pair, "_run"), patch.object(bot_replay, "paired", return_value=suites) as paired,
              redirect_stdout(StringIO()) as output):
            self.assertEqual(status(0, "--bot", __file__, "replay", "pair-link"), 0)
            self.assertEqual(install.call_args.kwargs["recordings"], {})
            self.assertEqual(status(0, "replay"), 0)
            self.assertEqual(install.call_args.kwargs["recordings"], {})
            self.assertEqual(output.getvalue(), "")
            for names in (["pair-trouble"], []):
                output.seek(0)
                output.truncate()
                self.assertEqual(status(0, "--bot", __file__, "replay", *names), 0)
                paired.assert_called_with(lab.HERE, "pair-trouble")
                self.check_override(output, install, suites)
            # Our own server has a named change too, with the original bot as well.
            with (patch.object(lab.lab, "candidate", return_value={}), patch.object(lab.lab, "with_services"),
                  patch.object(lab.lab, "started"), patch.object(lab.lab, "run_client", return_value=0)):
                for words, names in ((["--server", __file__], ["pair-notices"]),
                                     (["--server", __file__, "--bot", __file__], ["pair-notices", "pair-trouble"])):
                    self.assertEqual(status(0, *words, "replay"), 0)
                    paired.assert_called_with(lab.HERE, *names)

    def check_override(self, output, install, suites):
        from online.server import bot_replay
        self.assertEqual(output.getvalue().strip(), "paired " + bot_replay.marker(suites))
        files = install.call_args.kwargs["recordings"]
        self.assertEqual(list(files), ["bot/pairs/recordings/pair-trouble.json.gz"])
        self.assertEqual(json.loads(gzip.decompress(next(iter(files.values())))), suites["pair-trouble"])

    def test_retry_mapping_matches_saved_registration(self):
        from online.server import bot_replay
        for field, value in (("reporter_discord_user_id", "1500000000000000021"),
                             ("triage_channel_id", "1500000000000000004"),
                             ("thread_id", "1500000000000000090"), ("status", "closed")):
            with self.subTest(field=field), gzip.open(lab.HERE / "pairs/recordings/pair-trouble.json.gz") as stream:
                rows = json.load(stream)
                rows[11]["rows"][0]["after"][field] = value
                with self.assertRaisesRegex(ValueError, "triage retry"):
                    bot_replay.retained_cards(rows)
