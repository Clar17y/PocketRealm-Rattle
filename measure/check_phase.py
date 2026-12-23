"""Audit the shared programs and report rows of two matched phase panels."""
import json
from pathlib import Path
from statistics import median

from check_series import check, report
from phase_benchmark import sources
from tables import timing_rows

ROOT = Path(__file__).resolve().parents[1]


def read(folder, key):
    return json.loads((folder / f"{key}.json").read_bytes())


def rows_for(panel, data, labels):
    warm, fresh = timing_rows(data, labels)
    comparisons = []
    node = next(iter(labels))
    for order in ("ordered", "shuffled"):
        samples = data[order]["warm_ns"]
        times = {engine: median(s[engine] for s in samples) for engine in labels}
        change = 100 * (times["rattle"] / times["native"] - 1)
        wins = sum(s["rattle"] < s["native"] for s in samples)
        comparisons.append(f"| {order} | {times[node]/times['rattle']:.2f}× | {change:+.1f}% | {wins}/128 |")
    return [[f"| {panel} " + row for row in table] for table in (warm, comparisons, fresh)]


def panels(folder, here, previous, current, grid, checksum, count, extra, names, verify):
    game, numeric = (read(folder, key) for key in ("timing", "numeric"))
    files = sources(previous, current, extra)
    check(game, ("game", *names), count, checksum, grid, files, verify_files=verify)
    check(numeric, ("numeric", *names), count, checksum, grid, files)
    for key in ("source_sha256", "cpu", "node", "rustc", "rust_flags", "rust_build_ns", "compiler_sha256"):
        if game[key] != numeric[key]:
            raise ValueError(f"Changed setting between panels for {key}")
    first, second = game["binary_sha256"], numeric["binary_sha256"]
    if first["game"] != second["numeric"] or any(first[k] != second[k] for k in names):
        raise ValueError("Different executable in second panel")
    tables = [[], [], []]
    for label, data, node in (("Game", game, {"game": "Game projection"}),
                              ("Numeric", numeric, {"numeric": "Numeric Node"})):
        for table, part in zip(tables, rows_for(label, data, {**node, **names}), strict=True):
            table.extend(part)
    if folder.resolve() == here:
        build = read(here, "build")
        old = read(ROOT / previous / "results", "timing")["binary_sha256"]
        if (build["kernel_sha256"] != game["source_sha256"][f"{current}/src/lib.rt"]
                or build["replay_sha256"] != game["source_sha256"][f"{current}/replay/src/main.rt"]
                or build["binary_sha256"] != first["rattle"]
                or old["rattle"] != first["native"] or old["rust"] != first["rust"]):
            raise ValueError("Different program from original link or earlier comparison")
        lines = (here / "REPORT.md").read_text(encoding="utf-8").splitlines()
        for table in tables:
            for row in table:
                if lines.count(row) != 1:
                    raise ValueError(f"Missing or duplicate row {row}")
    return game, numeric, tables


def show(game, numeric, tables):
    for panel in (game, numeric):
        report(panel, tuple(panel["binary_sha256"]))
    for row in tables[1]:
        print(row)
