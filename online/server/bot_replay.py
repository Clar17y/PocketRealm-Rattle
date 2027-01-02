"""Apply the documented changes to copies of the original bot recordings."""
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
CHANNEL = "1500000000000000005"
MESSAGES = f"/api/v10/channels/{CHANNEL}/messages"
TROUBLE = {
    "suite": "pair-trouble",
    "steps": {"9": "Lost confirmation", "11": "Lost registration", "12": "another poll", "13": "inspect triage"},
    "before": "Delete both cards and post a replacement for the unsaved registration.",
    "after": "Keep both cards and only the saved registration.",
    "reference": "Leave the card in place and hold its claim.",
}
WORN = {
    "suite": "pair-notices",
    "steps": {"15": "attack"},
    "before": None,
    "after": {"defenderGear": {"off_hand": "Wayfinder Buckler"}},
    "reference": "In step 15 of `pair-notices` the answer to a challenge also names what the defender wears.",
}


def check_paired(changes, contract):
    paired = [g for g in changes if g["suite"].startswith("pair-")]
    contract = " ".join(contract.split())
    if paired != [WORN, TROUBLE] or any(change["reference"] not in contract for change in paired):
        raise ValueError("missing or unknown paired bot difference")


def registration(ticket, message, cut=None):
    value = {"service": "game", "method": "POST", "path": f"/api/v1/discord/support/tickets/{ticket}/triage-message",
             "query": {}, "body": {"guildId": "1500000000000000002", "triageChannelId": CHANNEL, "triageMessageId": message}}
    if cut:
        value["drop"] = cut
    if cut != "before":
        value["answer"] = {"status": 200, "body": {"ticket": {"publicId": ticket, "discordMessageId": message}}}
    return value


def keep_card(row, cut):
    lane = row["lanes"]["support"]
    poll, post, register, delete = lane
    message = register["body"]["triageMessageId"]
    ticket, = poll["answer"]["body"]["tickets"]
    saved = message if cut == "after" else None
    stored, = [r["after"] for r in row["rows"] if r["table"] == "support_tickets"]
    if (post["method"] != "POST" or post["path"] != MESSAGES or ticket["publicId"] != stored["public_id"]
            or register != registration(stored["public_id"], message, cut) or stored["discord_message_id"] != saved
            or row["ids"] != [{"kind": "message-" + CHANNEL, "value": message}]
            or delete != {"service": "discord", "method": "DELETE", "path": MESSAGES + "/" + message, "query": {}}):
        raise ValueError("wrong recorded triage rollback")
    lane.pop()
    return poll, post, message, stored


def retained_cards(rows):
    """Require the two recorded rollbacks and the retry of exactly the unsaved ticket."""
    if len(rows) != 13 or any(rows[int(n)-1]["name"] != name for n, name in TROUBLE["steps"].items()):
        raise ValueError("wrong recovery steps")
    keep_card(rows[8], "after")
    poll, post, message, ticket = keep_card(rows[10], "before")

    # No other rows, allocations or requests can disappear with the retry.
    retry = rows[11]
    again, card, saved = retry["lanes"]["support"]
    new_id = saved["body"]["triageMessageId"]
    mapping, update = retry["rows"]
    first, = [r["after"] for r in rows[8]["rows"] if r["table"] == "support_ticket_discord_threads"]
    retry_id = mapping["after"]["id"]
    expected = dict(first, id=retry_id, ticket_id=ticket["id"], triage_message_id=new_id)
    if (again != poll or card != post or new_id == message
            or retry["ids"] != [{"kind": "message-" + CHANNEL, "value": new_id}]
            or saved != registration(ticket["public_id"], new_id)
            or mapping["table"] != "support_ticket_discord_threads" or mapping["before"] is not None
            or not retry_id or retry_id == first["id"] or mapping["after"] != expected
            or update != {"table": "support_tickets", "before": ticket, "after": dict(ticket, discord_message_id=new_id)}):
        raise ValueError("wrong recorded triage retry")
    retry["lanes"]["support"] = [poll, poll]
    retry["ids"] = []
    retry["rows"] = []
    display = rows[12]["lanes"]["main"][2]["body"]["components"][0]["components"][0]
    original = "ℹ️ **Triage cleanup**\nTriage cleanup found no duplicate support triage cards in the last 1 scanned messages."
    if display["content"] != original:
        raise ValueError("wrong recorded triage inspection")
    display["content"] = original.replace("1 scanned", "2 scanned")
    return rows


def named_gear(rows):
    """Add the field that the original got after the recordings."""
    (number, name), = WORN["steps"].items()
    row = rows[int(number) - 1]
    answer = row["web"]["json"]
    if row["name"] != name or row["web"]["route"] != "POST /pvp/challenge" or answer.keys() & WORN["after"].keys():
        raise ValueError("wrong recorded challenge")
    answer.update(WORN["after"])
    return rows


PAIRED = {"pair-notices": (WORN, named_gear), "pair-trouble": (TROUBLE, retained_cards)}


def paired(source, *names):
    """Copies of the recordings of the pair with their named changes, all of them or only NAMES."""
    check_paired(json.loads(DIFFERENCES.read_text(encoding="utf8")), CONTRACT.read_text(encoding="utf8"))
    suites = {}
    for name in names or PAIRED:
        with gzip.open(source / f"pairs/recordings/{name}.json.gz") as stream:
            suites[name] = PAIRED[name][1](json.load(stream))
    return suites


def reply(number, content):
    return {
        "service": "discord", "method": "PATCH", "query": {},
        "path": f"/api/v10/webhooks/1500000000000000001/interaction-{1000 + number}/messages/@original",
        "body": {"tts": False, "enforce_nonce": False, "allowed_mentions": {"parse": []}, "flags": 32768,
                 "components": [{"type": 17, "components": [{"type": 10, "content": content}]}]},
    }


def apply_replies(suites, changes, contract):
    """Apply the documented reply edits, additions and omission to the standalone suites."""
    check_paired(changes, contract)
    references = {line for line in contract.splitlines() if line.startswith("| malformed | ")}
    if STATUS not in " ".join(contract.split()):
        raise ValueError("missing support-status contract")
    references.add(STATUS)
    seen = set()
    for group in changes:
        suite = group["suite"]
        if suite in PAIRED:
            continue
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
