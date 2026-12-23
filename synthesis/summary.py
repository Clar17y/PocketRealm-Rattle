"""Compare one declared run per study, treating the two input orders separately."""
from collections import Counter
from statistics import median

from evidence.comparison import ORDERS, consistent, fmt, mid, pair, ratio

URL = "https://github.com/Clar17y/PocketRealm-Rattle"
# In these studies "native" identifies the earlier step-based Rattle worker.
# Assignment's expanded controls have no step-based worker, so use its common
# site inputs only for that separate comparison.
STEPS = {"traversal": "timing", "healing": "numeric", "assignment": "numeric",
         "rooms": "numeric", "battle": "numeric", "bossround": "numeric"}


def link(entry, area, file, text):
    return f"[{text}]({URL}/blob/{entry['commit']}/{area}/{file})"


def selected(series, trials):
    return {k: trials[k][v["primary"]] for k, v in series.items() if v["primary"] is not None}


def outcomes(runs, opponent, field=None):
    result = Counter()
    for data in runs.values():
        for order in ORDERS:
            current = mid(data, order, "rattle", field)
            other = mid(data, order, opponent, field)
            key = "tie" if current == other else "rattle" if current < other else opponent
            result[key] += 1
            if field is None:
                if consistent(data, order, "rattle", opponent):
                    result["all_rattle"] += 1
                if consistent(data, order, opponent, "rattle"):
                    result["all_other"] += 1
    return result


def direct(runs):
    return {k: d for k, d in runs.items() if "numeric" in d["binary_sha256"]}


def relative(trial, other):
    return ratio(pair(trial, other), pair(trial, "rattle"))


def step_results(trials):
    for area, key in STEPS.items():
        if area not in trials:
            continue
        data = trials[area][key]
        for order in ORDERS:
            rows = data[order]["warm_ns"]
            earlier = median(r["native"] for r in rows)
            full = median(r["rattle"] for r in rows)
            wins = sum(r["rattle"] < r["native"] for r in rows)
            yield area, key, order, earlier, full, wins, len(rows)


def summary_rows(compared):
    metrics = (("Warm computation", None), ("Fresh total", "wall_ns"), ("Peak memory", "peak_kib"))
    for opponent, title in (("numeric", "Numeric Node"), ("rust", "Rust")):
        for label, field in metrics:
            counts = outcomes(compared, opponent, field)
            durable = "—" if field else f"{counts['all_rattle']} / {counts['all_other']}"
            yield (f"| {label} | {title} | {counts['rattle']} | {counts[opponent]} | "
                   f"{counts['tie']} | {durable} |")


def build_rows(series, trials):
    for area, entry in series.items():
        if entry["primary"] is None:
            continue
        build = trials[area]["build"]
        title = link(entry, area, "results/build.json", entry["title"])
        durations = [build[key] for key in ("library_s", "tests_s", "link_s")]
        commands = " | ".join(f"{t:.2f}" for t in durations)
        peak = build["link_peak_kib"] / 1024
        # Boss and raid list both assignments. Wheel validation records
        # the numeric token library separately from its outer validator.
        worker = build["worker_wall_s"]
        if isinstance(worker, list):
            worker = sum(worker)
        if area == "bets":
            worker += build["token_worker_wall_s"]
        yield f"| {title} | {commands} | {peak:,.1f} | {worker:,.0f} |"


def render(series, trials):
    runs = selected(series, trials)
    compared = direct(runs)
    total = len(compared) * len(ORDERS)
    lines = [
        "# Results and study links", "",
        "Read the [assessment](README.md) for the scope of these comparisons and the "
        "[first collection](../evidence/README.md) for the original 28 workloads.", "",
        "## Outcomes with all three numeric workers", "",
        f"Each of the {len(compared)} studies contributes one comparison in each input order, "
        f"giving {total} comparisons per metric. Each column counts lower medians. "
        "For warm time the last column counts comparisons where the same worker had a lower "
        "median in every one of eight process groups, Rattle first and the other worker second.", "",
        "| Metric | Other worker | Rattle lower | Other lower | Ties | All groups |",
        "|---|---|---:|---:|---:|---:|", *summary_rows(compared), "",
        "## Warm computation", "",
        "Each pair gives original order first and shuffled order second. Times are milliseconds per "
        "batch. Ratios divide a worker’s median by Rattle’s. Values above one favor Rattle. "
        "Use the ratios within a row because batch sizes and work per request differ.", "",
        "| Evidence | Cases | Numeric Node ms | Rust ms | Rattle ms | Node / Rattle | Rust / Rattle |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for area, data in compared.items():
        entry = series[area]
        title = link(entry, area, "results/REPORT.md", entry["title"])
        times = [fmt(pair(data, key), 1e6) for key in ("numeric", "rust", "rattle")]
        ratios = [fmt(relative(data, key), precision=2) for key in ("numeric", "rust")]
        lines.append(f"| {title} | {data['rows']:,} | " + " | ".join(times + ratios) + " |")
    lines += ["", "## Fresh processes", "",
              "Each cell shows original / shuffled medians from twelve fresh workers. Elapsed time "
              "includes startup, input, computation, output, memory sampling and shutdown. "
              "Peak is the worker’s own Linux VmHWM before exit. Ten numeric Node workers also "
              "import the original game modules at startup. Only expedition rooms, monster rotations, "
              "the duel loop and group raid rounds avoid these imports. Elapsed times include that "
              "loading cost. Its effect on peak memory was not measured separately.", "",
              "| Study | Node ms | Rust ms | Rattle ms | Node MiB | Rust MiB | Rattle MiB |",
              "|---|---:|---:|---:|---:|---:|---:|"]
    for area, data in compared.items():
        cells = [fmt(pair(data, key, field), divisor, 2) for field, divisor in
                 (("wall_ns", 1e6), ("peak_kib", 1024)) for key in ("numeric", "rust", "rattle")]
        lines.append(f"| {series[area]['title']} | " + " | ".join(cells) + " |")
    lines += ["", "## Earlier verified steps and complete transitions", "",
              "Both Rattle workers ran in the same process groups on identical input and expected "
              "output files. The last column counts individual passes with lower time for the full version. "
              "A percentage above zero means it took longer. The implementations may use different "
              "algorithms, temporary storage and internal representations.", "",
              "| Sample | Order | Earlier ms | Full ms | Change | Full faster |",
              "|---|---|---:|---:|---:|---:|"]
    for area, key, order, earlier, full, wins, count in step_results(trials):
        entry = series[area]
        title = link(entry, area, f"results/{key}.json", entry["title"])
        lines.append(f"| {title} | {order} | {earlier/1e6:.3f} | {full/1e6:.3f} | "
                     f"{(full/earlier-1)*100:+.1f}% | {wins}/{count} |")
    lines += ["", "## Engineering record", "",
              "Elapsed seconds for the recorded library build, native tests and checked O3 link. "
              "Peak is the link command’s resident memory. The final column gives the time recorded for "
              "the library implementation task, summing when split across assignments. Wheel validation "
              "includes both the token library and the outer validator. Times include waits and omit "
              "separate specifications, fixtures, adapters, alternative algorithms, follow-up proofs, review and "
              "integration. Retries, caches and prior dependencies differ. Do not add the columns together.", "",
              "| Build record | Library s | Tests s | Link s | Peak MiB | Implementation task s |",
              "|---|---:|---:|---:|---:|---:|", *build_rows(series, trials)]
    lines += ["", "## Study links", "",
              "Each link opens a specific historical revision. The first data link selects the main "
              "comparison, except for transport, whose calls are measured separately. Additional "
              "series support replication, algorithm comparisons and sensitivity tests.", "",
              "| PR | Study | Scope | Evidence | Main data | Additional data |",
              "|---|---|---|---|---|---|"]
    for area, entry in reversed(series.items()):
        pr = entry["pr"]
        main = entry["primary"]
        datasets = {key: link(entry, area, f"results/{key}.json", key)
                    for key in trials[area] if key == main or key in entry["additional"]}
        cells = [f"[#{pr}]({URL}/pull/{pr})", entry["title"], link(entry,area,"README.md","Scope"),
                 link(entry,area,"results/REPORT.md","Report"), datasets[main] if main else "—",
                 ", ".join(datasets[key] for key in entry["additional"]) or "—"]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
