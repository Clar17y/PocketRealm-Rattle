"""Replay the offline gathering observations against a fresh Linux game.

The fixture supplies a fixed clock and projected save after each submission.
HTTP, revisions, PR1 migration and all-or-nothing saves are local expectations.
"""

from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from compare import FIELDS, ROOT, canonical, check, request, server, unchanged


def encode(state, version="PR2"):
    fields = [state["rev"], *(state[key] for key in FIELDS), *state["bout"]]
    check("legacy fields", len(fields), 17)
    if version == "PR2":
        fields.extend(state[key] for key in ("zone", "previous", "discovered_at", "seed",
                                             "gold", "character_xp", "attributes"))
        for node in state["nodes"]:
            fields.extend((node["remaining"], node["decayed"]))
        for skill in state["skills"]:
            fields.extend((skill["xp"], skill["window"], skill["reset_at"], skill["points"]))
        fields.extend(state["stock"])
        check("extended fields", len(fields), 48)
    else:
        check("initial format", version, "PR1")
    if any(type(value) is not int or value < 0 for value in fields):
        raise ValueError("expected unsigned decimal save fields")
    return (version + " " + " ".join(map(str, fields)) + "\n").encode("ascii")


def replay(binary, assets, epoch, game, digest, accepted, refused):
    version = game["format"]
    rev = game["initial"]["rev"]
    expected = encode(game["initial"], version)
    with TemporaryDirectory() as directory:
        save = Path(directory) / "realm.save"
        save.write_bytes(expected)
        previous = save.stat()
        with server(binary, assets, directory, epoch) as port:
            unchanged(save, previous)
            check("startup save", save.read_bytes(), expected)
            for index, step in enumerate(game["steps"], 1):
                action, form, code = step["action"], step["form"], step["code"]
                previous = save.stat()
                try:
                    status, body = request(port, "/play/" + action, form)
                    check("HTTP status", status, step["status"])
                    if code:
                        labels = re.findall(rb"<small>([A-Z_]+)</small>", body)
                        check("refusal", labels, [code.encode("ascii")])
                        check("refused projection", encode(step["stored"], version), expected)
                        unchanged(save, previous)
                        refused[code] += 1
                    else:
                        check("submitted revision", form["rev"], rev)
                        rev += 1
                        version = "PR2"
                        expected = encode(step["stored"])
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
        ["node", "realm/checks/field-reference.mjs"], cwd=ROOT, check=True,
        env={"PATH": os.environ["PATH"]}, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, timeout=60,
    ).stdout
    oracle = json.loads(raw)
    games = oracle["games"]
    accepted, refused = Counter(), Counter()
    digest = sha256()
    for game in games:
        replay(binary, assets, oracle["epoch"], game, digest, accepted, refused)
    summary = {
        "games": len(games), "submissions": sum(accepted.values()) + sum(refused.values()),
        "accepted": accepted, "refused": refused,
    }
    check("case summary", summary, oracle["summary"])
    return {
        "revision": oracle["revision"], **summary,
        "oracle_sha256": sha256(raw.strip()).hexdigest(), "replay_sha256": digest.hexdigest(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: field_compare.py BINARY ASSET_DIR")
    print(canonical(compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
