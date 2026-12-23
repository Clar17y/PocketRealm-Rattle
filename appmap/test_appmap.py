"""Focused unit tests for appmap.check."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from appmap import check


class AppmapOfflineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.manifest = json.loads(check.MANIFEST_PATH.read_text(encoding="utf-8"))

    def test_recorded_manifest_and_readme_are_valid(self) -> None:
        check.validate_manifest(self.manifest)
        check.validate_readme(self.manifest)

    def test_a_valid_link_in_the_wrong_group_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            text = check.README_PATH.read_text(encoding="utf-8")
            path = Path(tmp) / "README.md"
            path.write_text(text.replace("../assignment/README.md", "../rooms/README.md"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Stale feature links"):
                check.validate_readme(self.manifest, path)

    def test_detects_altered_count(self) -> None:
        bad = deepcopy(self.manifest)
        bad["counts"]["surfaces"]["api_routes"] += 1
        with self.assertRaisesRegex(ValueError, "Count mismatch for surfaces.api_routes"):
            check.validate_manifest(bad)

    def test_detects_duplicate_and_overlapping_paths(self) -> None:
        bad = deepcopy(self.manifest)
        dup_path = bad["surfaces"]["api_routes"][0]
        bad["surfaces"]["unassigned"].append(dup_path)
        bad["counts"]["surfaces"]["unassigned"] += 1
        bad["counts"]["non_test_ts_total"] += 1
        bad["counts"]["tracked_total"] += 1
        with self.assertRaisesRegex(ValueError, "appears in multiple buckets"):
            check.validate_manifest(bad)

    def test_detects_wrong_association_source_path(self) -> None:
        bad = deepcopy(self.manifest)
        bad["feature_groups"][0]["services"].append("apps/api/src/services/nonexistent.ts")
        with self.assertRaisesRegex(ValueError, "unknown service"):
            check.validate_manifest(bad)

    def test_detects_uncovered_mount_in_feature_groups(self) -> None:
        bad = deepcopy(self.manifest)
        bad["feature_groups"][0]["mounts"] = []
        with self.assertRaisesRegex(ValueError, "Uncovered mounts"):
            check.validate_manifest(bad)

    def test_detects_stale_readme_count_and_broken_link(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            readme = Path(tmp) / "README.md"
            readme.write_text(
                f"Revision {check.REVISION} without counts or [bad](../does-not-exist/README.md)\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Broken relative link"):
                check.validate_readme(self.manifest, readme)

            readme.write_text(f"Revision {check.REVISION} only\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "README.md missing count"):
                check.validate_readme(self.manifest, readme)


class AppmapExtractorTests(unittest.TestCase):
    def test_classify_paths_routes_unassigned_and_exclusions(self) -> None:
        paths = [
            "apps/api/src/routes/health.ts",
            "apps/api/src/routes/health.test.ts",
            "apps/api/src/services/turnBankService.ts",
            "apps/discord-bot/src/index.ts",
            "packages/database/prisma/seed.d.ts",
            "packages/database/prisma/schema.prisma",
        ]
        surfaces, excluded = check.classify_paths(paths)
        self.assertEqual(surfaces["api_routes"], ["apps/api/src/routes/health.ts"])
        self.assertEqual(surfaces["api_services"], ["apps/api/src/services/turnBankService.ts"])
        self.assertEqual(surfaces["unassigned"], ["apps/discord-bot/src/index.ts"])
        self.assertEqual(excluded["tests"], ["apps/api/src/routes/health.test.ts"])
        self.assertEqual(excluded["ambient_generated"], ["packages/database/prisma/seed.d.ts"])
        self.assertEqual(excluded["non_ts_assets"], ["packages/database/prisma/schema.prisma"])

    def test_extract_mounts_detects_duplicate_prefix_and_ambiguity(self) -> None:
        app_ts = (
            "import { healthRouter } from './routes/health';\n"
            "import { explorationRouter } from './routes/exploration';\n"
            "app.use(helmet());\n"
            "app.use(healthRouter);\n"
            "app.use('/api/v1/exploration', explorationRouter);\n"
        )
        routes = [
            "apps/api/src/routes/health.ts",
            "apps/api/src/routes/exploration.ts",
            "apps/api/src/routes/exploration/index.ts",
        ]
        mounts, ambiguities = check.extract_mounts(app_ts, routes)
        self.assertEqual(len(mounts), 2)
        self.assertEqual(mounts[0]["kind"], "unprefixed")
        self.assertEqual(mounts[1]["source"], "apps/api/src/routes/exploration.ts")
        self.assertEqual(len(ambiguities), 2)
        self.assertEqual(ambiguities[0]["kind"], "dual_file_and_index")
        self.assertEqual(ambiguities[1]["kind"], "index_not_directly_mounted")

        dup_app = app_ts + "app.use('/api/v1/exploration', healthRouter);\n"
        with self.assertRaisesRegex(ValueError, "Duplicate mount prefix"):
            check.extract_mounts(dup_app, routes)

    def test_extract_schema_detects_duplicate_model_and_ignores_comments(self) -> None:
        schema = (
            "// model FakeInComment {\n"
            "model Player {\n  id String @id\n}\n"
            "enum ResourceType {\n  HP\n}\n"
        )
        models, enums = check.extract_schema(schema)
        self.assertEqual(models, ["Player"])
        self.assertEqual(enums, ["ResourceType"])

        with self.assertRaisesRegex(ValueError, "Duplicate Prisma models"):
            check.extract_schema(schema + "\nmodel Player {\n  id String @id\n}\n")

    def test_false_positive_non_router_middleware_and_drift_detection(self) -> None:
        # Non-router app.use(helmet()) must not be treated as a route mount
        app_ts = (
            "import { healthRouter } from './routes/health';\n"
            "app.use(helmet());\n"
            "app.use(express.json({ limit: '100kb' }));\n"
            "app.use(healthRouter);\n"
        )
        mounts, ambiguities = check.extract_mounts(app_ts, ["apps/api/src/routes/health.ts"])
        self.assertEqual([m["router"] for m in mounts], ["healthRouter"])
        self.assertEqual(ambiguities, [])

        # Drift against recorded manifest is caught by main(['--game', ...])
        drifted = deepcopy(json.loads(check.MANIFEST_PATH.read_text(encoding="utf-8")))
        drifted["counts"]["models_total"] = 999
        with patch.object(check, "build_manifest", return_value=drifted):
            with self.assertRaisesRegex(SystemExit, "differs from the pinned game tree"):
                check.main(["--game", "unused-mock-path"])


class HandlerTests(unittest.TestCase):
    def test_every_original_method_and_path_is_distinct(self):
        data = json.loads(check.MANIFEST_PATH.read_bytes(), object_pairs_hook=check.unique_keys)
        self.assertEqual(len(data["handlers"]), 278)
        for key, file in [
            ("POST /api/v1/premium/webhook/stripe", "premiumWebhook.ts"),
            ("GET /health", "health.ts"),
            ("POST /api/v1/crafting/forge/upgrade", "crafting/forge.ts"),
            ("POST /api/v1/exploration/start", "exploration/start.ts"),
            ("GET /api/v1/combat/logs/:id/fights", "combat/logs.ts"),
        ]:
            self.assertEqual(data["handlers"][key][1], check.handlers.ROUTES + file)
        data["handlers"]["GET /health"][1] = "apps/api/src/app.ts"
        with self.assertRaisesRegex(ValueError, "Inconsistent registration"):
            check.handlers.render(data)

    def test_only_literal_router_calls(self):
        text = ("// fakeRouter.get('/example', handler)\n"
                "  Promise.all(jobs)\n  router.post(\n    '/start', handler)\n")
        self.assertEqual(list(check.handlers.registrations(text)), [("router", "POST", "/start", 3)])
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            list(check.handlers.registrations("router.get(dynamic, handler)"))

    def test_rejects_omitted_mount_and_duplicate_key(self):
        with self.assertRaisesRegex(ValueError, "missing mounts"):
            check.extract_mounts("import { combatRouter } from './routes/combat';", [])
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            json.loads('{"GET /health": 1, "GET /health": 2}', object_pairs_hook=check.unique_keys)

    def test_offline_checks_pin_and_breakdown(self):
        good = json.loads(check.MANIFEST_PATH.read_bytes())
        for section, field in [("trees", "apps"), ("counts", "wiki_pages_total"),
                               ("counts", "handlers_total"), ("counts", "mounts_by_kind")]:
            bad = deepcopy(good)
            bad[section][field] = None
            with self.assertRaises(ValueError):
                check.validate_manifest(bad)


if __name__ == "__main__":
    unittest.main()
