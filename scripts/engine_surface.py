#!/usr/bin/env python3
"""Inventory the runtime exports of one immutable TypeScript source tree.

The pinned entry point uses one export per line, without aliases. Its leaf
modules declare functions, one public constant and three public re-exports.
This deliberately handles only those forms. Check the tree before parsing.
"""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
REVISION = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
TREE = "dcc022b2adaf7b03eb587ac0ff8ee89b1c87c99e"
SRC = "packages/game-engine/src"
OUTPUT = ROOT / "migration/engine.json"


def sources(game):
    def git(*args):
        return subprocess.check_output(["git", "--no-replace-objects", "-C", game, *args])

    if git("rev-parse", f"{REVISION}:{SRC}").decode().strip() != TREE:
        raise ValueError("Unexpected game-engine tree")
    # Read blobs without checking out, executing or extracting the application.
    blob = git("archive", "--format=tar", TREE)
    with tarfile.open(fileobj=BytesIO(blob)) as archive:
        return {entry.name: archive.extractfile(entry).read().decode("utf-8")
                for entry in archive if entry.isfile() and entry.name.endswith(".ts")
                and not entry.name.endswith((".test.ts", ".spec.ts"))}


def exports(source):
    for line in source.splitlines():
        if line.startswith("export ") and not line.startswith(("export type ", "export interface ")):
            yield line


def add(result, key, value):
    if key in result:
        raise ValueError(f"Ambiguous public name {key}")
    result[key] = value


def names(clause):
    parts = [key.strip() for key in clause[1:-1].split(",")]
    if not all(key.isidentifier() for key in parts):
        raise ValueError(f"Unexpected named export {clause}")
    return parts


def declarations(files, module):
    """List the declarations in one of the entry point's immediate targets."""
    text = files[module]
    result = {}
    for line in exports(text):
        decl = re.match(r"export (function|const) (\w+)\b", line)
        if decl:
            kind, name = decl.groups()
            add(result, name, "function" if kind == "function" else "constant")
            continue
        forwarded = re.fullmatch(r"export (\{[^}]+\})(?: from '(\./[^']+)')?;", line)
        if not forwarded:
            raise ValueError(f"Unexpected export in {module}: {line}")
        clause, path = forwarded.groups()
        for key in names(clause):
            if path:
                target = (Path(module).parent / (path + ".ts")).as_posix()
                if not re.search(rf"^export function {key}\b", files[target], re.MULTILINE):
                    raise ValueError(f"Missing function {key} in {target}")
            elif not re.search(rf"^import \{{[^}}]*\b{key}\b[^}}]*\}} from '@pocketrealm/shared';", text, re.MULTILINE):
                raise ValueError(f"Expected shared import {key} in {module}")
            add(result, key, "reexport")
    return result


def inventory(files):
    public = {}
    for line in exports(files["index.ts"]):
        match = re.fullmatch(r"export (\*|\{[^}]+\}) from '\./([^']+)';", line)
        if not match:
            raise ValueError(f"Unexpected entry point syntax: {line}")
        clause, path = match.groups()
        module = path + ".ts"
        declared = declarations(files, module)
        for key in declared if clause == "*" else names(clause):
            if key not in declared:
                raise ValueError(f"Missing {key} in {module}")
            add(public, key, dict(name=key, kind=declared[key], module=module))
    return dict(revision=REVISION, tree=TREE, files=sorted(files),
                exports=[public[key] for key in sorted(public)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=ROOT / "game")
    parser.add_argument("--write", action="store_true", help="Regenerate migration/engine.json")
    args = parser.parse_args()
    data = inventory(sources(args.game))
    content = (json.dumps(data, indent=2) + "\n").encode()
    if args.write:
        OUTPUT.parent.mkdir(exist_ok=True)
        OUTPUT.write_bytes(content)
    elif not OUTPUT.is_file() or OUTPUT.read_bytes() != content:
        raise SystemExit("Recorded engine inventory differs from the pinned code")
    counts = Counter(entry["kind"] for entry in data["exports"])
    print(f"{len(data['files'])} source files, {len(data['exports'])} public values: {dict(counts)}")
