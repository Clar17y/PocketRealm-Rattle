"""Replay the pinned service observations against the Linux loopback game.

Compare the three read projections, action decisions and complete PR1 to PR2 upgrades.
The local app owns form revisions and HTTP status codes. The service has no
stale-form, transport, file durability, training or browser UI counterpart.
"""

import argparse
from collections import Counter
from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import select
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import urlencode


ROOT = Path(__file__).resolve().parents[2]
FIELDS = ("turns", "carry", "turn_at", "champion_until", "hp", "hp_at",
          "stamina", "stamina_at", "mana", "mana_at", "recovery")
POOLS = {"rest": 0, "stamina": 1, "mana": 2}
# A browser that has confirmed every explanation, so its pages hold nothing but the game.
# tutorial_restart.py starts without this mark.
BROWSER = {"Cookie": "pr_hints=4294967295"}
WRONG_CLOCK = ("The clock of this computer is behind the newest save, or outside the years 2000 to 2099. "
               "Check the clock and start again.\n")
# The service inputs and observations are unchanged from realm/results/compare.json.
ORACLE_SHA256 = "310b7808f96cb7e2a9e1c615fb3302d2244d70344b1e35ef9268a603753bb72a"


def encode(rev, stored, *, epoch=None, bout=(0, 0, 0, 0, 0)):
    """PR1 fixture by default. Supply the field creation time for a town PR2."""
    fields = [rev, *(stored[key] for key in FIELDS), *bout]
    check("legacy fields", len(fields), 17)
    version = "PR1"
    if epoch is not None:
        version = "PR2"
        fields.extend((0, 0, 0, 12345, 0, 0, 0))  # location, seed and awards
        fields.extend([0, 0] * 3)                # undiscovered nodes
        fields.extend([0, 0, epoch, 0] * 3)      # skill windows start on load
        fields.extend([0] * 6)
        check("extended fields", len(fields), 48)
    return (version + " " + " ".join(map(str, fields)) + "\n").encode("ascii")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def check(label, actual, expected):
    if actual != expected:
        raise AssertionError(f"{label} expected {expected!r}, got {actual!r}")


def stopped(reason, slow=False):
    """The error output of a game that does not start. A clock behind the newest save is explained beside every reason."""
    return f"PocketRealm stopped. {reason}\n" + (WRONG_CLOCK if slow or reason == "CLOCK_RANGE" else "")


def ready(pipe):
    deadline = monotonic() + 5
    line = b""
    while b"\n" not in line and len(line) < 64:
        if not select.select([pipe], [], [], max(0, deadline - monotonic()))[0]:
            raise TimeoutError("game did not announce a port")
        chunk = os.read(pipe.fileno(), 64)
        if not chunk:
            break
        line += chunk
    match = re.fullmatch(rb"http://127\.0\.0\.1:([1-9][0-9]{0,4})/\n", line)
    if not match or int(match[1]) > 65535:
        raise AssertionError("game exited or printed invalid loopback address")
    return int(match[1])


@contextmanager
def instance(binary, assets, directory, epoch):
    proc = subprocess.Popen(
        [binary, directory, assets, "0", str(epoch)], cwd=directory, env={},
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    try:
        yield ready(proc.stdout), proc
    finally:
        proc.stdout.close()
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2)


@contextmanager
def server(binary, assets, directory, epoch):
    with instance(binary, assets, directory, epoch) as (port, _):
        yield port


def request(port, path, form=None):
    host = f"127.0.0.1:{port}"
    headers = {"Host": host, **BROWSER}
    body = None
    if form is not None:
        headers["Origin"] = f"http://{host}"
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        body = urlencode(form)
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        conn.request("GET" if form is None else "POST", path, body, headers)
        with conn.getresponse() as response:
            return response.status, response.read()
    finally:
        conn.close()


def entries(save):
    """What lies beside a save, except the folder with the copies of each day."""
    return [path for path in save.parent.iterdir() if path.name != "copies"]


def restart_cli(description, run, game=None):
    """Check the original alone, or a program against it."""
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--reference-only", action="store_true")
    parser.add_argument("--game", type=Path, default=game)
    parser.add_argument("binary", type=Path, nargs="?")
    parser.add_argument("assets", type=Path, nargs="?")
    args = parser.parse_args()
    if args.reference_only:
        if args.binary or args.assets:
            parser.error("--reference-only takes no binary or assets")
        print(canonical(run(args.game)))
    else:
        if not args.binary or not args.assets:
            parser.error("supply BINARY ASSETS or --reference-only")
        print(canonical(run(args.game, args.binary.resolve(), args.assets.resolve())))


def unchanged(save, previous):
    current = save.stat()
    if current.st_ino != previous.st_ino or current.st_mtime_ns != previous.st_mtime_ns:
        raise AssertionError("read or refused submission rewrote realm.save")


def snapshot(port, save, expected, reads, digest):
    previous = save.stat()
    for resource in ("turns", "hp", "resources"):
        path = f"/api/v1/{resource}"
        status, body = request(port, path)
        check(path, status, 200)
        actual = canonical(json.loads(body))
        check(path, actual, canonical(reads[resource]))
        digest.update(actual.encode())
    unchanged(save, previous)
    raw = save.read_bytes()
    check("save after reads", raw, expected)
    digest.update(raw)


def submit(port, rev, step):
    action = step["action"]
    form = {"rev": rev}
    if action == "recover":
        path = "/play/recover"
    else:
        path = "/play/rest"
        form.update(pool=POOLS[action], turns=step["turns"])
    status, body = request(port, path, form)
    code = step["code"]
    check(f"{path} {code or 'success'}", status, 400 if code else 200)
    if code:
        labels = re.findall(rb"<small>([A-Z_]+)</small>", body)
        check("refusal", labels, [code.encode("ascii")])
    return code


def replay(binary, assets, epoch, game, rev, digest, accepted, refused):
    expected = encode(rev, game["initial"])
    with TemporaryDirectory() as directory:
        save = Path(directory) / "realm.save"
        save.write_bytes(expected)
        previous = save.stat()
        with server(binary, assets, directory, epoch) as port:
            unchanged(save, previous)
            # The post-action projection is also the precondition for the
            # next step. All requests for this game see the same instant.
            snapshot(port, save, expected, game["before"], digest)
            for index, step in enumerate(game["steps"], 1):
                action = step["action"]
                form_rev = rev
                previous = save.stat()
                try:
                    code = submit(port, form_rev, step)
                    if code:
                        refused[code] += 1
                        unchanged(save, previous)
                    else:
                        accepted[action] += 1
                        rev += 1
                        expected = encode(rev, step["stored"], epoch=epoch)
                    check("save after submission", save.read_bytes(), expected)
                    digest.update((code or action).encode())
                    snapshot(port, save, expected, step["after"], digest)
                except AssertionError as error:
                    raise AssertionError(f"step {index} {action} at rev {form_rev}: {error}") from error


def compare(binary, assets):
    raw = subprocess.run(
        ["node", "realm/checks/services.mjs"], cwd=ROOT, check=True,
        env={"PATH": os.environ["PATH"]}, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, timeout=60,
    ).stdout
    oracle_sha256 = sha256(raw.strip()).hexdigest()
    check("pinned service observations", oracle_sha256, ORACLE_SHA256)
    oracle = json.loads(raw)
    games = oracle["games"]
    check("service case count", len(games), 276)
    accepted, refused = Counter(), Counter()
    digest = sha256()
    for index, game in enumerate(games):
        # Include the last writable revision for single submissions.
        rev = (0, 1, 65536, 4294967294)[index % 4] if len(game["steps"]) == 1 else 0
        try:
            replay(binary, assets, oracle["epoch"], game, rev, digest, accepted, refused)
        except (AssertionError, OSError, ValueError) as error:
            raise RuntimeError(f"game {index} {game['tier']} {game['group']}: {error}") from error

    return {
        "revision": oracle["revision"], "games": len(games),
        "submissions": sum(accepted.values()) + sum(refused.values()),
        "accepted": accepted, "refused": refused,
        "groups": Counter(game["group"] for game in games),
        "tiers": Counter(game["tier"] for game in games),
        "oracle_sha256": oracle_sha256, "replay_sha256": digest.hexdigest(),
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: compare.py BINARY ASSET_DIR")
    print(canonical(compare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())))
