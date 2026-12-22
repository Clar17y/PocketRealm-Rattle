"""Recompute the published ratios of medians from the paired samples."""
import json
from pathlib import Path
from statistics import median, quantiles

ENGINES = ("node", "rattle")


def validate(pairs, count):
    if len(pairs) != count:
        raise ValueError(f"Expected {count} pairs, found {len(pairs)}")
    for pair in pairs:
        if set(pair) != set(ENGINES) or not all(type(v) is int and v > 0 for v in pair.values()):
            raise ValueError(f"Invalid sample {pair}")


def describe(label, pairs, divisor=1_000_000, digits=3):
    medians = []
    cells = []
    for engine in ENGINES:
        values = [p[engine] / divisor for p in pairs]
        q1, _, q3 = quantiles(values, method="inclusive")
        m = median(values)
        medians.append(m)
        cells.append(f"{m:.{digits}f} ({q1:.{digits}f} to {q3:.{digits}f})")
    ratio = medians[0] / medians[1]
    print(f"{label:<23} {cells[0]:<29} {cells[1]:<29} {ratio:.2f}x")
    return ratio


def main():
    data = json.loads(Path(__file__).with_name("samples.json").read_text(encoding="utf-8"))
    if data["rows_per_batch"] != 1_000_000 or data["warmups_per_block"] != 20:
        raise ValueError("Unexpected batch size or warm-up count")
    print("Medians (middle 50%), one million spends per batch")
    print(f"{'Measurement':<23} {'Node':<29} {'Rattle':<29} Node / Rattle")
    wins = 0
    for grid in ("ordered", "shuffled"):
        blocks = data[grid]["warm_blocks_ns"]
        if len(blocks) != 4:
            raise ValueError(f"Expected four process pairs for {grid}")
        for block in blocks:
            validate(block, 20)
        pairs = [p for block in blocks for p in block]
        wins += sum(p["rattle"] < p["node"] for p in pairs)
        describe(f"Warm {grid} (ms)", pairs)

    fresh = data["ordered"]["fresh"]
    for field, label in (
        ("startup_ns", "Startup"),
        ("parse_ns", "Read and parse"),
        ("first_ns", "First computation"),
        ("end_to_end_ns", "End to end"),
    ):
        pairs = [{e: row[e][field] for e in ENGINES} for row in fresh]
        validate(pairs, 12)
        describe(f"{label} (ms)", pairs)
    peaks = data["memory_followup"]["fresh_peak_kib"]
    validate(peaks, 12)
    ratio = describe("Peak RSS (MiB)", peaks, divisor=1024, digits=2)
    print(f"Rattle finished first in {wins}/160 warm comparisons.")
    print(f"Median peak RSS reduction for Rattle was {1 - 1 / ratio:.1%}.")


if __name__ == "__main__":
    main()
