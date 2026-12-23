"""Check the second series against original merges in local first-parent history."""
from pathlib import Path
import re

from evidence.sources import _blobs, _git, audit


def measurement_paths(area, entry):
    fields = {"pr", "title", "commit", "primary", "additional"}
    if (not isinstance(area, str) or not re.fullmatch("[a-z][a-z0-9_-]*", area)
            or not isinstance(entry, dict) or set(entry) != fields
            or type(entry["pr"]) is not int or entry["pr"] <= 0
            or not isinstance(entry["title"], str) or not entry["title"].strip()
            or not isinstance(entry["commit"], str) or not re.fullmatch("[0-9a-f]{40}", entry["commit"])
            or not isinstance(entry["additional"], list)):
        raise ValueError(f"Invalid study entry for {area!r}")
    primary = entry["primary"]
    names = ([] if primary is None else [primary]) + entry["additional"]
    if (not names or any(not isinstance(n, str) or not re.fullmatch("[a-zA-Z0-9_-]+", n) for n in names)
            or len(set(names)) != len(names)):
        raise ValueError(f"Invalid measurement list for {area}")
    return {f"{area}/results/{name}.json": entry["commit"] for name in names}


def _manifest(name, data):
    if name in ("bridge/results/build.json", "bridge/results/timing.json", "bridge/results/repeat.json"):
        return data.get("sources")
    if name == "rotation/results/lengths.json":
        return {"rotation/lengths.py": data.get("driver_sha256")}
    return data.get("source_sha256")


def _check_history(root, studies):
    if _git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("Full local history required")
    # As in reports/index.py, require additions relative to the first parent.
    history = _git(root, "log", "--no-color", "--first-parent", "--merges",
                   "--diff-merges=first-parent", "--no-renames", "--diff-filter=A",
                   "--raw", "--format=%x00%H %P%x09%s", "HEAD", "--")
    documents = {}
    requests = []
    for merge in history.split(b"\0")[1:]:
        header, *changes = merge.splitlines()
        ids, _, subject = header.partition(b"\t")
        commit = ids.partition(b" ")[0].decode("ascii")
        if commit not in studies:
            continue
        area, pr = studies[commit]
        if (not re.fullmatch(rb"[0-9a-f]{40}(?: [0-9a-f]{40}){2}", ids)
                or not subject.endswith(f" (#{pr})".encode())):
            raise ValueError(f"Expected original two-parent merge for PR #{pr}")
        added = {line.partition(b"\t")[2] for line in changes
                 if line.startswith((b":000000 100644 ", b":000000 100755 "))}
        docs = {f"{area}/README.md", f"{area}/results/REPORT.md"}
        if not all(path.encode() in added for path in docs):
            raise ValueError(f"PR #{pr} did not introduce regular study documents for {area}")
        documents[commit] = added
        requests.extend(ids.decode().split()[1:])
        requests.extend(f"{commit}:{path}" for path in docs)
    missing = studies.keys() - documents.keys()
    if missing:
        raise ValueError(f"Missing first-parent merge(s) in local history: {sorted(missing)}")
    # A tree entry alone does not prove the blob or second parent is local.
    list(_blobs(root, requests, documents))


def audit_new(root: Path, series: dict) -> tuple[int, list[str], int, int]:
    """Return reference count, working drift, measurement count and other record count."""
    root = root.resolve(strict=True)
    if not isinstance(series, dict) or not series:
        raise ValueError("Expected a nonempty study series")
    measurements = {}
    studies = {}
    prs = set()
    for area, entry in series.items():
        measurements.update(measurement_paths(area, entry))
        if entry["commit"] in studies or entry["pr"] in prs:
            raise ValueError(f"Repeated study merge or PR for {area}")
        studies[entry["commit"]] = area, entry["pr"]
        prs.add(entry["pr"])
    _check_history(root, studies)

    records = {}
    for commit, (area, _) in studies.items():
        paths = _git(root, "ls-tree", "-rz", "--name-only", commit, "--", f"{area}/results/")
        for path in paths.decode().split("\0"):
            if path.endswith(".json") and path not in measurements:
                records[path] = commit
    count, drift = audit(root, measurements, records=records, manifest=_manifest)
    return count, drift, len(measurements), len(records)
