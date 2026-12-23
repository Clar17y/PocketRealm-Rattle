"""Generate a fixed snapshot of the matched numeric comparisons."""
from statistics import median

ORDERS = ("ordered","shuffled")
FIELDS = ["startup_ns","parse_ns","first_ns","wall_ns","peak_kib"]


def participants(area):
    # In inventory both native controls and numeric Node stop at the first sufficient stack.
    if area=="inventory":
        return "early","node"
    return "rattle","numeric"


def values(trial,order,engine,field=None):
    group = trial[order]
    if field is None:
        return [run[engine] for run in group["warm_ns"]]
    if trial["fresh_columns"]!=FIELDS:
        raise ValueError("Unsupported fresh sample layout")
    column = FIELDS.index(field)
    return [run[engine][column] for run in group["fresh"]]


def mid(trial,order,engine,field=None):
    return median(values(trial,order,engine,field))


def pair(trial,engine,field=None):
    return [mid(trial,o,engine,field) for o in ORDERS]


def fmt(nums,divisor=1,precision=3):
    return " / ".join(f"{n/divisor:.{precision}f}" for n in nums)


def ratio(other,base):
    return [x/y for x,y in zip(other,base,strict=True)]


def consistent(trial,order,left,right):
    """Require the same strict ordering in every process group's medians."""
    a,b = (values(trial,order,k) for k in (left,right))
    width = trial["rounds"]
    if len(a)!=trial["blocks"]*width or not width or not a or len(b)!=len(a):
        raise ValueError("Invalid block count")
    return all(median(a[i:i+width]) < median(b[i:i+width]) for i in range(0,len(a),width))


def native_pair(area,trial):
    rattle,_ = participants(area)
    return ratio(pair(trial,"rust"),pair(trial,rattle))


def list_names(names):
    return ", ".join(names[:-1])+" and "+names[-1] if len(names)>1 else "".join(names)


def summarize(trials):
    lines,environment,agents,stages = [],[],[],[]
    rattle_faster = rust_faster = close = fresh_faster = peak_lower = 0
    decisive = {"Rattle":0,"Rust":0}
    changes,repeat_changes = [],[]
    numeric_ratios, native_ratios = [],[]
    for area,(title,files,build) in trials.items():
        first = next(iter(files.values()))
        rattle,node = participants(area)
        ref = f"[{title}](../{area}/results/REPORT.md)"
        timings = pair(first,rattle)
        numbers = ratio(pair(first,node),timings)
        native = native_pair(area,first)
        numeric_ratios.extend(numbers)
        native_ratios.extend(native)
        if (native[0]-1)*(native[1]-1)<0:
            changes.append(title)
        for order in ORDERS:
            decisive["Rattle"] += consistent(first,order,rattle,"rust")
            decisive["Rust"] += consistent(first,order,"rust",rattle)
        rattle_faster += sum(r>1 for r in native)
        rust_faster += sum(r<1 for r in native)
        close += sum(1/1.05<=r<=1.05 for r in native)
        lines.append(f"| {ref} | {first['rows']:,} | {fmt(timings,1e6)} | {fmt(numbers)} | {fmt(native)} |")
        walls = pair(first,rattle,"wall_ns")
        peaks = pair(first,rattle,"peak_kib")
        wall_ratios = ratio(pair(first,"rust","wall_ns"),walls)
        peak_ratios = ratio(pair(first,"rust","peak_kib"),peaks)
        fresh_faster += sum(r>1 for r in wall_ratios)
        peak_lower += sum(r>1 for r in peak_ratios)
        environment.append(f"| {ref} | {fmt(walls,1e6,2)} | {fmt(wall_ratios)} | {fmt(peaks,1024,2)} | {fmt(peak_ratios)} |")
        for kind in ("repeat","replication"):
            if kind in files:
                other = files[kind]
                for order,first_ratio in zip(ORDERS,native,strict=True):
                    new = mid(other,order,"rust")/mid(other,order,rattle)
                    if (first_ratio-1)*(new-1)<0:
                        repeat_changes.append(f"{title} ({order})")
        if "worker_wall_s" in build:
            agents.append(build["worker_wall_s"])
        if all(key in build for key in ("library_s","tests_s","link_s")):
            stages.append((build["library_s"],build["tests_s"],build["link_s"]))
    n = len(native_ratios)
    if not n or not stages or not agents:
        raise ValueError("Missing comparisons or engineering evidence")
    comparisons = len(trials)
    repeats = sum(any(t in files for t in ("repeat","replication")) for _,files,_ in trials.values())
    library,tests,link = map(median,zip(*stages,strict=True))
    faster_than_node = sum(r>1 for r in numeric_ratios)
    return "\n".join([
        "# Matched numerical measurements", "",
        f"Each of the {comparisons} workloads appears once. Paired cells show **original / shuffled** order. "
        "Times are medians per batch. Rows have different units across studies. "
        "A ratio above one means Rattle used less time or memory. A value of 0.70 means the other worker "
        "used 70% of Rattle’s time or memory. Counts use unrounded measurements.", "",
        "## Warm computation", "",
        f"* Rattle finished faster than numeric Node in **{faster_than_node} of {n}** workload and order combinations. "
        f"Ratios ranged from {min(numeric_ratios):.3f} to {max(numeric_ratios):.3f}.",
        f"* Against Rust, **Rattle was faster in {rattle_faster}** and **Rust in {rust_faster}**. "
        f"The larger median was within 5% of the smaller one in {close} cases.",
        f"* In {decisive['Rattle']} cases Rattle was faster in every process group. Rust was faster in every group "
        f"in {decisive['Rust']}. The other {n-sum(decisive.values())} cases included a tie or a change of leader across groups.",
        f"* The primary series had different native leaders across input orders in {len(changes)} studies."
        + (" These were "+list_names(changes)+"." if changes else ""),
        f"* We have a second series for {repeats} studies. The native leader changed between series in "
        f"{len(repeat_changes)} of {2*repeats} comparisons"
        + (", covering "+list_names(repeat_changes) if repeat_changes else "")+".", "",
        "| Study | Rows | Rattle ms | Numeric Node / Rattle | Rust / Rattle |",
        "|---|---:|---:|---:|---:|", *lines, "",
        "## Fresh process through output", "",
        f"Rattle had lower total time than Rust in **{fresh_faster} of {n}** cases and lower median worker "
        f"peak memory in **{peak_lower} of {n}**. Both native programs were already compiled. "
        "Starting the worker, parsing, buffer setup, first calculation, formatting, output and shutdown all contribute. "
        "Worker peak is Linux VmHWM. These measurements cannot predict API response times.", "",
        "| Study | Rattle ms | Rust / Rattle time | Rattle MiB | Rust / Rattle peak |",
        "|---|---:|---:|---:|---:|", *environment, "",
        "## Recorded engineering time", "",
        f"Across the {len(stages)} main studies that record all three commands in the same format, the median library "
        f"command took {library:.2f} seconds, tests {tests:.2f} seconds and optimized link {link:.2f} seconds. "
        "These are separate command durations with cached dependencies. They exclude earlier attempts and setup.", "",
        f"Across {len(agents)} main studies recording the initial worker duration, the median was "
        f"{median(agents):.1f} seconds, from {min(agents):.1f} to {max(agents):.1f}. "
        "It includes waiting and tool calls. Other generation tasks, setup, design, repairs, reviews and reporting "
        "have separate or missing timings. No cost per feature or labor saving follows from these records.", "",
        "See the [study design and interpretation](README.md) and [pinned series](series.json).", "",
    ])
