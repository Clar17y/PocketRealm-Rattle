"""Time one real loopback request at a time, with a new private save per process."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from compare import check, encode, instance, request
from lifecycle import HERO, NOW, battle, ok, receipt

MODES = ("turns", "town", "rest", "replay")
GROUPS = 8
WARMUPS = 4
ROUNDS = 16


def group(binary, assets, start_at):
    with TemporaryDirectory() as name:
        directory = Path(name)
        save = directory / "realm.save"
        start = perf_counter_ns()
        with instance(binary, assets, directory, NOW) as (port, proc):
            ready = perf_counter_ns() - start
            first = request(port, "/")
            home = perf_counter_ns() - start
            check("initial page", "Millbrook" in ok(first), True)
            receipt(request(port, "/play/recover", {"rev": 0}), 1, 125, 64675)
            fight = ok(request(port, "/play/train", {"rev": 1, "mob": 2, "odd": 8, "even": 4}))
            replay = battle(fight)
            revision = 2
            samples = []
            observations = sha256()
            paths = {"turns": "/api/v1/turns", "town": "/", "rest": "/play/rest", "replay": "/log"}
            for i in range(WARMUPS + ROUNDS):
                pos = (start_at + i) % 4
                batch = {}
                for mode in MODES[pos:] + MODES[:pos]:
                    form = {"rev": revision, "pool": 0, "turns": 1} if mode == "rest" else None
                    before = perf_counter_ns()
                    response = request(port, paths[mode], form)
                    batch[mode] = perf_counter_ns() - before
                    page = ok(response)
                    if mode == "rest":
                        revision += 1
                        receipt(response, revision, 1, 64675 - (revision-2))
                    elif mode == "turns":
                        check("read after payment", json.loads(page)["currentTurns"], 64675 - (revision-2))
                    elif mode == "replay":
                        check("same battle", battle(page), replay)
                    else:
                        check("town save", f"<span>Save {revision}</span>" in page, True)
                    observations.update(response[1])
                if i >= WARMUPS:
                    samples.append(batch)
            peak = int(re.search(r"^VmHWM:\s+(\d+) kB$", Path(f"/proc/{proc.pid}/status").read_text(), re.M)[1])
            final = save.read_bytes()
            # Twenty one-turn rests after recovery fill stamina and mana.
            hero = dict(HERO, turns=64_655, hp=91, stamina=103, mana=53)
            check("final save", final, encode(22, hero, epoch=NOW, bout=(NOW, 2, 8, 4, 1017233273)))
            return {"ready_ns": ready, "first_home_ns": home, "peak_kib": peak,
                    "responses_sha256": observations.hexdigest(), "save_sha256": sha256(final).hexdigest(),
                    "rounds": replay.count("<summary>Round "), "samples_ns": samples}


def measure(binary, assets):
    digest = sha256(binary.read_bytes()).hexdigest()
    verdict = Path(str(binary) + ".verdict")
    if verdict.read_bytes() != binary.read_bytes() or os.path.lexists(str(verdict) + ".axioms"):
        raise ValueError("Expected the checked application binary")
    groups = [group(binary, assets, i) for i in range(GROUPS)]
    if sha256(binary.read_bytes()).hexdigest() != digest:
        raise ValueError("Executable changed")
    for a, b in zip(groups[:4], groups[4:]):
        check("repeated outputs", a["responses_sha256"], b["responses_sha256"])
    check("same final state", len({g["save_sha256"] for g in groups}), 1)
    return {"binary_sha256": digest, "warmups": WARMUPS, "processes": groups}


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: bench.py BINARY ASSET_DIR")
    print(json.dumps(measure(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()), indent=2))
