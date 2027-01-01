"""Recording and program inventories for the release check."""
import gzip
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import bot_replay
import record
import steps


class Sources(unittest.TestCase):
    def test_build_targets_and_comparison_files(self):
        script = (steps.ROOT / "scripts/verify-server.sh").read_text(encoding="utf8")
        targets = " ".join("//realm/" + name + "/..." for name in steps.SERVER_TREES)
        self.assertIn(targets, script)
        self.assertIn("//realm/{" + ",".join(steps.PROBES) + "}/probe:probe", script)
        checks = steps.REALM / "checks"
        pending = [name + ".mjs" for name in steps.COMPARE]
        used = set()
        while pending:
            name = pending.pop()
            if name in used:
                continue
            used.add(name)
            text = (checks / name).read_text(encoding="utf8")
            pending.extend(re.findall(r"""['"]\./([\w.-]+\.(?:mjs|txt))['"]""", text))
        self.assertEqual(used - {name + ".mjs" for name in steps.COMPARE}, set(steps.CHECK_FILES) - {"foreign.py"})
        with patch.object(steps, "fingerprint", lambda files: {p for _, p in files}):
            included = steps.inputs()
        self.assertTrue({checks / name for name in used | {"foreign.py"}} <= included)
        self.assertIn(steps.ROOT / "inventory/pinned.mjs", included)
        self.assertIn(steps.ROOT / "regen/src/lib.rt", included)
        self.assertNotIn(steps.REALM / "app/BUILD.bazel", included)

    def test_server_inputs_follow_packages_and_test_dependencies(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            def write(name, text=""):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf8")

            write("realm/online/app/BUILD.bazel", 'deps = ["//realm/rule:rule"]')
            write("realm/rule/BUILD.bazel", "test_deps = ['//kernel']")
            write("kernel/BUILD.bazel", 'deps = ["//realm/rule"]')
            write("realm/api/probe/BUILD.bazel", 'deps = ["//realm/api"]')
            write("realm/api/BUILD.bazel")
            write("realm/app/BUILD.bazel")
            write("offline/BUILD.bazel")
            write("realm/rule/local/BUILD.bazel")
            digest = steps.digest
            with patch.multiple(steps, ROOT=root, REALM=root / "realm", HERE=root / "online/server",
                                REFERENCE=root / "online/reference", digest=lambda p: digest(p) if p.is_file() else ""):
                for name in ("realm/app/src/main.rt", "offline/src/lib.rt", "realm/rule/local/src/lib.rt",
                             "realm/checks/lifecycle.py", "realm/rule/src/lib.rt", "kernel/src/lib.rt",
                             "realm/online/app/src/lib.rt", "realm/api/src/lib.rt", "realm/storage/x.rt", "realm/foreign/x.rs",
                             "online/__init__.py", ".bazelignore", "online/reference/lab.py", "scripts/verify-server.sh", "realm/checks/api_routes.txt",
                             "online/original_tests/verdicts.jsonl", "realm/pvp/results/pvp_replay.json"):
                    with self.subTest(name=name):
                        write(name)
                        before = steps.inputs()
                        write(name, "changed")
                        local = name.startswith(("realm/app/", "offline/", "realm/rule/local/", "realm/checks/lifecycle"))
                        self.assertEqual(before == steps.inputs(), local)

    def test_service_suites_are_part_of_the_same_catalogue(self):
        suites = steps.catalogue([])
        for prefix, count in (("pay-", 12), ("push-", 35), ("discord-", 25)):
            selected = [name for name in suites if name.startswith(prefix)]
            self.assertGreaterEqual(len(selected), count)
            for name in selected:
                with gzip.open(steps.ARCHIVES / (name + ".json.gz")) as archive:
                    rows = json.load(archive)["steps"]
                self.assertEqual(suites[name]["steps"], len(rows))
                self.assertGreater(suites[name]["requests"], 0)
        # An older lab can lack both the cases and their recordings.
        prefixes = ("pay-", "push-", "discord-")
        ordinary = [p for p in steps.ARCHIVES.glob("*.json.gz") if not p.name.startswith(prefixes)]
        cases = [p for p in (steps.REFERENCE / "cases").glob("*.mjs") if not p.name.startswith(prefixes)]
        with patch("steps.ARCHIVES") as archives, patch("steps.REFERENCE") as reference:
            archives.glob.return_value = ordinary
            (reference / "cases").glob.return_value = cases
            with self.assertRaisesRegex(ValueError, "reference suites"):
                steps.catalogue([])

    def test_bot_cases_labs_and_recordings_are_inputs(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            paths = ("lab.py", "pair.py", "cases/start.mjs", "recordings/start.json.gz",
                     "pairs/cases/pair-link.mjs", "pairs/recordings/pair-link.json.gz")
            for name in paths:
                path = root / "online/bot" / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            with patch.multiple(steps, ROOT=root, REALM=root / "realm", REFERENCE=root / "lab", HERE=root / "here",
                                fingerprint=lambda files: [name for name, _ in files]):
                self.assertEqual(sorted(n for n in steps.inputs() if n.startswith("bot/")), sorted("bot/" + n for n in paths))

    def test_order_and_image(self):
        self.assertEqual(steps.STEPS, ("sources", "prove", "compare", "trials", "replay", "bot", "faults"))
        self.assertIn("bot", steps.WITH_POSTGRES)

    def test_routes_include_service_addresses(self):
        routes = steps.read(steps.ARCHIVES / "routes.json")
        self.assertEqual(record.route_count(routes), 278)

    def test_service_trials_include_the_joint_delivery_check(self):
        runs = steps.trials()
        for script in ("payments", "push", "discord_links", "discord_desk", "outside_fields", "outside"):
            self.assertEqual(runs.count(f"{script}.py ./online"), 1)


class Bot(unittest.TestCase):
    def test_native_suite_lengths(self):
        suites = steps.bot_catalogue()
        self.assertEqual(suites["fatal"], {"steps": 2})
        self.assertEqual(suites["pair-notices"], {"steps": 30, "named": 1})
        self.assertEqual(suites["pair-trouble"], {"steps": 13, "named": 4})
        self.assertEqual(suites["pure-config"], {"calls": 135})
        self.assertFalse(any(name.startswith("redis-") for name in suites))
        self.assertEqual(sum(name.startswith("pair-") for name in suites), 7)
        self.assertEqual(suites["malformed"], {"steps": 46})
        self.assertEqual(suites["malformed-duel"], {"steps": 10})
        self.assertEqual(len(suites), 38)

    def test_missing_cases_and_archives(self):
        trouble = steps.ROOT / "online/bot/pairs/recordings/pair-trouble.json.gz"
        with TemporaryDirectory() as temp, patch.object(steps, "ROOT", Path(temp)):
            root = Path(temp) / "online/bot"
            for folder, name in ((root, "start"), (root, "pure-xp"), (root / "pairs", "pair-link")):
                case = folder / "cases" / (name + ".mjs")
                archive = folder / "recordings" / (name + ".json.gz")
                for path in (case, archive):
                    path.parent.mkdir(parents=True, exist_ok=True)
                case.touch()
                archive.write_bytes(gzip.compress(b'[{"name":"ready"}]'))
            with self.assertRaisesRegex(ValueError, "missing paired ticket recovery"):
                steps.bot_catalogue()
            (root / "pairs/cases/pair-trouble.mjs").touch()
            (root / "pairs/recordings/pair-trouble.json.gz").write_bytes(trouble.read_bytes())
            expected = {"start": {"steps": 1}, "pure-xp": {"calls": 1}, "pair-link": {"steps": 1},
                        "pair-trouble": {"steps": 13, "named": 4}}
            self.assertEqual(steps.bot_catalogue(), expected)
            for path in sorted(root.rglob("*.*")):
                with self.subTest(path=path):
                    saved = path.read_bytes()
                    path.unlink()
                    with self.assertRaises(ValueError):
                        steps.bot_catalogue()
                    path.write_bytes(saved)
            (root / "cases/redis-only.mjs").touch()
            self.assertEqual(steps.bot_catalogue(), expected)
            for bad in (b"[]", b'{"name":"ready"}'):
                archive.write_bytes(gzip.compress(bad))
                with self.assertRaises(ValueError):
                    steps.bot_catalogue()

    def test_only_complete_clean_summaries_count(self):
        suites = {"pure-xp": {"calls": 5}, "start": {"steps": 3}, "pair-link": {"steps": 8}}
        lines = ["start 3 steps 0 exceptions", "pure-xp 5 calls 0 different", "pair-link 8 steps 0 differences",
                 f"tickets {steps.ticket_steps()} steps 0 different"]
        prefix = bot_replay.marker(bot_replay.expected(steps.ROOT / "online/bot")) + "\n"
        with patch.object(record, "bot_catalogue", return_value=suites):
            self.assertEqual(record.bot_results(prefix + "\n".join(lines)), suites)
            for i, line in enumerate(lines):
                for change in ([], [line, line], [line.replace(" 0 ", " 1 ")], [line.replace(line.split()[1], "9")],
                               [line.split()[0] + " 3 steps 0 differences"], [line, "unexpected"]):
                    with self.subTest(original=line, change=change), self.assertRaises(ValueError):
                        record.bot_results(prefix + "\n".join(lines[:i] + change + lines[i+1:]))

    def test_capture_uses_the_recordings(self):
        lines = ["image sha256:" + "0"*64]
        for name in ("online", "standstill", "discordbot", "botstandstill"):
            lines.append("1"*64 + "  " + name)
        marker = bot_replay.marker(bot_replay.expected(steps.ROOT / "online/bot"))
        paired = "paired " + bot_replay.marker(bot_replay.paired(steps.ROOT / "online/bot"))
        with gzip.open(steps.ARCHIVES / "tickets.cli.gz") as archive:
            lines.extend([marker, paired, f"tickets {len(json.load(archive))} steps 0 different"])
        expected = {}
        for folder in ("online/bot", "online/bot/pairs"):
            for path in (steps.ROOT / folder / "recordings").glob("*.json.gz"):
                name = path.name.removesuffix(".json.gz")
                if name.startswith("redis-"):
                    continue
                with gzip.open(path) as archive:
                    count = len(json.load(archive))
                if name == "fatal":
                    count = 2
                unit, status = ("calls", "different") if name.startswith("pure-") else (
                    "steps", "differences" if name.startswith("pair-") else "exceptions")
                lines.append(f"{name} {count} {unit} 0 {status}")
                expected[name] = {unit: count}
                if named := {"pair-notices": 1, "pair-trouble": 4}.get(name):
                    expected[name]["named"] = named
        with TemporaryDirectory() as temp, patch.object(record, "inputs", return_value="now"):
            path = Path(temp) / "bot-1.log"
            path.write_text("\n".join(lines))
            self.assertEqual(record.capture("bot", path, "now")["result"], expected)
            for digest in (marker, paired):
                for replacement in ("", digest + "0", digest + "\n" + digest):
                    path.write_text("\n".join(lines).replace(digest, replacement))
                    with self.assertRaises(ValueError):
                        record.capture("bot", path, "now")
            path.write_text("\n".join(lines).replace("fatal 2 steps", "fatal 4 steps"))
            with self.assertRaises(ValueError):
                record.capture("bot", path, "now")


if __name__ == "__main__":
    unittest.main()
