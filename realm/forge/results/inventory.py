"""Read four real inventory pages after the Forge listing repair.

python3 -B realm/forge/results/inventory.py BINARY ASSETS
Run at the recorded release with the pinned original game available.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "realm/checks"))
from forge_restart import clock, fixture, ok, preserved, reference, request, resume, retirement


def check_listing(binary, assets):
    rows = []
    plan = list(retirement(reference(ROOT / "game")))
    for step in plan:
        with fixture(step.raw) as save, preserved(save), resume(binary, assets, save, clock(plan)) as port:
            html = ok(request(port, "/inventory"))
            grouped = re.findall(r"(\d+) × Rat Hide Gloves · <b>([A-Za-z]+)</b>", html)
            items = re.findall(r">([A-Za-z]+) Rat Hide Gloves #(\d+)</a>", html)
            total = sum(int(n) for n, _ in grouped) + len(items)
            rows.append(dict(grouped=grouped, items=items, displayed=total))
    wanted = [
        ([("4", "Common")], []),
        ([("2", "Common")], [("Uncommon", "41")]),
        ([], [("Uncommon", "1"), ("Uncommon", "41")]),
        ([], []),
    ]
    if [(r["grouped"], r["items"]) for r in rows] != wanted:
        raise ValueError(f"Wrong groups or item identities: {rows}")
    return dict(binary_sha256=sha256(binary.read_bytes()).hexdigest(), inventories=rows)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(check_listing(*(Path(x).resolve() for x in sys.argv[1:])), indent=2))
