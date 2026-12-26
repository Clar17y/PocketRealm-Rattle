"""Unit tests for online.postgres.schema."""
from __future__ import annotations

import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest import mock

from online.postgres import schema


def _run_git(cwd: Path, *args: str) -> None:
    env = dict(
        os.environ,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_AUTHOR_NAME="Test",
        GIT_AUTHOR_EMAIL="test@example.com",
        GIT_COMMITTER_NAME="Test",
        GIT_COMMITTER_EMAIL="test@example.com",
    )
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", f"core.hooksPath={os.devnull}", *args],
        cwd=cwd,
        env=env,
        check=True,
        capture_output=True,
    )


def _git_rev_parse(cwd: Path, rev: str = "HEAD") -> str:
    out = subprocess.check_output(["git", "rev-parse", rev], cwd=cwd)
    return out.decode("ascii").strip()


def _init_repo_with_migrations(repo: Path, migrations: dict[str, str]) -> str:
    _run_git(repo, "init")
    mig_root = repo / "packages" / "database" / "prisma" / "migrations"
    for name, content in migrations.items():
        d = mig_root / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "migration.sql").write_text(content, encoding="utf-8")
    _run_git(repo, "add", ".")
    _run_git(repo, "commit", "-m", "migrations")
    return _git_rev_parse(repo)


class SchemaLoaderTests(unittest.TestCase):
    def test_invalid_reference_paths_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = root / "does_not_exist"
            with self.assertRaises(FileNotFoundError):
                schema.bootstrap(missing)

            file_path = root / "file.txt"
            file_path.write_text("x", encoding="utf-8")
            with self.assertRaises(ValueError):
                schema.bootstrap(file_path)

            not_git = root / "plain_dir"
            not_git.mkdir()
            with self.assertRaises(ValueError):
                schema.bootstrap(not_git)

        with self.assertRaises(TypeError):
            schema.bootstrap("not/a/path")  # type: ignore[arg-type]

    def test_missing_pinned_commit_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            _run_git(repo, "init")
            (repo / "README.md").write_text("init\n", encoding="utf-8")
            _run_git(repo, "add", "README.md")
            _run_git(repo, "commit", "-m", "init")
            with self.assertRaises(ValueError):
                schema.bootstrap(repo)

    def test_dirty_worktree_ignored_and_order_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            names = [f"2026010100000{i}_step_{i}" for i in range(3)]
            pinned = _init_repo_with_migrations(
                repo,
                {
                    name: f'CREATE TABLE "{name}" (id INT PRIMARY KEY);\n'
                    for name in reversed(names)
                },
            )

            mig_root = repo / "packages" / "database" / "prisma" / "migrations"
            (mig_root / names[0] / "migration.sql").write_text(
                "DROP TABLE should_not_appear;\n", encoding="utf-8"
            )
            extra = mig_root / "20260101000009_dirty"
            extra.mkdir()
            (extra / "migration.sql").write_text(
                "CREATE TABLE dirty_table (id INT);\n", encoding="utf-8"
            )
            _run_git(repo, "add", ".")
            _run_git(repo, "commit", "-m", "newer head commit")
            (mig_root / names[1] / "migration.sql").write_text(
                "CREATE TABLE uncommitted_dirty (id INT);\n", encoding="utf-8"
            )

            with (
                mock.patch.object(schema, "PINNED_COMMIT", pinned),
                mock.patch.object(schema, "EXPECTED_MIGRATION_COUNT", len(names)),
            ):
                sql = schema.bootstrap(repo).decode("utf-8")

            self.assertNotIn("should_not_appear", sql)
            self.assertNotIn("dirty_table", sql)
            self.assertNotIn("uncommitted_dirty", sql)
            markers = re.findall(r"^-- migration: (.+)$", sql, re.M)
            self.assertEqual(markers, sorted(names))

    def test_empty_migration_wrong_count_and_bad_utf8_fail_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            pinned = _init_repo_with_migrations(repo, {"20260101_init": "   \n"})

            with mock.patch.object(schema, "PINNED_COMMIT", pinned):
                with self.assertRaises(ValueError):
                    schema.bootstrap(repo)

            with (
                mock.patch.object(schema, "PINNED_COMMIT", pinned),
                mock.patch.object(schema, "EXPECTED_MIGRATION_COUNT", 1),
            ):
                with self.assertRaises(ValueError):
                    schema.bootstrap(repo)

            bad_mig = (
                repo / "packages" / "database" / "prisma" / "migrations" / "20260101_init" / "migration.sql"
            )
            bad_mig.write_bytes(b"\xff\xfe\x00")
            _run_git(repo, "add", ".")
            _run_git(repo, "commit", "-m", "invalid utf8")
            bad_pinned = _git_rev_parse(repo)
            with (
                mock.patch.object(schema, "PINNED_COMMIT", bad_pinned),
                mock.patch.object(schema, "EXPECTED_MIGRATION_COUNT", 1),
            ):
                with self.assertRaises(UnicodeDecodeError):
                    schema.bootstrap(repo)

    def test_bootstrap_guards_transactions_and_no_secrets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            pinned = _init_repo_with_migrations(
                repo,
                {
                    "20260101_init": "CREATE TABLE accounts (id TEXT PRIMARY KEY);\n",
                    "20260102_next": "CREATE TABLE players (id TEXT PRIMARY KEY);\n",
                },
            )

            with (
                mock.patch.object(schema, "PINNED_COMMIT", pinned),
                mock.patch.object(schema, "EXPECTED_MIGRATION_COUNT", 2),
            ):
                raw = schema.bootstrap(repo)

        self.assertNotIn(b"\r", raw)
        sql = raw.decode("utf-8")
        self.assertIn(f"current_database() <> '{schema.TARGET_DATABASE}'", sql)
        self.assertIn("RAISE EXCEPTION 'bootstrap refused:", sql)
        self.assertIn("SET search_path = public;", sql)
        self.assertEqual(sql.count("\nBEGIN;\n"), 2)
        self.assertEqual(sql.count("\nCOMMIT;\n"), 2)
        self.assertNotIn("_prisma_migrations", sql)
        self.assertNotIn("PGPASSWORD", sql)
        self.assertNotIn("psql ", sql)

    def test_validation_sql_structure_and_guards(self) -> None:
        raw = schema.validation()
        self.assertIsInstance(raw, bytes)
        self.assertNotIn(b"\r", raw)
        sql = raw.decode("utf-8")

        self.assertTrue(sql.endswith("SELECT 'schema-ok' AS status;\n"))
        self.assertIn(f"current_database() <> '{schema.TARGET_DATABASE}'", sql)
        self.assertIn("RAISE EXCEPTION 'schema validation refused:", sql)
        self.assertIn("RAISE EXCEPTION 'schema validation failed: missing tables:", sql)
        self.assertIn("RAISE EXCEPTION 'schema validation failed: unexpected tables:", sql)
        self.assertIn("RAISE EXCEPTION 'schema validation failed: expected enums [ConditionType, ResourceType]", sql)
        self.assertIn("RAISE EXCEPTION 'schema validation failed: enum % mismatch:", sql)
        self.assertIn("RAISE EXCEPTION 'schema validation failed: missing constraints:", sql)
        self.assertIn("RAISE EXCEPTION 'schema validation failed: missing or invalid indexes:", sql)
        self.assertIn("con.convalidated", sql)
        self.assertIn("i.indisvalid", sql)
        self.assertIn("i.indisready", sql)
        self.assertNotIn("PGPASSWORD", sql)
        self.assertNotIn("psql ", sql)


if __name__ == "__main__":
    unittest.main()
