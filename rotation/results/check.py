"""Audit conversion counts, projected outputs and the separate name-length experiment."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "measure"))
sys.path.insert(0, str(HERE))
from chart import chart
from check_kernel import LABELS, audit
from check_series import report, validate

GRIDS = {
    "ordered": ("e62ab19994af967f1e52bc3755281dfb315c310a892ea6bdf3635caae2c64c77",
                "8d613862bd746fffe4544ac46144cfb0b0edbda6fa49935765f782bf85323522"),
    "shuffled": ("04eeff5152a06b77489d2a705a60572caddd29b4f83f803bfd8a1cf9cdffeea7",
                 "f8c784462e0e66f425a26da9775f5e35d555ebd41f2b20c8c22a2581c0000f3b"),
}
SHORT = {
    "1": "ad5dde786f4c745230207b9b97f2e996cb8b591b07fefe352c31f853cce871d4",
    "16": "87f461b3b117d0279dfe8fd41c763908dc00fa3be0a539ef895080073b7be1fd",
    "64": "f0d4a0f710ca87a7293d152c64957339883716437bb999d515b3791ed4f69f83",
    "256": GRIDS["ordered"][0],
}
EXTRA = {"measure/combat.mjs", "threat/game.mjs", "rotation/proofs/Invariants.antt",
         "templates/proofs/Invariants.antt"}
for crate in ("templates", "damage"):
    EXTRA.update(crate + "/" + f for f in ("BUILD.bazel", "src/lib.rt", "specs/Lib.antt", "proofs/Lib.antt"))

COUNTS = {
    "sources": "Source spells", "slots": "Game slots", "normal": "Normal attacks",
    "selected": "Spell slots", "changedSource": "Different definition source",
    "unusedWinner": "Definition from an unselected spell",
    "zeroRoundWinner": "Definition from round zero",
    "crossList": "Base slot using an extra definition",
    "refusedChanges": "Different source on a short-buffer request",
    "places": "Slots written to fitting buffers", "tooSmall": "Short buffers",
    "empty": "Empty lists", "unavailable": "Nonempty lists with no positive round",
}


def coverage(ref, model):
    if any(ref[k] != model[k] for k in ("rows", "names", *COUNTS)):
        raise ValueError("Game and independent dictionary counts disagree")
    if (ref["names"] != 2182 or ref["selected"] + ref["normal"] != ref["slots"]
            or ref["resolutions"] != (ref["rows"] - ref["unavailable"]) * 4
            or not 0 <= ref["zeroRoundWinner"] <= ref["unusedWinner"] <= ref["changedSource"] <= ref["selected"]):
        raise ValueError("Inconsistent slot or identifier counts")
    example = ref["examples"]["unused"]
    if (example["slots"] != [0, 1, 1, 3] or example["split"] != 1
            or [(r, key) for r, key, *_ in example["entries"]] != [(1,"Ice-Arc"), (1,"Ice Arc"), (0,"Ice_Arc")]
            or example["aliases"] != [1, 3, 1, 0, 0, 0, 1, 17, 1, 0, 0, 0, 0, 0, 1, 0, 0] * 3):
        raise ValueError("Round-zero example changed")
    return [f"| {label} | {ref[k]:,} |" for k, label in COUNTS.items()]


def lengths(primary, data, verify):
    if (any(data[k] != primary[k] for k in ("cpu", "checksum", "blocks", "warmups", "rounds"))
            or data["expected_sha256"] != GRIDS["ordered"][1] or data["input_sha256"] != SHORT):
        raise ValueError("Different length probe inputs or settings")
    if verify and sha256((HERE.parent / "lengths.py").read_bytes()).hexdigest() != data["driver_sha256"]:
        raise ValueError("Different probe script")
    engines = ("rattle", "numeric", "rust")
    if (data["binary_sha256"] != {e: primary["binary_sha256"][e] for e in engines}
            or set(data["warm_ns"]) != set(engines)):
        raise ValueError("Different length probe workers")
    rows = []
    for engine in engines:
        samples = data["warm_ns"][engine]
        if len(samples) != 128:
            raise ValueError("Incomplete length experiment")
        for i in range(0, 128, 16):
            validate(samples[i:i+16], tuple(SHORT), 16)
        times = [median(s[k] for s in samples) for k in SHORT]
        values = " | ".join(f"{x / 1e6:.3f}" for x in times)
        change = 100 * (times[0] / times[-1] - 1)
        wins = sum(s["1"] < s["256"] for s in samples)
        rows.append(f"| {LABELS[engine]} | {values} | {change:+.1f}% | {wins}/128 |")
    return rows


def check(folder, verify):
    data = audit(HERE, folder, GRIDS, EXTRA, 8192, 94585577480179, coverage, verify)
    probe = json.loads((folder / "lengths.json").read_bytes())
    rows = lengths(data, probe, verify)
    if folder.resolve() == HERE:
        if (HERE / "names.svg").read_bytes() != chart(probe).encode():
            raise ValueError("Name-length figure differs from measurements")
        lines = (HERE / "REPORT.md").read_text(encoding="utf-8").splitlines()
        for row in rows:
            if lines.count(row) != 1:
                raise ValueError(f"Expected one probe result {row}")
    report(data, tuple(LABELS))
    print(*rows, sep="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", nargs="?", type=Path, default=HERE)
    parser.add_argument("--verify-sources", action="store_true")
    args = parser.parse_args()
    check(args.directory, args.verify_sources)
    print("PASS both grids, coverage and name-length probes")
