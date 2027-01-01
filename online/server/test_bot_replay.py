"""The bot still has to perform each named edit and every surrounding action."""
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import bot_replay
from steps import ROOT


BOT = ROOT / "online/bot"
ARCHIVE = Path("recordings/malformed.json.gz")
STATUS = Path("recordings/support-status.json.gz")
TROUBLE = Path("pairs/recordings/pair-trouble.json.gz")
NOTICES = Path("pairs/recordings/pair-notices.json.gz")


def rows(path):
    with gzip.open(path) as stream:
        return json.load(stream)


class NamedReplies(unittest.TestCase):
    def test_lost_registration_keeps_both_cards_and_only_one_mapping(self):
        original = rows(BOT / TROUBLE)
        target = bot_replay.paired(BOT)["pair-trouble"]
        self.assertEqual([i for i, (a, b) in enumerate(zip(original, target, strict=True), 1) if a != b], [9, 11, 12, 13])
        for i in (8, 10):
            self.assertEqual(target[i]["lanes"]["support"], original[i]["lanes"]["support"][:-1])
            self.assertEqual(target[i]["rows"], original[i]["rows"])
            self.assertEqual(target[i]["ids"], original[i]["ids"])
        self.assertEqual(target[11]["lanes"]["support"], [original[10]["lanes"]["support"][0]] * 2)
        self.assertEqual(target[11]["ids"], [])
        self.assertEqual(target[11]["rows"], [])
        self.assertIn("last 2 scanned messages", json.dumps(target[12]))
        self.assertEqual(original, rows(BOT / TROUBLE))

    def test_a_challenge_also_names_what_the_defender_wears(self):
        original = rows(BOT / NOTICES)
        target = bot_replay.paired(BOT, "pair-notices")
        self.assertEqual(list(target), ["pair-notices"])
        answer = target["pair-notices"][14]["web"]["json"]
        self.assertEqual(answer.pop("defenderGear"), {"off_hand": "Wayfinder Buckler"})
        self.assertEqual(target["pair-notices"], original)
        for change in (lambda row: row.update(name="another step"),
                       lambda row: row["web"].update(route="POST /pvp/scout"),
                       lambda row: row["web"]["json"].update(defenderGear={})):
            stale = rows(BOT / NOTICES)
            change(stale[14])
            with self.assertRaises(ValueError):
                bot_replay.named_gear(stale)

    def test_stale_changes_of_the_pair_are_refused(self):
        changes = json.loads(bot_replay.DIFFERENCES.read_text(encoding="utf8"))
        contract = bot_replay.CONTRACT.read_text(encoding="utf8")
        bot_replay.check_paired(changes, contract)
        for named in (bot_replay.WORN, bot_replay.TROUBLE):
            with self.assertRaises(ValueError):
                bot_replay.check_paired(changes, contract.replace(named["reference"], ""))
            with self.assertRaises(ValueError):
                bot_replay.check_paired([change for change in changes if change != named], contract)
            for key in ("steps", "reference", "before", "after"):
                stale = [dict(change, **{key: "other"}) if change == named else change for change in changes]
                with self.subTest(suite=named["suite"], key=key), self.assertRaises(ValueError):
                    bot_replay.check_paired(stale, contract)
        for change in (lambda data: data[8]["lanes"]["support"][-1].update(path="another card"),
                       lambda data: data[10]["lanes"]["support"][2].update(drop="after"),
                       lambda data: data[11]["lanes"]["support"].append(data[11]["lanes"]["support"][1]),
                       lambda data: data[11]["rows"][1]["after"].update(status="closed"),
                       lambda data: data[11]["rows"].append({}),
                       lambda data: data[12].update(name="another step")):
            stale = rows(BOT / TROUBLE)
            change(stale)
            with self.assertRaises(ValueError):
                bot_replay.retained_cards(stale)

    def test_only_the_documented_replies_change(self):
        original = rows(BOT / ARCHIVE)
        with TemporaryDirectory() as folder:
            copy = Path(folder) / "bot"
            marker = bot_replay.prepare(BOT, copy)
            new = rows(copy / ARCHIVE)
            status = rows(copy / STATUS)
            self.assertEqual(marker, bot_replay.marker({"malformed": new, "support-status": status}))
            for path in (BOT / "recordings").glob("*.json.gz"):
                if path not in (BOT / ARCHIVE, BOT / STATUS):
                    self.assertEqual(path.read_bytes(), (copy / path.relative_to(BOT)).read_bytes())
        expected = rows(BOT / STATUS)
        removed = expected[6]["lanes"]["main"].pop(3)
        self.assertEqual(removed["method"], "PATCH")
        self.assertEqual(removed["path"], "/api/v10/channels/1500000000000000016/messages/1500000000000004007")
        self.assertEqual(status, expected)
        self.assertEqual(original, rows(BOT / ARCHIVE))
        self.assertEqual([i for i, (a, b) in enumerate(zip(original, new, strict=True), 1) if a != b],
                         [2, 3, 4, 5, 6, 7, 31, 32, 33, 35, 36, 37, 39, 40, 41, 43, 44, 45])
        # The very same errors are already recorded for ordinary failed requests.
        for start, suite, name in ((2, "link-report", "code refused"), (5, "notify", "down"), (31, "lookup", "wiki failure"),
                                   (35, "lookup", "item error"), (39, "lookup", "mob error"), (43, "lookup", "resource error")):
            sample, = [r for r in rows(BOT / f"recordings/{suite}.json.gz") if r["name"] == name]
            for i in range(start, start + 3):
                before, after = original[i - 1], new[i - 1]
                self.assertEqual(before["lanes"]["main"][:2], after["lanes"]["main"][:-1])
                path = f"/api/v10/webhooks/1500000000000000001/interaction-{1000 + i}/messages/@original"
                self.assertEqual(after["lanes"]["main"][-1], dict(sample["lanes"]["main"][-1], path=path))
                self.assertEqual([item["kind"] for item in after["ids"]], ["reply"])

    def test_stale_or_repeated_steps_are_refused(self):
        changes = json.loads(bot_replay.DIFFERENCES.read_text(encoding="utf8"))
        contract = bot_replay.CONTRACT.read_text(encoding="utf8")
        def originals():
            return {"malformed": rows(BOT / ARCHIVE), "support-status": rows(BOT / STATUS)}

        for key, value in (("reference", ""), ("before", "other"), ("suite", "malformed-duel"),
                           ("steps", {"2": "other", "3": "link missing"})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                bot_replay.apply_replies(originals(), [dict(changes[0], **{key: value}), *changes[1:]], contract)
        for invalid in (changes[1:], changes[:-1], changes + [changes[0]], changes + [changes[-1]]):
            with self.assertRaises(ValueError):
                bot_replay.apply_replies(originals(), invalid, contract)
        stale = originals()
        stale["malformed"][4]["ids"] = [{"kind": "reply"}]
        with self.assertRaises(ValueError):
            bot_replay.apply_replies(stale, changes, contract)
        stale = originals()
        stale["support-status"][6]["lanes"]["main"][3]["path"] += "/other"
        with self.assertRaisesRegex(ValueError, "wrong recorded status edit"):
            bot_replay.apply_replies(stale, changes, contract)
