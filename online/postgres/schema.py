"""Read-only Git migration loader and checked SQL bootstrap/validation."""
from __future__ import annotations

from pathlib import Path
import re

from evidence.sources import _blobs, _regular_files

PINNED_COMMIT = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
TARGET_DATABASE = "pocketrealm_parity"
EXPECTED_MIGRATION_COUNT = 107

_HERE = Path(__file__).resolve().parent
_MIGRATION_PREFIX = b"packages/database/prisma/migrations/"
_MIGRATION_PATH_RE = re.compile(
    r"^packages/database/prisma/migrations/([^/]+)/migration\.sql$"
)


def _read_sql_asset(filename: str) -> str:
    """Load a checked-in SQL file with normalized LF line endings."""
    raw = (_HERE / filename).read_text(encoding="utf-8")
    return raw.replace("\r\n", "\n").replace("\r", "\n")


def _load_migrations(reference: Path) -> list[tuple[str, str]]:
    """Load and validate all pinned migration.sql blobs in sorted order."""
    if not isinstance(reference, Path):
        raise TypeError("reference must be a pathlib.Path")
    root = reference.resolve(strict=True)
    if not root.is_dir():
        raise ValueError(f"Reference path is not a directory: {root}")

    regular = _regular_files(root, PINNED_COMMIT)
    migration_paths = sorted(
        path
        for raw_path in regular
        if raw_path.startswith(_MIGRATION_PREFIX)
        and _MIGRATION_PATH_RE.fullmatch(
            path := raw_path.decode("utf-8", errors="strict")
        )
    )
    if len(migration_paths) != EXPECTED_MIGRATION_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_MIGRATION_COUNT} migration.sql blobs at "
            f"{PINNED_COMMIT}, found {len(migration_paths)}"
        )

    specs = [PINNED_COMMIT, *(f"{PINNED_COMMIT}:{path}" for path in migration_paths)]
    blobs = list(_blobs(root, specs, {PINNED_COMMIT: regular}))
    migrations: list[tuple[str, str]] = []
    for path, raw in zip(migration_paths, blobs, strict=True):
        sql = raw.decode("utf-8", errors="strict").replace("\r\n", "\n").replace("\r", "\n")
        if not sql.strip():
            raise ValueError(f"Empty migration.sql blob at {PINNED_COMMIT}:{path}")
        match = _MIGRATION_PATH_RE.fullmatch(path)
        assert match is not None
        migrations.append((match.group(1), sql.rstrip("\n")))
    return migrations


def bootstrap(reference: Path) -> bytes:
    """Return UTF-8 SQL to bootstrap pocketrealm_parity from pinned migrations."""
    migrations = _load_migrations(reference)
    guard = (
        f"-- PocketRealm parity schema bootstrap ({PINNED_COMMIT})\n"
        + _read_sql_asset("bootstrap_guard.sql")
    )
    parts = [guard]
    for name, sql in migrations:
        parts.append(f"-- migration: {name}\nBEGIN;\n{sql}\nCOMMIT;\n")
    return "\n".join(parts).encode("utf-8")


def validation() -> bytes:
    """Return UTF-8 SQL to verify the bootstrapped PostgreSQL 16 catalog."""
    return _read_sql_asset("validate.sql").encode("utf-8")
