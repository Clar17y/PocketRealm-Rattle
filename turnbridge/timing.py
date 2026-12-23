"""Validate turnbridge benchmark timing.json and print medians (fail closed)."""

import json
from statistics import median
import sys

SCHEMA_VERSION = 1
EXPECTED_NODE = "v24.24.0"
EXPECTED_RECEIPT_SHA256 = "eaf3c4395dd8d0f4e36ad15cf30f792b15103d54e151ba2215d6ee89fb425e0a"

MODES = ("original", "oneshot", "persistent")
PERMUTATIONS = (
    ("original", "oneshot", "persistent"),
    ("original", "persistent", "oneshot"),
    ("oneshot", "original", "persistent"),
    ("oneshot", "persistent", "original"),
    ("persistent", "original", "oneshot"),
    ("persistent", "oneshot", "original"),
)
EXPECTED_COUNTS = {
    "cases": 20,
    "responses": 26,
    "attempts": 21,
    "accepted": 11,
    "native_ops": [0, 29, 29, 16, 17, 0],
}

FRESH_WARMUPS = 5
FRESH_CYCLES = 2
FRESH_ROUNDS = FRESH_CYCLES * len(PERMUTATIONS)
WARM_WARMUPS_PER_CHILD = 5
WARM_SAMPLES_PER_CHILD = 2
WARM_BLOCKS = len(PERMUTATIONS)
WARM_SAMPLES_PER_MODE = WARM_BLOCKS * WARM_SAMPLES_PER_CHILD


class ValidationError(ValueError):
    """Raised when benchmark timing data is incomplete, malformed, or tampered."""


def _no_duplicate_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValidationError(f"Duplicate JSON key: {key!r}")
        obj[key] = value
    return obj


def loads_strict(text):
    return json.loads(text, object_pairs_hook=_no_duplicate_keys)


def _exact_int(value, label, *, min_value=0):
    if type(value) is not int or value < min_value:
        bound = "positive" if min_value == 1 else f">= {min_value}"
        raise ValidationError(f"{label} must be a {bound} integer")
    return value


def _hex64(value, label):
    if type(value) is not str or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValidationError(f"{label} must be a 64-char lowercase hex digest")
    return value


def _check_expected_counts(counts):
    if type(counts) is not dict or set(counts.keys()) != set(EXPECTED_COUNTS.keys()):
        raise ValidationError("expected_counts keys mismatch")
    for key in ("cases", "responses", "attempts", "accepted"):
        if _exact_int(counts[key], f"expected_counts.{key}", min_value=1) != EXPECTED_COUNTS[key]:
            raise ValidationError(f"expected_counts.{key} mismatch")
    ops = counts["native_ops"]
    if type(ops) is not list or len(ops) != 6:
        raise ValidationError("expected_counts.native_ops must be a 6-int list")
    for i, x in enumerate(ops):
        if _exact_int(x, f"expected_counts.native_ops[{i}]", min_value=0) != EXPECTED_COUNTS["native_ops"][i]:
            raise ValidationError(f"expected_counts.native_ops[{i}] mismatch")


def _check_schedule(schedule, index_key, expected_len, label):
    if type(schedule) is not list or len(schedule) != expected_len:
        raise ValidationError(f"{label}.schedule must have exactly {expected_len} entries")
    orders = []
    for idx, entry in enumerate(schedule):
        if type(entry) is not dict:
            raise ValidationError(f"{label}.schedule[{idx}] must be an object")
        if _exact_int(entry.get(index_key), f"{label}.schedule[{idx}].{index_key}", min_value=0) != idx:
            raise ValidationError(f"{label}.schedule[{idx}].{index_key} mismatch")
        expected_order = list(PERMUTATIONS[idx % len(PERMUTATIONS)])
        if entry.get("order") != expected_order:
            raise ValidationError(f"{label}.schedule[{idx}].order expected {expected_order}")
        orders.append(expected_order)
    return orders


def _check_run_common(run, expected_mode, label):
    if type(run) is not dict:
        raise ValidationError(f"{label} must be an object")
    if run.get("mode") != expected_mode:
        raise ValidationError(f"{label}.mode expected {expected_mode!r}, got {run.get('mode')!r}")
    if _hex64(run.get("receipt_sha256"), f"{label}.receipt_sha256") != EXPECTED_RECEIPT_SHA256:
        raise ValidationError(f"{label}.receipt_sha256 mismatch")
    for key in ("cases", "responses", "attempts", "accepted"):
        val = _exact_int(run.get(key), f"{label}.{key}", min_value=1)
        if val != EXPECTED_COUNTS[key]:
            raise ValidationError(f"{label}.{key} expected {EXPECTED_COUNTS[key]}, got {val}")
    if "native_counts" not in run:
        raise ValidationError(f"{label}.native_counts is required")
    native = run["native_counts"]
    if expected_mode == "original":
        if native is not None:
            raise ValidationError(f"{label}.native_counts must be null for original mode")
    else:
        if type(native) is not list or len(native) != 6:
            raise ValidationError(f"{label}.native_counts must be a 6-int list")
        for i, x in enumerate(native):
            if _exact_int(x, f"{label}.native_counts[{i}]", min_value=0) != EXPECTED_COUNTS["native_ops"][i]:
                raise ValidationError(f"{label}.native_counts expected {EXPECTED_COUNTS['native_ops']}, got {native}")
    _exact_int(run.get("node_vmhwm_kib"), f"{label}.node_vmhwm_kib", min_value=1)


def validate_and_summarize(data):
    if type(data) is not dict:
        raise ValidationError("Top-level JSON must be an object")
    if _exact_int(data.get("schema_version"), "schema_version", min_value=1) != SCHEMA_VERSION:
        raise ValidationError("Unsupported or missing schema_version")
    smoke = data.get("smoke")
    if type(smoke) is not bool:
        raise ValidationError("smoke must be a boolean")
    if smoke:
        raise ValidationError("Incomplete smoke run rejected for publication")

    node = data.get("node")
    if type(node) is not str or node != EXPECTED_NODE:
        raise ValidationError(f"node version must be {EXPECTED_NODE!r}")
    worker_sha = _hex64(data.get("worker_sha256"), "worker_sha256")
    receipt_sha = _hex64(data.get("receipt_sha256"), "receipt_sha256")
    if receipt_sha != EXPECTED_RECEIPT_SHA256:
        raise ValidationError("receipt_sha256 does not match reference")

    if data.get("modes") != list(MODES):
        raise ValidationError("modes mismatch")
    if data.get("permutations") != [list(p) for p in PERMUTATIONS]:
        raise ValidationError("permutations mismatch")
    _check_expected_counts(data.get("expected_counts"))

    fresh = data.get("fresh")
    warm = data.get("warm")
    if type(fresh) is not dict or type(warm) is not dict:
        raise ValidationError("fresh and warm sections must be objects")

    if _exact_int(fresh.get("warmups"), "fresh.warmups", min_value=1) != FRESH_WARMUPS:
        raise ValidationError(f"fresh.warmups must be {FRESH_WARMUPS}")
    fresh_samples_per_mode = _exact_int(fresh.get("samples_per_mode"), "fresh.samples_per_mode", min_value=1)
    if fresh_samples_per_mode != FRESH_ROUNDS:
        raise ValidationError(f"fresh.samples_per_mode must be {FRESH_ROUNDS}")
    fresh_orders = _check_schedule(fresh.get("schedule"), "round", FRESH_ROUNDS, "fresh")

    fresh_runs = fresh.get("runs")
    if type(fresh_runs) is not list or len(fresh_runs) != FRESH_ROUNDS * 3:
        raise ValidationError("fresh.runs length mismatch")

    fresh_ns = {m: [] for m in MODES}
    fresh_vm = {m: [] for m in MODES}
    idx = 0
    for r, order in enumerate(fresh_orders):
        for mode in order:
            label = f"fresh.runs[{idx}]"
            run = fresh_runs[idx]
            _check_run_common(run, mode, label)
            if _exact_int(run.get("round"), f"{label}.round", min_value=0) != r:
                raise ValidationError(f"{label}.round expected {r}")
            ns = _exact_int(run.get("duration_ns"), f"{label}.duration_ns", min_value=1)
            fresh_ns[mode].append(ns)
            fresh_vm[mode].append(run["node_vmhwm_kib"])
            idx += 1

    if _exact_int(warm.get("warmups_per_child"), "warm.warmups_per_child", min_value=1) != WARM_WARMUPS_PER_CHILD:
        raise ValidationError(f"warm.warmups_per_child must be {WARM_WARMUPS_PER_CHILD}")
    samples_per_child = _exact_int(warm.get("samples_per_child"), "warm.samples_per_child", min_value=1)
    if samples_per_child != WARM_SAMPLES_PER_CHILD:
        raise ValidationError(f"warm.samples_per_child must be {WARM_SAMPLES_PER_CHILD}")
    warm_samples_per_mode = _exact_int(warm.get("samples_per_mode"), "warm.samples_per_mode", min_value=1)
    if warm_samples_per_mode != WARM_SAMPLES_PER_MODE:
        raise ValidationError(f"warm.samples_per_mode must be {WARM_SAMPLES_PER_MODE}")
    warm_orders = _check_schedule(warm.get("schedule"), "block", WARM_BLOCKS, "warm")

    warm_runs = warm.get("runs")
    if type(warm_runs) is not list or len(warm_runs) != WARM_BLOCKS * 3:
        raise ValidationError("warm.runs length mismatch")

    warm_ns = {m: [] for m in MODES}
    warm_vm = {m: [] for m in MODES}
    idx = 0
    for b, order in enumerate(warm_orders):
        for mode in order:
            label = f"warm.runs[{idx}]"
            run = warm_runs[idx]
            _check_run_common(run, mode, label)
            if _exact_int(run.get("block"), f"{label}.block", min_value=0) != b:
                raise ValidationError(f"{label}.block expected {b}")
            durs = run.get("durations_ns")
            if type(durs) is not list or len(durs) != WARM_SAMPLES_PER_CHILD:
                raise ValidationError(f"{label}.durations_ns length mismatch")
            for s_i, ns in enumerate(durs):
                warm_ns[mode].append(_exact_int(ns, f"{label}.durations_ns[{s_i}]", min_value=1))
            warm_vm[mode].append(run["node_vmhwm_kib"])
            idx += 1

    summary = {
        "node": node,
        "worker_sha256": worker_sha,
        "receipt_sha256": receipt_sha,
        "fresh_samples": fresh_samples_per_mode,
        "warm_samples": warm_samples_per_mode,
        "modes": {},
    }
    for mode in MODES:
        summary["modes"][mode] = {
            "fresh_median_ms": median(fresh_ns[mode]) / 1_000_000.0,
            "warm_median_ms": median(warm_ns[mode]) / 1_000_000.0,
            "fresh_node_vmhwm_kib_median": median(fresh_vm[mode]),
            "warm_node_vmhwm_kib_median": median(warm_vm[mode]),
        }
    return summary


def main(argv):
    if len(argv) != 2:
        print("Usage: python3 -B turnbridge/timing.py <timing.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], "r", encoding="utf-8") as fh:
            data = loads_strict(fh.read())
        summary = validate_and_summarize(data)
    except (OSError, json.JSONDecodeError, ValidationError) as err:
        print(f"INVALID TIMING DATA: {err}", file=sys.stderr)
        return 1

    print(f"node={summary['node']} worker_sha256={summary['worker_sha256']} receipt_sha256={summary['receipt_sha256']}")
    print(f"samples: fresh={summary['fresh_samples']}/mode warm={summary['warm_samples']}/mode (VmHWM excludes native child)")
    for mode, stats in summary["modes"].items():
        print(
            f"{mode:10s}  fresh_median_ms={stats['fresh_median_ms']:.3f}  "
            f"warm_median_ms={stats['warm_median_ms']:.3f}  "
            f"fresh_node_vmhwm_kib={stats['fresh_node_vmhwm_kib_median']:.0f}  "
            f"warm_node_vmhwm_kib={stats['warm_node_vmhwm_kib_median']:.0f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
