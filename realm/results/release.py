"""Tie a rebuilt release to the measured program, the recorded campaigns and its report."""
from hashlib import sha256
from pathlib import Path

from realm.field.results.check import digest, positive, read, require
from realm.wilds.results.check import exact

REALM = Path(__file__).resolve().parents[1]
FIELDS = {"binary_sha256", "release_revision", "measured_revision", "measured_binary_sha256",
          "changed_source_sha256", "app_tests", "wall_s", "peak_kib", "steps", "cached_steps",
          "replay_sha256", "inventories", "protected_after"}


def verify(release, build, report):
    require(isinstance(release, dict) and set(release) == FIELDS, "release fields")
    program, measured = release["binary_sha256"], build["binary_sha256"]
    require(digest(program) and program != measured, "release program")
    require(release["measured_binary_sha256"] == measured, "measured program")
    sources, changed = build["source_sha256"], release["changed_source_sha256"]
    require(changed and all(digest(value) and name in sources and sources[name] != value
                            for name, value in changed.items()), "changed inputs")
    require(all(positive(release[name]) for name in ("app_tests", "peak_kib", "steps", "cached_steps"))
            and release["cached_steps"] < release["steps"], "release build")
    replays = release["replay_sha256"]
    for name, value in replays.items():
        paths = (REALM / f"results/{name}.json", *REALM.glob(f"*/results/{name}.json"))
        require(any(sha256(path.read_bytes()).hexdigest() == value for path in paths if path.exists()),
                f"release {name}")
    # The same private saves must end as they did in the Token shop release.
    shop = read("release", REALM / "tokens/results")
    for name in ("inventories", "protected_after"):
        exact(release[name], shop[name], name)
    for figure in (f"{release['wall_s']:,.2f} seconds", f"{release['peak_kib']:,} KiB",
                   f"{release['cached_steps']} of its {release['steps']} steps",
                   f"{release['app_tests']} application tests", f"{len(replays)} campaign comparisons",
                   *(f"`{name}`" for name in changed), release["measured_revision"]):
        require(figure in report, f"release report lacks {figure}")
