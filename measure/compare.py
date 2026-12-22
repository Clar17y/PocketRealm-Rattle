"""Matched single-CPU spend benchmark. Run in Linux via scripts/benchmark.sh."""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import random
import shutil
import statistics
import subprocess
import tempfile
import time

ROWS = 1_000_000
SEED = 20261222
CHECKSUM = 24_412_964_096
ENGINES = ("node", "rattle")
WARMUPS, ROUNDS, BLOCKS, COLD = 20, 20, 4, 12
ROOT = Path(__file__).resolve().parent.parent
INPUT = "601009250ed8b55e37078a22f29bac709516105262f390ee22b50f0beb8d763b"
ANSWER = "4124c077644a0646a4819cd081a74a504bc858674dfc0e24892a13fbca02e539"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def process_peak_kib(pid):
    # Read the worker's own address-space peak after exec, not the launcher's
    # pre-exec footprint that Linux can include in wait4's ru_maxrss.
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmHWM:"):
            _, value, unit = line.split()
            if unit == "kB" and int(value) > 0:
                return int(value)
    raise RuntimeError(f"Missing worker high-water mark for PID {pid}")


def shuffled(src, dst, inputs="spend.in", answers="spend.expected"):
    """Permute intact (input, expected) pairs and renumber IDs for both engines."""
    dst.mkdir()
    with (src / inputs).open("rb") as f, (src / answers).open("rb") as g:
        pairs = [(row.split(b"\t", 1)[1], answer.split(b"\t", 1)[1])
                 for row, answer in zip(f, g, strict=True)]
    if len(pairs) != ROWS:
        raise ValueError("Invalid grid size")
    random.Random(SEED).shuffle(pairs)
    with (dst / inputs).open("wb") as f, (dst / answers).open("wb") as g:
        for i, (row, answer) in enumerate(pairs, 1):
            prefix = str(i).encode() + b"\t"
            f.write(prefix + row)
            g.write(prefix + answer)


class Worker:
    def __init__(self, engine, command, folder, *, output=None, checksum=CHECKSUM):
        self.engine, self.command, self.folder = engine, command, folder
        self.output = folder / (output or f"spend.{engine}.tsv")
        self.checksum = checksum

    def __enter__(self):
        self.start = time.perf_counter_ns()
        self.p = subprocess.Popen(self.command, cwd=self.folder, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, bufsize=0)
        return self

    def __exit__(self, *exc):
        if self.p.returncode is None:
            self.p.kill()
            self.p.wait()
        self.p.stdin.close()
        self.p.stdout.close()

    def receive(self, header, count=0):
        parts = self.p.stdout.readline().split()
        if len(parts) != count + 1 or parts[0].decode() != header:
            raise RuntimeError(f"{self.engine}: expected {header}, got {parts}")
        return [int(item) for item in parts[1:]]

    def ready(self):
        self.receive("START")
        self.startup_ns = time.perf_counter_ns() - self.start
        self.parse_ns, = self.receive("READY", 1)

    def run(self):
        self.p.stdin.write(b"RUN\n")
        ns, check = self.receive("RESULT", 2)
        if ns <= 0 or check != self.checksum:
            raise RuntimeError(f"{self.engine}: unexpected time {ns} or checksum {check}")
        return ns

    def finish(self, expected):
        self.p.stdin.write(b"DUMP\n")
        self.receive("DUMPED")
        self.peak_kib = process_peak_kib(self.p.pid) if platform.system() == "Linux" else None
        self.p.stdin.write(b"QUIT\n")
        self.p.stdin.close()
        self.p.wait()
        self.wall_ns = time.perf_counter_ns() - self.start
        if self.p.returncode != 0 or digest(self.output) != expected:
            raise RuntimeError(f"{self.engine}: process failed or output mismatch at {self.output}")


def summary(values):
    q1, _, q3 = statistics.quantiles(values, n=4, method="inclusive")
    return dict(n=len(values), median=statistics.median(values), q1=q1, q3=q3,
                minimum=min(values), maximum=max(values))


def order(i):
    return ENGINES if i % 2 == 0 else ENGINES[::-1]


def measure(commands, folder, cold):
    expected = digest(folder / "spend.expected")
    batches, launches, peaks = [], [], []
    for block in range(BLOCKS):
        with ExitStack() as stack:
            procs = {e: stack.enter_context(Worker(e, commands[e], folder)) for e in order(block)}
            for p in procs.values():
                p.ready()
            for i in range(-WARMUPS, ROUNDS):
                pair = {e: procs[e].run() for e in order(i + block)}
                if i >= 0:
                    batches.append(pair)
            for p in procs.values():
                p.finish(expected)
            peaks.append({e: procs[e].peak_kib for e in ENGINES})
        print(folder.name, "warm block", block + 1, "matched", flush=True)

    if cold:
        # One unmeasured launch per engine after warming the filesystem cache.
        for i in range(-1, COLD):
            pair = {}
            for e in order(i):
                with Worker(e, commands[e], folder) as p:
                    p.ready()
                    first = p.run()
                    p.finish(expected)
                    pair[e] = dict(startup_ns=p.startup_ns, parse_ns=p.parse_ns, first_ns=first,
                                   end_to_end_ns=p.wall_ns, rss_kib=p.peak_kib)
            if i >= 0:
                launches.append(pair)

    stats = {e: {"compute_ns": summary([v[e] for v in batches]),
                 "warm_peak_kib": summary([v[e] for v in peaks])} for e in ENGINES}
    if launches:
        for e in ENGINES:
            for field in launches[0][e]:
                stats[e][field] = summary([v[e][field] for v in launches])
    stats["paired_node_over_rattle"] = summary([v["node"] / v["rattle"] for v in batches])
    print(folder.name, json.dumps(stats), flush=True)
    return dict(input_sha256=digest(folder / "spend.in"), output_sha256=expected,
                summary=stats, warm_batches_ns=batches, warm_peak_kib=peaks, fresh=launches)


def table(report):
    lines = [
        "# PocketRealm spendTurns benchmark", "",
        f"One million rows per batch on Linux CPU {report['cpu']}. "
        f"Node {report['node']} runs the original TypeScript. Rattle uses a verified O3 build.",
        "", "Each cell gives the median and the middle 50% of measurements.", "",
        "| Measurement | TypeScript | Rattle |", "|---|---:|---:|",
    ]
    for grid, field, label in [
        ("ordered", "compute_ns", "Warm computation, original order"),
        ("shuffled", "compute_ns", "Warm computation, shuffled"),
        ("ordered", "startup_ns", "Process and module startup"),
        ("ordered", "parse_ns", "Read and parse"),
        ("ordered", "end_to_end_ns", "Fresh process through TSV output"),
        ("ordered", "rss_kib", "Fresh process peak RSS through output"),
    ]:
        scale, unit = (1024, "MiB") if field == "rss_kib" else (1e6, "ms")
        row = [label + " (" + unit + ")"]
        for e in ENGINES:
            stat = report[grid]["summary"][e][field]
            row.append(f"{stat['median']/scale:.3f} ({stat['q1']/scale:.3f} to {stat['q3']/scale:.3f})")
        lines.append("| " + " | ".join(row) + " |")
    lines.extend([
        "", f"Warm measurements use {BLOCKS} fresh process pairs per order. Each process runs "
        f"{WARMUPS} warm-ups and {ROUNDS} timed passes. The two engines alternate on the same CPU. "
        f"The shuffle uses seed {SEED}. The {COLD} fresh-process measurements use the original "
        "order and a warm filesystem cache. Startup includes native TypeScript loading in Node. "
        "Peak RSS comes from each live worker's VmHWM after output, before shutdown.", "",
        "Every pass was checked by checksum, and each process produced a matching full output. "
        "The timed loop includes reading both in-memory arrays and storing the result. "
        "File parsing, output, the checksum and process startup are excluded from warm computation.", "",
        "End-to-end results also reflect different parsers, formatting and runtime startup. "
        "The grid has 3,987 distinct pairs. No database, service or regeneration runs here.",
        "",
    ])
    return "\n".join(lines)


def main():
    if platform.system() != "Linux":
        raise RuntimeError("Linux is required for CPU affinity and the worker RSS probe")
    node = shutil.which("node")
    if not node or subprocess.check_output([node, "--version"], text=True).strip() != "v24.24.0":
        raise RuntimeError("Use Node v24.24.0 to reproduce this run")
    commands = {"rattle": [ROOT / "bazel-bin/bench/bench"],
                "node": [Path(node).resolve(), ROOT / "measure/typescript.mjs", "../game/"]}
    original = ROOT / "ordered"
    if digest(original / "spend.in") != INPUT or digest(original / "spend.expected") != ANSWER:
        raise ValueError("Wrong input or expected file")
    with tempfile.TemporaryDirectory(dir=original) as tmp:
        other = Path(tmp) / "shuffled"
        shuffled(original, other)
        if digest(other / "spend.expected") != "40c63a61fba583fc33f1eeb0626c53cc273daca1d975fbf464178f2785d8af8a":
            raise ValueError("Unexpected shuffled reference output")
        run_benchmark(commands, original, other)


def run_benchmark(commands, original, other):
    cpu = sorted(os.sched_getaffinity(0))[-1]
    os.sched_setaffinity(0, {cpu})
    if os.sched_getaffinity(0) != {cpu}:
        raise RuntimeError("Could not pin to one Linux CPU")
    report = dict(memory_source="VmHWM after DUMPED, before QUIT",
                  node=subprocess.check_output([commands["node"][0], "--version"], text=True).strip(),
                  kernel=platform.release(), cpu=cpu, rows=ROWS, checksum=CHECKSUM,
                  seed=SEED, blocks=BLOCKS, warmups_per_block=WARMUPS, rounds_per_block=ROUNDS,
                  rattle_binary=digest(commands["rattle"][0]), node_binary=digest(commands["node"][0]))
    print("Benchmark environment", json.dumps(report), flush=True)
    for folder in (original, other):
        report[folder.name] = measure(commands, folder, cold=(folder == original))
        (ROOT / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    summary_text = table(report)
    (ROOT / "results.md").write_text(summary_text)
    print(summary_text, flush=True)
    print("PASS - both orders, all checksums and full output files match.", flush=True)


if __name__ == "__main__":
    main()
