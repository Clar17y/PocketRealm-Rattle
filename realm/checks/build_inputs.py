"""Common source binding for recorded native game builds."""
from hashlib import sha256
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]


def verify_manifest(record, expected_count, required, verify_bytes=False):
    hashes = record["source_sha256"]
    if len(hashes) != expected_count or not set(required) <= hashes.keys():
        raise ValueError("Unexpected set of recorded inputs")
    for name, digest in hashes.items():
        if (not re.fullmatch(r"[a-zA-Z0-9_./-]+", name)
                or name.startswith("/") or ".." in name or not re.fullmatch("[a-f0-9]{64}", digest)):
            raise ValueError("Unexpected source name or hash")
        if verify_bytes:
            path = ROOT / name
            if path.resolve() != path or not path.is_file() or sha256(path.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Recorded source differs at {name}")
