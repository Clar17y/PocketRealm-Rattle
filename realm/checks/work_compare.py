"""Replay pinned workshop observations against an isolated Linux game.

The local contract owns save versions, form revisions, HTTP and file durability.
Only the first accepted craft opens PR3. IDs in workshop forms index outputs,
while the existing sell form continues to index raw materials.
"""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from compare import ROOT, canonical, check, request, server, unchanged
from field_compare import encode as field_save
from lifecycle import fixture, ok, preserved, reject


def encode(state, version):
    if version != "PR3":
        return field_save(state, version)
    check("crafted stacks", len(state["goods"]), 7)
    check("workshop skills", len(state["work"]), 2)
    fields = list(state["goods"])
    for skill in state["work"]:  # refining, alchemy
        fields.extend(skill[key] for key in ("xp", "window", "reset_at", "points"))
    if any(type(value) is not int or value < 0 for value in fields):
        raise ValueError("expected unsigned decimal workshop fields")
    base = field_save(state).removeprefix(b"PR2 ").removesuffix(b"\n")
    return b"PR3 " + base + b" " + " ".join(map(str, fields)).encode("ascii") + b"\n"


def replay(binary, assets, epoch, game, digest, accepted, refused):
    version = game["format"]
    rev = game["initial"]["rev"]
    expected = encode(game["initial"], version)
    with fixture(expected) as save:
        previous = save.stat()
        with server(binary, assets, save.parent, epoch) as port:
            with preserved(save):
                ok(request(port, "/"))
            check("startup save", save.read_bytes(), expected)
            unchanged(save, previous)
            for index, step in enumerate(game["steps"], 1):
                action, form, code = step["action"], step["form"], step["code"]
                path = "/play/" + action
                try:
                    check("submitted revision", form["rev"], rev - int(code == "STALE_FORM"))
                    if code:
                        check("refused projection", encode(step["stored"], version), expected)
                        reject(port, save, path, form, step["status"], code)
                        refused[code] += 1
                    else:
                        check("accepted status", step["status"], 200)
                        page = ok(request(port, path, form))
                        rev += 1
                        check("receipt revision", re.findall(r"\bSave ([0-9]+)\b", page), [str(rev)])
                        if action == "craft":
                            version = "PR3"
                        elif version == "PR1":
                            version = "PR2"
                        expected = encode(step["stored"], version)
                        accepted[action] += 1
                    check("projected revision", step["stored"]["rev"], rev)
                    actual = save.read_bytes()
                    check("saved bytes", actual, expected)
                    digest.update((code or action).encode("ascii"))
                    digest.update(actual)
                except (AssertionError, OSError, ValueError) as error:
                    raise AssertionError(
                        f"{game['group']} step {index} {action} {form} ({code or 'success'}) {error}"
                    ) from error


def compare(binary, assets):
    raw = subprocess.run(
        ["node", "realm/checks/work-reference.mjs"], cwd=ROOT, check=True,
        env={"PATH": os.environ["PATH"]}, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, timeout=60,
    ).stdout
    oracle = json.loads(raw)
    accepted, refused = Counter(), Counter()
    digest = sha256()
    for game in oracle["games"]:
        replay(binary, assets, oracle["epoch"], game, digest, accepted, refused)
    summary = {
        "games": len(oracle["games"]), "submissions": sum(accepted.values()) + sum(refused.values()),
        "accepted": accepted, "refused": refused,
    }
    check("case summary", summary, oracle["summary"])
    return {
        "revision": oracle["revision"], **summary,
        "oracle_sha256": sha256(raw.strip()).hexdigest(), "replay_sha256": digest.hexdigest(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: work_compare.py BINARY ASSET_DIR")
    print(canonical(compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
