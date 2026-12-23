"""Regression cases for selecting the intended numerical function and batch attribution."""
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
from urllib.parse import urlsplit
from urllib.request import url2pathname

import batch
from diagnostics import challenge_logs
from mutations import BAZEL, edit_body

SOURCE = """//! Call `pub fn complete(n: u32)` for the full result.
fn previous(n: u32) -> u32
{
    n + 1
}
pub fn complete(n: u32) -> u32
    ensures { result ≡ n + 1 }
{
    n + 1
}
"""


def _rattle_stderr(pkg_posix, function, goals, examples=(), *, truncated=False):
    lines = [
        f"error: `{function}` has goals that its tactic doesn't prove",
        f"  --> {pkg_posix}/src/lib.rt:42:1",
        "   |",
        f"42 | fn {function}()",
        "   | ^",
    ]
    for goal in goals:
        lines.append(f"    goal {goal}, line 50 : result ≡ specs.{function}")
        if goal in examples:
            lines.append("      -- The hypotheses hold, and the goal fails, where it asks for exactness")
    if truncated:
        return "\n".join(lines) + "\n"
    lines.extend([
        "    if a goal is false, fix the code, its contract or an invariant",
        "    otherwise answer each goal in proofs/, like this:",
        "",
        "found 1 error",
    ])
    return "\n".join(lines) + "\n"


def _failure_detail(label, mnemonic="RattleTheorem"):
    return {
        "message": (
            f"rattle failed: error executing {mnemonic} command "
            f"(from _library rule target {label}) bazel-out/k8-fastbuild/bin/rattle theorem"
        ),
        "spawn": {"code": "NON_ZERO_EXIT", "spawnExitCode": 1},
    }


def _action_event(label, primary_output, stderr_path, *, mnemonic="RattleTheorem", exit_code=1,
                  success=None, config_id="cfg1", action_config_id=None, failure_label=None,
                  include_stderr=True):
    action = {
        "type": mnemonic,
        "exitCode": exit_code,
        "label": label,
        "failureDetail": _failure_detail(failure_label or label, mnemonic),
    }
    if action_config_id is not None:
        action["configuration"] = {"id": action_config_id}
    if success is not None:
        action["success"] = success
    if include_stderr:
        action["stderr"] = {"name": "stderr", "uri": Path(stderr_path).resolve().as_uri()}
    return {
        "id": {
            "actionCompleted": {
                "primaryOutput": primary_output,
                "label": label,
                "configuration": {"id": config_id},
            }
        },
        "action": action,
    }


def _target_event(label, action_events, *, success=None, config_id="cfg1", extra_children=()):
    children = [
        {"actionCompleted": ev["id"]["actionCompleted"]}
        for ev in action_events
    ]
    children.extend(extra_children)
    completed = {}
    if success is not None:
        completed["success"] = success
    else:
        completed["outputGroup"] = [{"name": "default", "incomplete": True}]
    event = {
        "id": {
            "targetCompleted": {
                "label": label,
                "configuration": {"id": config_id},
            }
        },
        "completed": completed,
    }
    if children:
        event["children"] = children
    return event


def _finished_event(code=1, name="BUILD_FAILURE"):
    return {
        "id": {"buildFinished": {}},
        "finished": {"exitCode": {"code": code, "name": name}},
    }


def _write_bep(path, events):
    lines = [ev if isinstance(ev, str) else json.dumps(ev) for ev in events]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _uri_path(uri):
    return Path(url2pathname(urlsplit(uri).path))


class Selection(unittest.TestCase):
    def test_only_the_requested_body_changes(self):
        changed = edit_body(SOURCE, "complete", "n + 1", "n + 2")
        self.assertEqual(changed, SOURCE.removesuffix("1\n}\n") + "2\n}\n")
        self.assertEqual(edit_body(SOURCE, "previous", "n + 1", "n"), SOURCE.replace("n + 1", "n", 1))

    def test_missing_or_ambiguous_declaration(self):
        for text in (SOURCE.split("\npub fn")[0], SOURCE + SOURCE):
            with self.assertRaisesRegex(ValueError, "one declaration"):
                edit_body(text, "complete", "n + 1", "n")

    def test_missing_body_cannot_select_the_next_function(self):
        with self.assertRaises(ValueError):
            edit_body(SOURCE.replace("\n{\n", " {\n", 1), "previous", "n + 1", "n")

    def test_noop_or_ambiguous_change(self):
        with self.assertRaises(ValueError):
            edit_body(SOURCE, "complete", "n + 1", "n + 1")
        with self.assertRaises(ValueError):
            edit_body(SOURCE.replace("n + 1", "(n + 1) + (n + 1)"), "complete", "n + 1", "n")


class BatchOptions(unittest.TestCase):
    def test_defaults_and_env_resolution(self):
        self.assertEqual(batch.resolve_options(env={}), (3, False))
        self.assertEqual(batch.resolve_options(env={"RATTLE_CONTROL_JOBS": "2", "RATTLE_CONTROL_SERIAL": "1"}), (2, True))
        self.assertEqual(batch.batch_options([], env={"RATTLE_CONTROL_JOBS": "1"}), {"jobs": 1, "serial": False})
        self.assertEqual(batch.batch_options(["--serial", "--jobs", "2"], env={"RATTLE_CONTROL_JOBS": "1"}),
                         {"jobs": 2, "serial": True})

    def test_rejects_unbounded_or_invalid_options(self):
        for bad_jobs in (0, -1, 4, True):
            with self.assertRaises(ValueError):
                batch.resolve_options(jobs=bad_jobs, env={})
        for env in ({"RATTLE_CONTROL_JOBS": "4"}, {"RATTLE_CONTROL_JOBS": "abc"}, {"RATTLE_CONTROL_SERIAL": "maybe"}):
            with self.assertRaises(ValueError):
                batch.resolve_options(env=env)


class BatchAttribution(unittest.TestCase):
    def _build_fixture(self, tmp, crate="demo"):
        root = Path(tmp)
        parent = root / "proof_controls_unit"
        parent.mkdir()
        faults = {
            "alpha": ("fn_a", "a", "b"),
            "beta": ("fn_b", "c", "d"),
            "gamma": ("fn_c", "e", "f"),
        }

        def goals(name):
            if name == "beta":
                return ["returns-clause-exact"], ["returns-clause-exact"]
            if name == "gamma":
                return ["returns-clause-exact", "returns-clause-refused"], []
            return ["returns-clause-exact"], []

        return root, parent, crate, faults, goals

    def _run_with_events(self, root, parent, crate, faults, goals, event_builder, *, rc=1, jobs=3,
                         bazel_output=b"raw bazel batch output\n"):
        calls = []

        def fake_package(folder, c, name, changes):
            self.assertEqual(c, crate)
            dest = folder / name
            dest.mkdir(parents=True, exist_ok=True)
            return dest.relative_to(root)

        def fake_runner(cmd, cwd, stdout, stderr):
            calls.append((cmd, cwd))
            if bazel_output:
                stdout.write(bazel_output)
                stdout.flush()
            bep_arg = next(a for a in cmd if a.startswith("--build_event_json_file="))
            bep_path = Path(bep_arg.split("=", 1)[1])
            targets = [a for a in cmd if a.startswith("//")]
            events = event_builder(targets, bep_path.parent)
            if events is not None:
                _write_bep(bep_path, events)
            return subprocess.CompletedProcess(cmd, rc)

        with mock.patch.object(batch, "ROOT", root), \
             mock.patch.object(batch, "package", side_effect=fake_package), \
             mock.patch.object(batch.subprocess, "run", side_effect=fake_runner), \
             mock.patch.object(batch, "reject") as mock_reject, \
             mock.patch("sys.stdout", new=io.StringIO()) as out:
            try:
                batch.reject_batch(parent, crate, faults, goals, jobs=jobs, serial=False)
            except Exception:
                mock_reject.assert_not_called()
                raise
            return calls, mock_reject, out.getvalue()

    def _valid_events(self, targets, work_dir, faults, goals, crate="demo", include_tests=True):
        events = []
        by_name = {f"/{name}:{crate}": name for name in faults}
        for idx, target in enumerate(targets):
            pkg_posix = target.removeprefix("//").split(":", 1)[0]
            name = next(n for suffix, n in by_name.items() if target.endswith(suffix))
            fn = faults[name][0]
            exp_goals, exp_witnesses = goals(name)
            stderr_p = work_dir / f"stderr-{idx}.txt"
            stderr_p.write_text(_rattle_stderr(pkg_posix, fn, exp_goals, exp_witnesses), encoding="utf-8")
            primary = _action_event(
                target,
                f"bazel-out/k8-fastbuild/bin/{pkg_posix}/{crate}.theorem",
                stderr_p,
                action_config_id="cfg1",
            )
            act_list = [primary]
            events.append(primary)
            if include_tests:
                tests_stderr = work_dir / f"stderr-{idx}-tests.txt"
                tests_stderr.write_text(_rattle_stderr(pkg_posix, fn, exp_goals, exp_witnesses), encoding="utf-8")
                tests_ev = _action_event(
                    f"{target}.tests",
                    f"bazel-out/k8-fastbuild/bin/{pkg_posix}/{crate}.tests.theorem",
                    tests_stderr,
                    action_config_id="cfg1",
                )
                act_list.append(tests_ev)
                events.append(tests_ev)
            events.append(_target_event(target, act_list, extra_children=[{"namedSet": {"id": str(idx)}}]))
        events.append(_finished_event())
        return events

    def test_batch_happy_path_replaces_stale_logs_and_passes_challenge_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)
            controls_dir = root / "ordered" / crate / "controls"
            controls_dir.mkdir(parents=True)
            (controls_dir / "alpha.log").write_text("stale content", encoding="utf-8")

            calls, mock_reject, output = self._run_with_events(
                root, parent, crate, faults, goals,
                lambda targets, wd: self._valid_events(targets, wd, faults, goals, crate),
            )
            mock_reject.assert_not_called()
            self.assertEqual(len(calls), 1)
            cmd, cwd = calls[0]
            self.assertEqual(cwd, root)
            self.assertEqual(cmd[:6], [*BAZEL, "build", "--keep_going", "--jobs=3"])
            self.assertIn("PASS alpha, rejected returns-clause-exact", output)
            self.assertIn("PASS gamma, rejected returns-clause-exact, returns-clause-refused", output)
            self.assertNotIn("stale content", (controls_dir / "alpha.log").read_text(encoding="utf-8"))
            self.assertEqual(sorted(p.name for p in controls_dir.iterdir()), ["alpha.log", "beta.log", "gamma.log"])
            self.assertFalse((root / "ordered" / crate / ".failed").exists())
            with mock.patch("sys.stdout", new=io.StringIO()) as chal_out:
                challenge_logs(controls_dir, faults, goals)
            self.assertIn("PASS 12 corrupted diagnostics refused", chal_out.getvalue())

    def test_serial_mode_uses_single_fault_reject(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)
            with mock.patch.object(batch, "ROOT", root), \
                 mock.patch.object(batch, "reject") as mock_reject:
                batch.reject_batch(parent, crate, faults, goals, serial=True, jobs=2, source="realm/demo")
            self.assertEqual([c.kwargs for c in mock_reject.call_args_list], [{"jobs": 2, "source": "realm/demo"}] * 3)
            self.assertEqual(mock_reject.call_count, 3)
            self.assertEqual([c.args[2] for c in mock_reject.call_args_list], ["alpha", "beta", "gamma"])

    def test_source_path_is_independent_of_the_bazel_target_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)
            # Stop at the packaging boundary, before invoking the real compiler.
            with mock.patch.object(batch, "package", side_effect=ValueError("stop")) as make:
                with self.assertRaisesRegex(ValueError, "stop"):
                    batch.reject_batch(parent, crate, faults, goals, source="realm/demo", serial=False)
                make.assert_called_once_with(parent, "realm/demo", "alpha", [faults["alpha"]])

    def test_unreadable_utf8_retains_diagnostics_and_identifies_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)

            def invalid_stderr(targets, wd):
                events = self._valid_events(targets, wd, faults, goals, crate)
                (wd / "stderr-1.txt").write_bytes(b"invalid \xff")
                return events

            with self.assertRaisesRegex(ValueError, "raw failed batch diagnostics") as caught:
                self._run_with_events(root, parent, crate, faults, goals, invalid_stderr)
            self.assertIsInstance(caught.exception.__cause__, UnicodeDecodeError)
            self.assertEqual(len(list((root / "ordered" / crate / ".failed").glob("*/bep.json"))), 1)
            self.assertFalse((root / "ordered" / crate / "controls" / "alpha.log").exists())

    def test_rejects_passing_mutation_and_preserves_prior_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)
            controls_dir = root / "ordered" / crate / "controls"
            controls_dir.mkdir(parents=True)
            prior = "prior valid gamma log\n"
            prior_log = controls_dir / "gamma.log"
            prior_log.write_text(prior, encoding="utf-8")

            def events(targets, wd):
                evs = self._valid_events(targets[:-1], wd, faults, goals, crate)[:-1]
                evs.append(_target_event(targets[-1], [], success=True))
                evs.append(_finished_event())
                return evs

            with self.assertRaisesRegex(ValueError, "succeeded"):
                self._run_with_events(root, parent, crate, faults, goals, events)
            self.assertEqual(prior_log.read_text(encoding="utf-8"), prior)
            self.assertFalse((controls_dir / "alpha.log").exists())

    def test_preserves_prior_logs_on_late_companion_and_bep_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)
            controls_dir = root / "ordered" / crate / "controls"
            controls_dir.mkdir(parents=True)
            prior_alpha = "last known good alpha\n"
            prior_beta = "last known good beta\n"
            (controls_dir / "alpha.log").write_text(prior_alpha, encoding="utf-8")
            (controls_dir / "beta.log").write_text(prior_beta, encoding="utf-8")

            # Late companion diagnostic failure on the final target (gamma.tests)
            def late_bad_companion(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=True)
                last = targets[-1]
                pkg_last = last.removeprefix("//").split(":", 1)[0]
                tests_act = next(ev for ev in evs if ev["id"].get("actionCompleted", {}).get("label") == f"{last}.tests")
                _uri_path(tests_act["action"]["stderr"]["uri"]).write_text(
                    _rattle_stderr(pkg_last, "wrong_fn", ["returns-clause-exact"]),
                    encoding="utf-8",
                )
                return evs

            with self.assertRaisesRegex(ValueError, "Unexpected rejection"):
                self._run_with_events(root, parent, crate, faults, goals, late_bad_companion)

            self.assertEqual((controls_dir / "alpha.log").read_text(encoding="utf-8"), prior_alpha)
            self.assertEqual((controls_dir / "beta.log").read_text(encoding="utf-8"), prior_beta)
            self.assertEqual(sorted(p.name for p in controls_dir.iterdir()), ["alpha.log", "beta.log"])

            failed_runs = list((root / "ordered" / crate / ".failed").glob("batch_*"))
            self.assertEqual(len(failed_runs), 1)
            self.assertEqual(sorted(p.name for p in failed_runs[0].iterdir()), ["bazel.log", "bep.json"])
            self.assertIn("raw bazel batch output", (failed_runs[0] / "bazel.log").read_text(encoding="utf-8"))

            # Missing BEP preserves prior logs unchanged
            with self.assertRaisesRegex(ValueError, "Missing BEP file"):
                self._run_with_events(root, parent, crate, faults, goals, lambda _t, _wd: None)
            self.assertEqual((controls_dir / "alpha.log").read_text(encoding="utf-8"), prior_alpha)
            self.assertEqual((controls_dir / "beta.log").read_text(encoding="utf-8"), prior_beta)

            # Invalid BEP JSON preserves prior logs unchanged
            with self.assertRaisesRegex(ValueError, "Malformed BEP JSON"):
                self._run_with_events(root, parent, crate, faults, goals, lambda _t, _wd: ["{not-json"])
            self.assertEqual((controls_dir / "alpha.log").read_text(encoding="utf-8"), prior_alpha)
            self.assertEqual((controls_dir / "beta.log").read_text(encoding="utf-8"), prior_beta)

    def test_file_uri_one_pass_decoding_and_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)

            # Literal "%20" in filename becomes "%2520" in URI; one-pass decoding must find it.
            def percent_literal(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                first_act = next(ev for ev in evs if "actionCompleted" in ev["id"])
                pkg0 = targets[0].removeprefix("//").split(":", 1)[0]
                literal_path = wd / "stderr%20literal.txt"
                literal_path.write_text(_rattle_stderr(pkg0, "fn_a", ["returns-clause-exact"]), encoding="utf-8")
                uri = literal_path.resolve().as_uri()
                self.assertIn("%2520", uri)
                first_act["action"]["stderr"]["uri"] = uri
                return evs

            self._run_with_events(root, parent, crate, faults, goals, percent_literal)

            valid_uri = (root / "dummy.txt").resolve().as_uri()
            bad_uris = [
                "http://localhost/stderr.txt",
                "https://example.com/stderr.txt",
                "data:text/plain;base64,YWJj",
                "file://remote-host/tmp/stderr.txt",
                "file:relative/stderr.txt",
                f"{valid_uri}?query=1",
                f"{valid_uri}?",
                f"{valid_uri}#frag",
                f"{valid_uri}#",
            ]
            for bad_uri in bad_uris:
                def with_bad_uri(targets, wd, uri=bad_uri):
                    evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                    first_act = next(ev for ev in evs if "actionCompleted" in ev["id"])
                    first_act["action"]["stderr"]["uri"] = uri
                    return evs

                with self.subTest(uri=bad_uri):
                    with self.assertRaisesRegex(ValueError, "Unsupported BEP stderr URI"):
                        self._run_with_events(root, parent, crate, faults, goals, with_bad_uri)

    def test_rejects_duplicate_json_keys_in_bep(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)

            def dup_finish_key(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)[:-1]
                evs.append('{"id":{"buildFinished":{}},"finished":{"exitCode":{"code":0,"code":1,"name":"BUILD_FAILURE"}}}')
                return evs

            with self.assertRaisesRegex(ValueError, "Duplicate JSON key 'code'"):
                self._run_with_events(root, parent, crate, faults, goals, dup_finish_key)

            def dup_action_key(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                raw = json.dumps(evs[0]).replace('"exitCode": 1', '"success": true, "success": false, "exitCode": 1', 1)
                return [raw, *evs[1:]]

            with self.assertRaisesRegex(ValueError, "Duplicate JSON key 'success'"):
                self._run_with_events(root, parent, crate, faults, goals, dup_action_key)

    def test_rejects_contradictory_config_ids_and_action_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)

            # targetCompleted config differs from child actionCompleted config
            def mismatched_target_cfg(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                target_ev = next(ev for ev in evs if "targetCompleted" in ev["id"])
                target_ev["id"]["targetCompleted"]["configuration"]["id"] = "cfg-other"
                return evs

            with self.assertRaisesRegex(ValueError, "Contradictory configuration id"):
                self._run_with_events(root, parent, crate, faults, goals, mismatched_target_cfg)

            # actionCompleted id config differs from action payload config
            def mismatched_action_cfg(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                act_ev = next(ev for ev in evs if "actionCompleted" in ev["id"])
                act_ev["action"]["configuration"] = {"id": "cfg-other"}
                return evs

            with self.assertRaisesRegex(ValueError, "Contradictory configuration id"):
                self._run_with_events(root, parent, crate, faults, goals, mismatched_action_cfg)

            # Contradictory action.primaryOutput
            def mismatched_primary_output(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                act_ev = next(ev for ev in evs if "actionCompleted" in ev["id"])
                act_ev["action"]["primaryOutput"] = {"pathPrefix": ["bazel-out", "k8-fastbuild", "bin"], "name": "other.theorem"}
                return evs

            with self.assertRaisesRegex(ValueError, "Contradictory action primaryOutput"):
                self._run_with_events(root, parent, crate, faults, goals, mismatched_primary_output)

            # Contradictory failureDetail.spawn.spawnExitCode
            def mismatched_spawn_exit(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                act_ev = next(ev for ev in evs if "actionCompleted" in ev["id"])
                act_ev["action"]["failureDetail"]["spawn"]["spawnExitCode"] = 2
                return evs

            with self.assertRaisesRegex(ValueError, "Contradictory failureDetail.spawn.spawnExitCode"):
                self._run_with_events(root, parent, crate, faults, goals, mismatched_spawn_exit)

            # Boolean exitCode (True == 1 in Python) must be rejected
            def bool_exit_code(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                act_ev = next(ev for ev in evs if "actionCompleted" in ev["id"])
                act_ev["action"]["exitCode"] = True
                return evs

            with self.assertRaisesRegex(ValueError, "Unexpected exit code True"):
                self._run_with_events(root, parent, crate, faults, goals, bool_exit_code)

            # Contradictory buildFinished.overallSuccess=True with BUILD_FAILURE
            def overall_success_conflict(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                evs[-1]["finished"]["overallSuccess"] = True
                return evs

            with self.assertRaisesRegex(ValueError, "Contradictory buildFinished overallSuccess"):
                self._run_with_events(root, parent, crate, faults, goals, overall_success_conflict)

    def test_rejects_zero_or_unexpected_exit_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)
            for code in (0, 2):
                with self.assertRaisesRegex(RuntimeError, f"got {code}"):
                    self._run_with_events(
                        root, parent, crate, faults, goals,
                        lambda targets, wd: self._valid_events(targets, wd, faults, goals, crate),
                        rc=code,
                    )

    def test_rejects_syntax_error_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)

            def events(targets, wd):
                evs = self._valid_events(targets[:-1], wd, faults, goals, crate)[:-1]
                target = targets[-1]
                pkg_posix = target.removeprefix("//").split(":", 1)[0]
                err = wd / "syntax.txt"
                err.write_text(f"error: expected an expression\n  --> {pkg_posix}/src/lib.rt:10:1\n", encoding="utf-8")
                syn = _action_event(target, f"bazel-out/k8-fastbuild/bin/{pkg_posix}/{crate}.rtb",
                                    err, mnemonic="RattleBodies")
                evs.extend([syn, _target_event(target, [syn]), _finished_event()])
                return evs

            with self.assertRaisesRegex(ValueError, "Unexpected failed action type 'RattleBodies'"):
                self._run_with_events(root, parent, crate, faults, goals, events)

    def test_rejects_missing_foreign_and_duplicate_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)
            with self.assertRaisesRegex(ValueError, "Missing targetCompleted"):
                self._run_with_events(
                    root, parent, crate, faults, goals,
                    lambda targets, wd: self._valid_events(targets[:-1], wd, faults, goals, crate),
                )

            def foreign(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate)[:-1]
                evs.append(_target_event("//other/pkg:demo", [], success=True))
                evs.append(_finished_event())
                return evs

            with self.assertRaisesRegex(ValueError, "foreign targetCompleted"):
                self._run_with_events(root, parent, crate, faults, goals, foreign)

            def duplicate(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate)
                target_ev = next(ev for ev in evs if "targetCompleted" in ev["id"])
                return evs[:-1] + [target_ev, evs[-1]]

            with self.assertRaisesRegex(ValueError, "Duplicate targetCompleted"):
                self._run_with_events(root, parent, crate, faults, goals, duplicate)

    def test_rejects_truncated_aborted_and_missing_stderr(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)
            with self.assertRaisesRegex(ValueError, "buildFinished"):
                self._run_with_events(
                    root, parent, crate, faults, goals,
                    lambda targets, wd: self._valid_events(targets, wd, faults, goals, crate)[:-1],
                )
            with self.assertRaisesRegex(ValueError, "Aborted"):
                self._run_with_events(
                    root, parent, crate, faults, goals,
                    lambda targets, wd: self._valid_events(targets, wd, faults, goals, crate)[:-1]
                    + [{"id": {"targetConfigured": {"label": targets[0]}}, "aborted": {"reason": "USER_INTERRUPTED"}},
                       _finished_event()],
                )

            def truncated(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate)
                first_act = next(ev for ev in evs if "actionCompleted" in ev["id"])
                pkg_posix = targets[0].removeprefix("//").split(":", 1)[0]
                p = _uri_path(first_act["action"]["stderr"]["uri"])
                p.write_text(_rattle_stderr(pkg_posix, "fn_a", ["returns-clause-exact"], truncated=True),
                             encoding="utf-8")
                return evs

            with self.assertRaisesRegex(ValueError, "Truncated or incomplete"):
                self._run_with_events(root, parent, crate, faults, goals, truncated)

            def missing_stderr_file(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                first_act = next(ev for ev in evs if "actionCompleted" in ev["id"])
                _uri_path(first_act["action"]["stderr"]["uri"]).unlink()
                return evs

            with self.assertRaisesRegex(ValueError, "Missing BEP stderr file"):
                self._run_with_events(root, parent, crate, faults, goals, missing_stderr_file)

            def duplicate_action(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                first_act = next(ev for ev in evs if "actionCompleted" in ev["id"])
                return [first_act] + evs

            with self.assertRaisesRegex(ValueError, "Duplicate actionCompleted"):
                self._run_with_events(root, parent, crate, faults, goals, duplicate_action)

    def test_rejects_cross_attributed_stderr_and_mismatched_witness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)

            def swapped(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                pkg_b = targets[1].removeprefix("//").split(":", 1)[0]
                first_act = next(ev for ev in evs if "actionCompleted" in ev["id"])
                p = _uri_path(first_act["action"]["stderr"]["uri"])
                p.write_text(_rattle_stderr(pkg_b, "fn_a", ["returns-clause-exact"]), encoding="utf-8")
                return evs

            with self.assertRaisesRegex(ValueError, "does not reference"):
                self._run_with_events(root, parent, crate, faults, goals, swapped)

            def missing_witness(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                pkg_b = targets[1].removeprefix("//").split(":", 1)[0]
                act_b = next(ev for ev in evs if ev["id"].get("actionCompleted", {}).get("label") == targets[1])
                p = _uri_path(act_b["action"]["stderr"]["uri"])
                p.write_text(_rattle_stderr(pkg_b, "fn_b", ["returns-clause-exact"], examples=()), encoding="utf-8")
                return evs

            with self.assertRaisesRegex(ValueError, "Solver evidence differs"):
                self._run_with_events(root, parent, crate, faults, goals, missing_witness)

            def unexpected_witness(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                pkg_a = targets[0].removeprefix("//").split(":", 1)[0]
                act_a = next(ev for ev in evs if ev["id"].get("actionCompleted", {}).get("label") == targets[0])
                p = _uri_path(act_a["action"]["stderr"]["uri"])
                p.write_text(_rattle_stderr(pkg_a, "fn_a", ["returns-clause-exact"],
                                            examples=("returns-clause-exact",)), encoding="utf-8")
                return evs

            with self.assertRaisesRegex(ValueError, "Solver evidence differs"):
                self._run_with_events(root, parent, crate, faults, goals, unexpected_witness)

    def test_rejects_only_tests_failing_or_unattributed_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)

            def only_tests(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=True)
                t0 = targets[0]
                filtered = []
                for ev in evs:
                    if ev["id"].get("actionCompleted", {}).get("label") == t0:
                        continue
                    if ev["id"].get("targetCompleted", {}).get("label") == t0:
                        ev["children"] = [c for c in ev["children"] if c.get("actionCompleted", {}).get("label") != t0]
                    filtered.append(ev)
                return filtered

            with self.assertRaisesRegex(ValueError, "Missing primary RattleTheorem"):
                self._run_with_events(root, parent, crate, faults, goals, only_tests)

            def stray_action(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=False)
                stray_err = wd / "stray.txt"
                stray_err.write_text(_rattle_stderr("other/pkg", "fn_x", ["returns-clause-exact"]), encoding="utf-8")
                stray = _action_event("//other/pkg:demo", "bazel-out/k8-fastbuild/bin/other/pkg/demo.theorem", stray_err)
                return evs[:-1] + [stray, evs[-1]]

            with self.assertRaisesRegex(ValueError, "Unattributed failed actions"):
                self._run_with_events(root, parent, crate, faults, goals, stray_action)

    def test_rejects_mismatched_companion_tests_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, parent, crate, faults, goals = self._build_fixture(tmp)

            def bad_tests(targets, wd):
                evs = self._valid_events(targets, wd, faults, goals, crate, include_tests=True)
                t0 = targets[0]
                pkg0 = t0.removeprefix("//").split(":", 1)[0]
                tests_act = next(ev for ev in evs if ev["id"].get("actionCompleted", {}).get("label") == f"{t0}.tests")
                p = _uri_path(tests_act["action"]["stderr"]["uri"])
                p.write_text(_rattle_stderr(pkg0, "wrong_fn", ["returns-clause-exact"]), encoding="utf-8")
                return evs

            with self.assertRaisesRegex(ValueError, "Unexpected rejection"):
                self._run_with_events(root, parent, crate, faults, goals, bad_tests)


if __name__ == "__main__":
    unittest.main()
