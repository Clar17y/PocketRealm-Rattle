"""Tie a rebuilt release to the measured program, the recorded campaigns and its report."""
from hashlib import sha256
import json
from pathlib import Path
import re

from evidence.sources import unique_keys
from realm.field.results.check import digest, read, require
from realm.wilds.results.check import exact

REALM = Path(__file__).resolve().parents[1]
TREE = "https://github.com/Clar17y/PocketRealm-Rattle/tree/"


def tie(raw, expected, build, report):
    """A checkout cannot rebuild the release, so each area pins the record it published."""
    require(sha256(raw).hexdigest() == expected, "release record")
    release = json.loads(raw, object_pairs_hook=unique_keys)
    require(release["measured_binary_sha256"] == build["binary_sha256"] != release["binary_sha256"],
            "measured program")
    sources, changed = build["source_sha256"], release["changed_source_sha256"]
    require(changed and all(name in sources and sources[name] != value for name, value in changed.items()),
            "changed inputs")
    # A campaign in this area may hash whole pages. A listed digest must replace the measured one, and nothing else
    # in that result may differ. Once a later area records the released pages, a record without the digest would pass
    # here too. Only the pinned hash of the record refuses that.
    replays, pages = release["replay_sha256"], release.get("page_sha256", {})
    require(pages.keys() <= replays.keys() & build["observations"].keys() and all(map(digest, pages.values())),
            "release pages")
    for name, value in replays.items():
        paths = (*REALM.glob(f"results/{name}.json"), *REALM.glob(f"*/results/{name}.json"))
        outputs = [path.read_bytes() for path in paths]
        if name in pages:
            measured, field = build["observations"][name]["result_sha256"], rb"\g<1>" + pages[name].encode()
            outputs = [re.sub(rb'("replay_sha256": ?")[0-9a-f]{64}', field, data) for data in outputs
                       if sha256(data).hexdigest() == measured != value]
        require(any(sha256(data).hexdigest() == value for data in outputs), f"release {name}")
    # Other sections give the measured program's figures.
    section = report.partition("\n## Checking the merged release\n")[2].partition("\n## ")[0]
    full, later = release.get("verification"), ()
    if full:  # Since the seasons a record also holds its own full check and the commit whose build was timed.
        later = (f"{len(sources):,} inputs", f"{len(changed)} changed", f"{full['parts']} parts", f"{full['wall_s']:,.2f} seconds",
                 f"{full['faults_refused']:,} deliberate faults", f"[commit before]({TREE}{release['timed_revision']})")
        require(set(re.findall(r"`([^`\s]+/[^`\s]+)`", section)) == changed.keys(), "changed inputs of the report")
    for figure in (f"{release['wall_s']:,.2f} seconds", f"{release['peak_kib']:,} KiB",
                   f"{release['cached_steps']} of its {release['steps']} steps",
                   f"{release['app_tests']} application tests", f"{len(replays)} campaign comparisons",
                   f"[merged game]({TREE}{release['release_revision']})",
                   f"[measured revision]({TREE}{release['measured_revision']})",
                   *later, *(f"`{name}`" for name in (*changed, *pages))):
        require(re.search(rf"(?<![\d,.]){re.escape(figure)}", section), f"release report lacks {figure}")
    return release


def verify(raw, expected, build, report):
    """The early releases also ended the same private saves as the Token shop release did."""
    release, shop = tie(raw, expected, build, report), read("release", REALM / "tokens/results")
    for name in ("inventories", "protected_after"):
        exact(release[name], shop[name], name)
