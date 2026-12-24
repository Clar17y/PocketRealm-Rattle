"""Tie a rebuilt release to the measured program, the recorded campaigns and its report."""
from hashlib import sha256
import json
from pathlib import Path
import re

from evidence.sources import unique_keys
from realm.field.results.check import read, require
from realm.wilds.results.check import exact

REALM = Path(__file__).resolve().parents[1]
TREE = "https://github.com/Clar17y/PocketRealm-Rattle/tree/"


def verify(raw, expected, build, report):
    """A checkout cannot rebuild the release, so each area pins the record it published."""
    require(sha256(raw).hexdigest() == expected, "release record")
    release = json.loads(raw, object_pairs_hook=unique_keys)
    require(release["measured_binary_sha256"] == build["binary_sha256"] != release["binary_sha256"],
            "measured program")
    sources, changed = build["source_sha256"], release["changed_source_sha256"]
    require(changed and all(name in sources and sources[name] != value for name, value in changed.items()),
            "changed inputs")
    replays = release["replay_sha256"]
    for name, value in replays.items():
        paths = (*REALM.glob(f"results/{name}.json"), *REALM.glob(f"*/results/{name}.json"))
        require(any(sha256(path.read_bytes()).hexdigest() == value for path in paths), f"release {name}")
    # The same private saves must end as they did in the Token shop release.
    shop = read("release", REALM / "tokens/results")
    for name in ("inventories", "protected_after"):
        exact(release[name], shop[name], name)
    # Other sections give the measured program's figures.
    section = report.partition("\n## Checking the merged release\n")[2].partition("\n## ")[0]
    for figure in (f"{release['wall_s']:,.2f} seconds", f"{release['peak_kib']:,} KiB",
                   f"{release['cached_steps']} of its {release['steps']} steps",
                   f"{release['app_tests']} application tests", f"{len(replays)} campaign comparisons",
                   f"[merged game]({TREE}{release['release_revision']})",
                   f"[measured revision]({TREE}{release['measured_revision']})",
                   *(f"`{name}`" for name in changed)):
        require(re.search(rf"(?<![\d,.]){re.escape(figure)}", section), f"release report lacks {figure}")
