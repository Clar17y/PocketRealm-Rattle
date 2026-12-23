"""Verify saved measurements and their source manifests using only local Git objects."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess


def _validate_path(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_./+-]+", name):
        raise ValueError(f"Unsafe measurement path {name!r}")
    for part in name.split("/"):
        if not part or part.endswith(".") or part.lower() == ".git" or (
            hasattr(os.path, "isreserved") and os.path.isreserved(part)
        ):
            raise ValueError(f"Unsafe measurement path {name!r}")


def _working_bytes(root, name):
    path = root / name
    if not path.resolve().is_relative_to(root):
        raise ValueError(f"Path escapes checkout for {name}")
    return path.read_bytes() if path.is_file() else None


def _git(root, *args, data=b""):
    # Ubuntu 24.04's Git lacks --no-lazy-fetch. Disallow transports as well
    # as requesting local-only object access on versions that recognize it.
    env = dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "--no-replace-objects", *args], cwd=root,
                            input=data, capture_output=True, env=env)
    if result.returncode:
        raise ValueError(f"Cannot read local Git history. {result.stderr.decode(errors='replace').strip()}")
    return result.stdout


def _regular_files(root, commit):
    # Git 2.43 has no %(objectmode) atom in cat-file --batch.
    files = set()
    for entry in _git(root, "ls-tree", "-rz", "--full-tree", commit).split(b"\0"):
        header, _, name = entry.partition(b"\t")
        if header.startswith((b"100644 blob ", b"100755 blob ")):
            files.add(name)
    return files


def _blobs(root, specs, regular):
    """Check commit IDs and yield only the requested regular file contents."""
    requests = "".join(f"{spec}\n" for spec in specs).encode()
    stream = BytesIO(_git(root, "cat-file", "--batch=%(objecttype) %(objectsize)", data=requests))
    for spec in specs:
        header = stream.readline().split()
        if b"missing" in header:
            raise ValueError(f"Missing Git object for {spec}")
        if ":" in spec:
            commit, name = spec.split(":", 1)
            if len(header) != 2 or header[0] != b"blob" or name.encode() not in regular[commit]:
                raise ValueError(f"Expected regular Git blob for {spec}")
        elif len(header) != 2 or header[0] != b"commit":
            raise ValueError(f"Expected Git commit for {spec}")
        content = stream.read(int(header[-1]))
        if stream.read(1) != b"\n":
            raise ValueError(f"Incomplete Git object for {spec}")
        if ":" in spec:
            yield content


def unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON key in saved measurement")
    return data


def audit(root: Path, measurements: dict[str, str], *, records=None,
          manifest=None) -> tuple[int, list[str]]:
    """Count verified historical references and list working sources that have drifted."""
    root = root.resolve(strict=True)
    # Build summaries and the initial spending result have no comparable
    # source manifest. Pin their exact bytes without counting extra sources.
    targets = dict(records or {})
    if targets.keys() & measurements.keys():
        raise ValueError("Conflicting audit roles")
    targets.update(measurements)
    if not targets:
        return 0, []
    requests = []
    for name, commit in targets.items():
        _validate_path(name)
        if not name.endswith(".json"):
            raise ValueError(f"Expected JSON measurement for {name}")
        if not isinstance(commit, str) or not re.fullmatch("[0-9a-f]{40}", commit):
            raise ValueError(f"Invalid commit for {name}")
        requests.extend((commit, f"{commit}:{name}"))

    references = []
    regular = {commit: _regular_files(root, commit) for commit in set(targets.values())}
    results = _blobs(root, requests, regular)
    for (name, commit), recorded in zip(targets.items(), results, strict=True):
        if _working_bytes(root, name) != recorded:
            raise ValueError(f"Saved measurement {name} differs from {commit} or is missing")
        data = json.loads(recorded, object_pairs_hook=unique_keys)
        if name not in measurements:
            continue
        sources = None
        if isinstance(data, dict):
            sources = manifest(name, data) if manifest else data.get("source_sha256")
        if not isinstance(sources, dict) or not sources:
            raise ValueError(f"Missing or empty source manifest in {name}")
        for source, digest in sources.items():
            _validate_path(source)
            if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest):
                raise ValueError(f"Malformed SHA-256 for {source} in {name}")
            references.append((f"{commit}:{source}", source, digest))

    drift = set()
    current = {}
    blobs = _blobs(root, [spec for spec, _, _ in references], regular)
    for (spec, source, digest), blob in zip(references, blobs, strict=True):
        if sha256(blob).hexdigest() != digest:
            raise ValueError(f"Recorded SHA-256 differs for {spec}")
        if source not in current:
            content = _working_bytes(root, source)
            current[source] = None if content is None else sha256(content).hexdigest()
        if current[source] != digest:
            drift.add(source)
    return len(references), sorted(drift)
