"""Negative controls on a disposable copy, never on the server sources.

From the repository root run python -B realm/online/trial/faults.py prepare.
Ask the lab for quick //realm/online/app/faults/trials:faulty, then try faults.py check.
Afterwards run python -B realm/online/trial/faults.py remove. Only unchanged generated files are removed.
"""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path("realm/online")
COPY = ROOT / "app/faults"
CASES = {
    "unlocked": "alone",
    "bank": "mixed",
    "repeat": "lost",
    "assume": "lost",
    "early": "lost",
    "busy": "strangers",
    "deadlock": "circle",
    "wake": "farewell",
    "stop": "farewell",
}


def switch(name):
    return f'std::env::var("TRIAL_FAULT").ok().as_deref() == Some("{name}")'


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"fault site changed: {old}")
    return text.replace(old, new)


def change(path, text):
    if path == "app/BUILD.bazel":
        return replace(text.split("# The same with a clock")[0], 'name = "online",', 'name = "faulty",')
    if path == "works/src/act.rt":
        hold = text.split("const HOLD: &str = ", 1)[1].split(";", 1)[0]
        unlocked = hold.replace(" FOR NO KEY UPDATE", "")
        bank = hold.replace(r'player_id COLLATE \"C\" FOR NO KEY UPDATE', r'player_id COLLATE \"C\"')
        assert unlocked != bank != hold and "FOR NO KEY UPDATE" not in unlocked
        text = replace(text, "base.ask(HOLD,", "base.ask(if " + switch("unlocked") + " { " + unlocked +
                       " } else if " + switch("bank") + " { " + bank + " } else { HOLD },")
        settle = "settle(source, &number, tries, end)"
        text = replace(text, settle, "if " + switch("repeat") + " { Next::Again } else if " + switch("assume") +
                       " { Next::Saved } else { " + settle + " }")
        text = replace(text, "open.ask(FIND,", "open.ask(if " + switch("early") +
                       ' { "SELECT 1 WHERE NOT EXISTS (SELECT action FROM rattle.receipts WHERE action = $1::uuid)" } else { FIND },')
        return replace(text, '"40001" | "40P01" => Reply::Clash,',
                       '"40001" | "40P01" => if ' + switch("deadlock") + " { Reply::Refused } else { Reply::Clash },")
    if path == "works/src/board.rt":
        text = replace(text, "pick(&waiting.keys, &waiting.busy)", "pick(&waiting.keys, if " +
                       switch("busy") + " { &[] } else { &waiting.busy })")
        return replace(text, "self.news.notify_all();\n                return None;",
                       "if !(" + switch("wake") + ") { self.news.notify_all(); }\n                return None;")
    if path == "app/src/lib.rt":
        return replace(text, "if (workers.finished()", "if " + switch("stop") + " || (workers.finished()")
    return text


def files():
    for part in ("works", "turns", "parts", "parts/hero", "app"):
        folder = ROOT / part
        for source in [folder / "BUILD.bazel", *sorted((folder / "src").rglob("*.rt"))]:
            relative = source.relative_to(folder)
            target = COPY / ("trials" if part == "app" else part) / relative
            text = change(source.relative_to(ROOT).as_posix(), source.read_text(encoding="utf-8"))
            if source.name == "BUILD.bazel":
                for dep in ("works", "turns", "parts", "parts/hero"):
                    text = text.replace(f"//realm/online/{dep}:", f"//realm/online/app/faults/{dep}:")
            yield target, text.encode()


def check():
    # First require the same binary, with all faults off, to pass the selected checks.
    def run(which, *cases):
        return subprocess.run([sys.executable, "-B", "check.py", "./bin/faulty", *cases],
                              env=dict(os.environ, TRIAL_FAULT=which), text=True, capture_output=True, timeout=160)

    healthy = run("", *sorted(set(CASES.values())))
    if healthy.returncode:
        raise SystemExit(healthy.stdout + healthy.stderr)
    missed = []
    for fault, case in CASES.items():
        result = run(fault, case)
        if result.returncode != 1 or f"FAILED {case}:" not in result.stdout:
            missed.append(fault)
            print(result.stdout, result.stderr)
        else:
            print(f"{fault} detected by {case}", flush=True)
    if missed:
        raise SystemExit(f"Undetected or incomplete: {missed}")


if __name__ == "__main__":
    command, = sys.argv[1:]
    if command == "check":
        check()
    elif command == "prepare":
        if COPY.exists():
            raise SystemExit("The disposable copy already exists")
        for path, data in list(files()):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    elif command == "remove":
        generated = list(files())
        if any(path.read_bytes() != data for path, data in generated):
            raise SystemExit("The copy or its inputs changed. Preserving all files.")
        for path, _ in generated:
            path.unlink()
        for folder in sorted((p for p in COPY.rglob("*") if p.is_dir()), reverse=True):
            folder.rmdir()
        COPY.rmdir()
    else:
        raise SystemExit(__doc__)
