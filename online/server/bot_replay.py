"""Run the bot lab against the recorded traffic with just the documented reply changes."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
CONTRACT = HERE.parents[1] / "realm/online/bot/CONTRACT.md"
DIFFERENCES = HERE / "bot-differences.json"
STATUS = "In `support-status` step 7 this bot omits the redundant message edit."


def reply(number, content):
    return {
        "service": "discord", "method": "PATCH", "query": {},
        "path": f"/api/v10/webhooks/1500000000000000001/interaction-{1000 + number}/messages/@original",
        "body": {"tts": False, "enforce_nonce": False, "allowed_mentions": {"parse": []}, "flags": 32768,
                 "components": [{"type": 17, "components": [{"type": 10, "content": content}]}]},
    }


def apply_replies(suites, changes, contract):
    """Change expected messages only. The lab still checks all events, order and generated IDs."""
    references = {line for line in contract.splitlines() if line.startswith("| malformed | ")}
    if STATUS not in " ".join(contract.split()):
        raise ValueError("missing support-status contract")
    references.add(STATUS)
    seen = set()
    for group in changes:
        suite = group["suite"]
        steps = group["steps"]
        reference = group["reference"]
        if reference == STATUS:
            matches = suite == "support-status" and steps == {"7": "same status"}
        else:
            matches = suite == "malformed" and reference.startswith(f"| malformed | {', '.join(steps)} | ")
        if reference not in references or not steps or not matches:
            raise ValueError(f"unknown bot difference: {reference}")
        references.remove(reference)
        rows = suites[suite]
        for index, name in steps.items():
            number = int(index)
            if (suite, number) in seen or not 1 <= number <= len(rows) or rows[number - 1]["name"] != name:
                raise ValueError(f"missing or repeated bot step {index} {name}")
            seen.add((suite, number))
            row = rows[number - 1]
            lane = row["lanes"]["main"]
            before, after = group["before"], group["after"]
            if suite == "support-status":
                public = dict(reply(number, before), path="/api/v10/channels/1500000000000000016/messages/1500000000000004007")
                if after is not None or len(lane) != 6 or lane[3] != public:
                    raise ValueError("wrong recorded status edit")
                del lane[3]
                continue
            if before == after or not after:
                raise ValueError(f"empty difference at {name}")
            if before is None:
                if len(lane) != 2 or row["ids"]:
                    raise ValueError(f"unexpected recorded reply at {name}")
                lane.append(reply(number, after))
                # compare.mjs binds a fresh id by kind and occurrence, independent of the original sequence.
                row["ids"].append({"kind": "reply", "value": str(1900000000000000000 + number)})
            else:
                if len(lane) != 3 or lane[-1] != reply(number, before):
                    raise ValueError(f"wrong recorded reply at {name}")
                lane[-1] = reply(number, after)
    if references:
        raise ValueError(f"missing bot differences: {sorted(references)}")


def expected(source):
    suites = {}
    for name in ("malformed", "support-status"):
        with gzip.open(source / "recordings" / f"{name}.json.gz") as stream:
            suites[name] = json.load(stream)
    apply_replies(suites, json.loads(DIFFERENCES.read_text(encoding="utf8")), CONTRACT.read_text(encoding="utf8"))
    return suites


def marker(suites):
    data = json.dumps(suites, sort_keys=True).encode()
    return "bot expectations " + hashlib.sha256(data).hexdigest()


def prepare(source, destination):
    suites = expected(source)
    shutil.copytree(source, destination)
    for name, rows in suites.items():
        data = json.dumps(rows, sort_keys=True).encode()
        (destination / "recordings" / f"{name}.json.gz").write_bytes(gzip.compress(data, mtime=0))
    return marker(suites)


def replay(lab):
    with TemporaryDirectory() as directory:
        copy = Path(directory) / "bot"
        source = lab.HERE
        print(prepare(source, copy), flush=True)
        lab.HERE = copy
        try:
            return lab.main()
        finally:
            lab.HERE = source


if __name__ == "__main__":
    from online.bot import lab
    raise SystemExit(lab.cli(lambda: replay(lab)))
