"""Format a four-worker comparison once for both writing and checking a report."""
from statistics import median, quantiles


def timing_rows(data, labels):
    warm, fresh = [], []
    for key, label in labels.items():
        row = [label]
        for order in ("ordered", "shuffled"):
            series = [batch[key] / 1e6 for batch in data[order]["warm_ns"]]
            q1, mid, q3 = quantiles(series, n=4, method="inclusive")
            row.append(f"{mid:.3f} ({q1:.3f}–{q3:.3f})")
        warm.append("| " + " | ".join(row) + " |")
    for order in ("ordered", "shuffled"):
        for key, label in labels.items():
            columns = zip(*(trial[key] for trial in data[order]["fresh"]), strict=True)
            startup, parse, first, total, peak = map(median, columns)
            row = [order, label, *(f"{v/1e6:.3f}" for v in (startup, parse, first, total)), f"{peak/1024:.2f}"]
            fresh.append("| " + " | ".join(row) + " |")
    return warm, fresh


def verify_tables(data, labels, text):
    lines = text.splitlines()
    for table in timing_rows(data, labels):
        for row in table:
            if lines.count(row) != 1:
                raise ValueError(f"Missing or inconsistent timing row: {row}")
