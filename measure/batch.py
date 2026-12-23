"""Run independent negative Rattle checks in one bounded Bazel batch."""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit
from urllib.request import url2pathname

from mutations import BAZEL, ROOT, confirm, package, reject

DEFAULT_JOBS = 3
MAX_JOBS = 3
ENV_JOBS = "RATTLE_CONTROL_JOBS"
ENV_SERIAL = "RATTLE_CONTROL_SERIAL"


def resolve_options(jobs=None, serial=None, env=None):
    """Resolve bounded concurrency and explicit serial mode without silent fallback."""
    env = os.environ if env is None else env
    if serial is None:
        raw_serial = env.get(ENV_SERIAL, "").strip().lower()
        if raw_serial in ("1", "true", "yes"):
            serial = True
        elif raw_serial in ("0", "false", "no", ""):
            serial = False
        else:
            raise ValueError(f"Invalid boolean for {ENV_SERIAL}: {env.get(ENV_SERIAL)!r}")
    elif not isinstance(serial, bool):
        raise ValueError(f"serial must be a bool, got {serial!r}")

    if jobs is None:
        raw_jobs = env.get(ENV_JOBS, "").strip()
        if raw_jobs:
            try:
                jobs = int(raw_jobs)
            except ValueError as exc:
                raise ValueError(f"Invalid integer for {ENV_JOBS}: {raw_jobs!r}") from exc
        else:
            jobs = DEFAULT_JOBS
    if isinstance(jobs, bool) or not isinstance(jobs, int) or not (1 <= jobs <= MAX_JOBS):
        raise ValueError(f"jobs must be an integer between 1 and {MAX_JOBS}, got {jobs!r}")
    return jobs, serial


def batch_options(argv=None, env=None):
    """Parse optional local CLI flags for control scripts."""
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--serial",
        action="store_true",
        default=None,
        help="Run each negative fault in a separate single-target Bazel invocation.",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=None,
        help=f"Maximum concurrent jobs per Bazel invocation (1..{MAX_JOBS}, default {DEFAULT_JOBS}).",
    )
    args = parser.parse_args(argv)
    jobs, serial = resolve_options(jobs=args.jobs, serial=args.serial, env=env)
    return {"jobs": jobs, "serial": serial}


def _bep_uri_path(uri, stream_name, label):
    if not isinstance(uri, str) or not uri:
        raise ValueError(f"Invalid BEP {stream_name} URI for {label}: {uri!r}")
    parsed = urlsplit(uri)
    if (
        parsed.scheme != "file"
        or parsed.netloc not in ("", "localhost")
        or parsed.query
        or parsed.fragment
        or "?" in uri
        or "#" in uri
        or not parsed.path.startswith("/")
    ):
        raise ValueError(f"Unsupported BEP {stream_name} URI for {label}: {uri!r}")
    try:
        decoded = url2pathname(parsed.path)
    except OSError as exc:
        raise ValueError(f"Invalid BEP {stream_name} URI path for {label}: {uri!r}") from exc
    if "\x00" in decoded:
        raise ValueError(f"Invalid BEP {stream_name} URI path for {label}: {uri!r}")
    path = Path(decoded)
    if not path.is_absolute():
        raise ValueError(f"Non-absolute BEP {stream_name} URI for {label}: {uri!r}")
    return path


def _read_bep_file(entry, stream_name, label):
    if not isinstance(entry, dict):
        raise ValueError(f"Invalid BEP {stream_name} descriptor for {label}")
    uri = entry.get("uri")
    contents = entry.get("contents")
    if uri is not None and contents is not None:
        raise ValueError(f"Ambiguous BEP {stream_name} descriptor for {label}")
    if uri is not None:
        path = _bep_uri_path(uri, stream_name, label)
        if not path.is_file():
            raise ValueError(f"Missing BEP {stream_name} file for {label}: {path.name}")
        return path.read_text(encoding="utf-8")
    if contents is not None:
        if not isinstance(contents, str):
            raise ValueError(f"Invalid inline BEP {stream_name} for {label}")
        try:
            return base64.b64decode(contents, validate=True).decode("utf-8")
        except Exception as exc:
            raise ValueError(f"Corrupt inline BEP {stream_name} for {label}") from exc
    raise ValueError(f"Empty BEP {stream_name} descriptor for {label}")


def _load_bep_event(line, index, bep_name):
    def _reject_duplicates(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError(f"Duplicate JSON key {key!r} in BEP on line {index} of {bep_name}")
            obj[key] = value
        return obj

    try:
        event = json.loads(line, object_pairs_hook=_reject_duplicates)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed BEP JSON on line {index} of {bep_name}") from exc
    if not isinstance(event, dict):
        raise ValueError(f"Non-object BEP event on line {index} of {bep_name}")
    return event


def _config_id(container, context):
    if "configuration" not in container or container["configuration"] is None:
        return None
    config = container["configuration"]
    if not isinstance(config, dict):
        raise ValueError(f"Malformed configuration in {context}: {config!r}")
    config_id = config.get("id")
    if not isinstance(config_id, str) or not config_id:
        raise ValueError(f"Missing configuration id in {context}: {config!r}")
    return config_id


def _action_key(action_id):
    if not isinstance(action_id, dict):
        raise ValueError("Malformed actionCompleted id in BEP")
    label = action_id.get("label")
    primary = action_id.get("primaryOutput")
    if not isinstance(label, str) or not label or not isinstance(primary, str) or not primary:
        raise ValueError(f"Incomplete actionCompleted id in BEP: {action_id!r}")
    config_id = _config_id(action_id, f"actionCompleted id for {label}")
    return label, primary, config_id


def _check_primary_output(action, primary_output, action_label):
    raw_po = action.get("primaryOutput")
    if raw_po is None:
        return
    norm_expected = primary_output.replace("\\", "/")
    if isinstance(raw_po, str):
        if raw_po.replace("\\", "/") != norm_expected:
            raise ValueError(f"Contradictory action primaryOutput for {action_label}: {raw_po!r}")
        return
    if not isinstance(raw_po, dict):
        raise ValueError(f"Malformed action primaryOutput for {action_label}: {raw_po!r}")
    name = raw_po.get("name")
    prefix = raw_po.get("pathPrefix")
    if name is not None:
        if not isinstance(name, str) or not name:
            raise ValueError(f"Malformed action primaryOutput name for {action_label}")
        if prefix is not None:
            if not isinstance(prefix, list) or not all(isinstance(part, str) for part in prefix):
                raise ValueError(f"Malformed action primaryOutput pathPrefix for {action_label}")
            joined = "/".join([*prefix, name]).replace("\\", "/")
            if joined != norm_expected:
                raise ValueError(f"Contradictory action primaryOutput for {action_label}: {joined!r}")
        elif norm_expected != name and not norm_expected.endswith(f"/{name}"):
            raise ValueError(f"Contradictory action primaryOutput for {action_label}: {name!r}")
    if raw_po.get("uri") is not None:
        po_path = _bep_uri_path(raw_po["uri"], "primaryOutput", action_label).as_posix()
        if po_path != norm_expected and not po_path.endswith(f"/{norm_expected}"):
            raise ValueError(f"Contradictory action primaryOutput URI for {action_label}")


def _label_in_message(label, message):
    pattern = rf"(?<![\w./:@-]){re.escape(label)}(?![\w./:-])"
    return re.search(pattern, message) is not None


def _extract_action_diagnostic(action_event, target, pkg_posix, crate):
    action_id = action_event["id"]["actionCompleted"]
    action_label, primary_output, id_cfg = _action_key(action_id)
    action = action_event.get("action")
    if not isinstance(action, dict):
        raise ValueError(f"Missing action payload for {action_label}")
    if action.get("label") not in (None, action_label):
        raise ValueError(f"Mismatched action label {action.get('label')!r} != {action_label!r}")
    action_cfg = _config_id(action, f"action payload for {action_label}")
    if id_cfg is not None and action_cfg is not None and action_cfg != id_cfg:
        raise ValueError(f"Contradictory configuration id for {action_label}: {action_cfg!r} != {id_cfg!r}")
    if "success" in action and action["success"] is not False:
        raise ValueError(f"Expected failed action for {action_label}, got success={action['success']!r}")
    if action.get("type") != "RattleTheorem":
        raise ValueError(
            f"Unexpected failed action type {action.get('type')!r} for {target} ({action_label})"
        )
    exit_code = action.get("exitCode")
    if type(exit_code) is not int or exit_code != 1:
        raise ValueError(f"Unexpected exit code {exit_code!r} for {action_label}")
    _check_primary_output(action, primary_output, action_label)

    if action_label == target:
        expected_suffix = f"/{pkg_posix}/{crate}.theorem"
    elif action_label == f"{target}.tests":
        expected_suffix = f"/{pkg_posix}/{crate}.tests.theorem"
    else:
        raise ValueError(f"Foreign failed action {action_label} attributed to {target}")
    if not primary_output.replace("\\", "/").endswith(expected_suffix):
        raise ValueError(
            f"Unexpected primaryOutput {primary_output!r} for {action_label} (expected *{expected_suffix})"
        )

    failure_detail = action.get("failureDetail")
    if not isinstance(failure_detail, dict):
        raise ValueError(f"Missing RattleTheorem failureDetail for {action_label}")
    failure_msg = failure_detail.get("message")
    if not isinstance(failure_msg, str) or "error executing RattleTheorem" not in failure_msg:
        raise ValueError(f"Missing RattleTheorem failureDetail message for {action_label}")
    if not _label_in_message(action_label, failure_msg):
        raise ValueError(f"failureDetail message does not attribute {action_label}")
    spawn = failure_detail.get("spawn")
    if spawn is not None:
        if not isinstance(spawn, dict):
            raise ValueError(f"Malformed failureDetail.spawn for {action_label}")
        if spawn.get("code") not in (None, "NON_ZERO_EXIT"):
            raise ValueError(f"Contradictory failureDetail.spawn.code {spawn.get('code')!r} for {action_label}")
        for field in ("spawnExitCode", "exitCode"):
            if spawn.get(field) is not None and (type(spawn[field]) is not int or spawn[field] != 1):
                raise ValueError(f"Contradictory failureDetail.spawn.{field} {spawn[field]!r} for {action_label}")

    if "stderr" not in action or action["stderr"] is None:
        raise ValueError(f"Missing BEP stderr for {action_label}")
    stderr_text = _read_bep_file(action["stderr"], "stderr", action_label)
    if not stderr_text.strip():
        raise ValueError(f"Empty stderr for {action_label}")

    source_marker = rf"^\s+--> {re.escape(pkg_posix)}/src/lib\.rt:\d+:\d+$"
    if not re.search(source_marker, stderr_text, re.MULTILINE):
        raise ValueError(f"Diagnostic stderr for {action_label} does not reference {pkg_posix}/src/lib.rt")
    if "if a goal is false" not in stderr_text or not stderr_text.rstrip().endswith("found 1 error"):
        raise ValueError(f"Truncated or incomplete theorem diagnostic for {action_label}")

    parts = [failure_msg.rstrip("\n"), stderr_text.rstrip("\n")]
    if action.get("stdout") is not None:
        stdout_text = _read_bep_file(action["stdout"], "stdout", action_label)
        if stdout_text.strip():
            parts.append(stdout_text.rstrip("\n"))
    return "\n".join(parts) + "\n", (id_cfg or action_cfg)


def extract_batch_diagnostics(bep_path, expected_targets, crate):
    """Parse Bazel BEP JSON strictly and return isolated per-target diagnostics."""
    bep_file = Path(bep_path)
    if not bep_file.is_file():
        raise ValueError(f"Missing BEP file: {bep_file.name}")
    raw_lines = [line for line in bep_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not raw_lines:
        raise ValueError(f"Empty BEP file: {bep_file.name}")

    actions_completed = {}
    failed_action_keys = set()
    targets_completed = {}
    finished_events = []

    for index, line in enumerate(raw_lines, start=1):
        event = _load_bep_event(line, index, bep_file.name)
        if "aborted" in event:
            raise ValueError(f"Aborted build event in BEP: {event['aborted']!r}")

        event_id = event.get("id")
        if not isinstance(event_id, dict):
            raise ValueError(f"Missing event id on line {index} of {bep_file.name}")

        if "buildFinished" in event_id:
            finished_events.append(event)
        elif "actionCompleted" in event_id:
            key = _action_key(event_id["actionCompleted"])
            if key in actions_completed:
                raise ValueError(f"Duplicate actionCompleted event in BEP: {key!r}")
            actions_completed[key] = event
            action = event.get("action")
            if not isinstance(action, dict) or action.get("success") is not True:
                failed_action_keys.add(key)
        elif "targetCompleted" in event_id:
            target_id = event_id["targetCompleted"]
            if not isinstance(target_id, dict):
                raise ValueError(f"Malformed targetCompleted id on line {index}")
            if target_id.get("aspect"):
                raise ValueError(f"Unexpected aspect targetCompleted event on line {index}")
            label = target_id.get("label")
            if not isinstance(label, str) or not label:
                raise ValueError(f"Missing label in targetCompleted on line {index}")
            _config_id(target_id, f"targetCompleted for {label}")
            if label in targets_completed:
                raise ValueError(f"Duplicate targetCompleted event for {label}")
            targets_completed[label] = event

    if len(finished_events) != 1:
        raise ValueError(f"Expected one buildFinished event in BEP, found {len(finished_events)}")
    finished = finished_events[0].get("finished")
    if not isinstance(finished, dict):
        raise ValueError("Missing buildFinished payload in BEP")
    if "overallSuccess" in finished and finished["overallSuccess"] is not False:
        raise ValueError(f"Contradictory buildFinished overallSuccess: {finished['overallSuccess']!r}")
    exit_code = finished.get("exitCode")
    if (
        not isinstance(exit_code, dict)
        or type(exit_code.get("code")) is not int
        or exit_code.get("code") != 1
        or exit_code.get("name") != "BUILD_FAILURE"
    ):
        raise ValueError(f"Unexpected BEP buildFinished exitCode: {exit_code!r}")

    expected_set = set(expected_targets)
    actual_set = set(targets_completed)
    missing = sorted(expected_set - actual_set)
    extra = sorted(actual_set - expected_set)
    if missing:
        raise ValueError(f"Missing targetCompleted events in BEP: {missing}")
    if extra:
        raise ValueError(f"Unexpected foreign targetCompleted events in BEP: {extra}")

    used_actions = set()
    diagnostics = {}

    for target, (_name, pkg, _change) in expected_targets.items():
        pkg_posix = pkg.as_posix()
        target_event = targets_completed[target]
        expected_cfg = _config_id(target_event["id"]["targetCompleted"], f"targetCompleted for {target}")
        completed = target_event.get("completed")
        if not isinstance(completed, dict):
            raise ValueError(f"Missing completed payload for {target}")
        if "success" in completed and completed["success"] is not False:
            raise ValueError(f"Expected rejected target, but {target} succeeded")

        children = target_event.get("children")
        if children is None:
            children = []
        if not isinstance(children, list):
            raise ValueError(f"Malformed targetCompleted children for {target}: {children!r}")
        action_refs = []
        for child in children:
            if not isinstance(child, dict):
                raise ValueError(f"Malformed targetCompleted child for {target}: {child!r}")
            if "aborted" in child:
                raise ValueError(f"Aborted child event for {target}: {child!r}")
            if "actionCompleted" in child:
                action_refs.append(child["actionCompleted"])
            elif "namedSet" in child:
                continue
            else:
                raise ValueError(f"Unexpected targetCompleted child for {target}: {child!r}")
        if not action_refs:
            raise ValueError(f"No failed actions attributed to {target}")

        primary_diag = None
        companion_diags = []
        seen_labels = set()
        for ref in action_refs:
            key = _action_key(ref)
            if key not in actions_completed:
                raise ValueError(f"Missing actionCompleted event for {target}: {key!r}")
            if key in used_actions:
                raise ValueError(f"Shared or duplicate action attribution for {target}: {key!r}")
            used_actions.add(key)
            action_label = key[0]
            if action_label in seen_labels:
                raise ValueError(f"Duplicate failed action label {action_label} for {target}")
            seen_labels.add(action_label)
            diag, action_cfg = _extract_action_diagnostic(actions_completed[key], target, pkg_posix, crate)
            if expected_cfg is None:
                expected_cfg = action_cfg
            elif action_cfg is not None and action_cfg != expected_cfg:
                raise ValueError(
                    f"Contradictory configuration id for {target} ({action_label}): {action_cfg!r} != {expected_cfg!r}"
                )
            if action_label == target:
                primary_diag = diag
            else:
                companion_diags.append(diag)

        if primary_diag is None:
            raise ValueError(f"Missing primary RattleTheorem failure for {target}")
        diagnostics[target] = (primary_diag, companion_diags)

    unattributed = sorted(failed_action_keys - used_actions, key=lambda item: (item[0], item[1], item[2] or ""))
    if unattributed:
        raise ValueError(f"Unattributed failed actions in BEP: {unattributed}")

    return diagnostics


def _write_atomic(dest, payload):
    dest.parent.mkdir(exist_ok=True, parents=True)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=dest.parent,
            prefix=f".{dest.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(payload)
            handle.flush()
        os.replace(tmp_path, dest)
    except Exception:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise


def _save_failed_diagnostics(workspace, crate, batch_log, bep_path):
    sources = [src for src in (batch_log, bep_path) if src.is_file() and src.stat().st_size > 0]
    if not sources:
        return None
    fail_root = workspace / "ordered" / crate / ".failed"
    fail_root.mkdir(mode=0o700, exist_ok=True, parents=True)
    fail_dir = Path(tempfile.mkdtemp(prefix="batch_", dir=fail_root))
    for src in sources:
        shutil.copyfile(src, fail_dir / src.name)
    return fail_dir.relative_to(workspace).as_posix()


def reject_batch(parent, crate, faults, goals, *, source=None, jobs=None, serial=None):
    """Check each target, optionally copying its sources from a differently named package."""
    if not faults:
        raise ValueError("Expected at least one fault to reject")
    jobs, serial = resolve_options(jobs=jobs, serial=serial)
    if serial:
        for name, edit in faults.items():
            expected, witnesses = goals(name)
            reject(parent, crate, name, edit, expected, witnesses, jobs=jobs, source=source)
        return

    staged = {}
    for name, edit in faults.items():
        pkg = package(parent, source or crate, name, [edit])
        target = f"//{pkg.as_posix()}:{crate}"
        if target in staged:
            raise ValueError(f"Duplicate target label {target}")
        staged[target] = (name, pkg, edit)

    with tempfile.TemporaryDirectory(prefix=f"batch_{crate}_", dir=parent) as run_dir:
        run_path = Path(run_dir)
        bep_path = run_path / "bep.json"
        batch_log = run_path / "bazel.log"
        cmd = [
            *BAZEL,
            "build",
            "--keep_going",
            f"--jobs={jobs}",
            f"--build_event_json_file={bep_path}",
            *staged.keys(),
        ]
        with batch_log.open("wb") as log:
            result = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        try:
            if result.returncode != 1:
                tail = "\n".join(batch_log.read_text(encoding="utf-8", errors="replace").splitlines()[-20:])
                raise RuntimeError(
                    f"Expected rejected batch build (exit 1), got {result.returncode}.\n{tail}"
                )
            diagnostics = extract_batch_diagnostics(bep_path, staged, crate)
            verified = []
            for target, (name, _pkg, edit) in staged.items():
                expected, witnesses = goals(name)
                primary_diag, companion_diags = diagnostics[target]
                confirm(primary_diag, edit[0], expected, witnesses)
                for companion_diag in companion_diags:
                    confirm(companion_diag, edit[0], expected, witnesses)
                verified.append((name, expected, primary_diag.encode("utf-8")))
        except Exception as exc:
            saved = _save_failed_diagnostics(ROOT, crate, batch_log, bep_path)
            if saved is not None and isinstance(exc, (ValueError, RuntimeError)):
                wrapper = RuntimeError if isinstance(exc, RuntimeError) else ValueError
                raise wrapper(f"{exc} (raw failed batch diagnostics: {saved})") from exc
            raise

    log_dir = ROOT / "ordered" / crate / "controls"
    for name, expected, payload in verified:
        _write_atomic(log_dir / f"{name}.log", payload)
        print(f"PASS {name}, rejected {', '.join(expected)}")
