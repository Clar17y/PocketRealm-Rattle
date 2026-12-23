"""Offline validator for saved turnbridge verification and benchmark results."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

RESULTS_DIR = Path(__file__).resolve().parent
TURNBRIDGE_DIR = RESULTS_DIR.parent
REPO_ROOT = TURNBRIDGE_DIR.parent

sys.path.insert(0, str(TURNBRIDGE_DIR))

import controls
import timing

ValidationError = timing.ValidationError
SOURCE_PATHS = set("""
.bazelversion BUILD.bazel MODULE.bazel proofs/Lib.antt specs/Lib.antt src/lib.rt
inventory/pinned.mjs measure/diagnostics.py measure/grid.mjs measure/mutations.py
""".split())
for package in ("accrual", "turnbridge"):
    SOURCE_PATHS.update(f"{package}/{path}" for path in (
        "BUILD.bazel", "proofs/Lib.antt", "specs/Lib.antt", "src/lib.rt", "src/tests.rt"
    ))
SOURCE_PATHS.update("turnbridge/" + path for path in """
CONTRACT.md benchmark.mjs channel.d.mts channel.mjs channel.test.mjs compare.mjs controls.py
fixture/database.ts fixture/errorHandler.ts fixture/evidenceSetup.ts fixture/setup.ts
outage.mjs service.mjs test_timing.py timing.py transport.test.mjs turnCalculator.ts
vitest.mjs wire.py worker/BUILD.bazel worker/proofs/Lib.antt worker/src/main.rt
""".split())

EXPECTED_REVISION = "49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31"
EXPECTED_VITEST_VERSION = "4.0.18"
EXPECTED_METHODS = [
    "calculateAccruedTurns",
    "calculateTurnProgress",
    "calculateCurrentTurns",
    "calculateTimeToCapMs",
    "spendTurns",
    "isValidTurnAmount",
]
EXPECTED_TRANSPORTS = ["oneshot", "persistent"]
EXPECTED_PINNED_HASHES = {
    "packages/shared/src/constants/gameConstants.ts": "f01b19810d3b73cf50e1280d163014e29d42658b7ce5bd119fe714352522710e",
    "packages/game-engine/src/turns/turnCalculator.ts": "d2359382a6fae3297686d6098b2bb42100e84811dfa5400af1bb11602123b84a",
    "packages/game-engine/src/turns/turnCalculator.test.ts": "9efac0d18fb6ec84357d7952fb21b9142de053bf535ccd93fb137a4861ff0817",
    "apps/api/src/services/turnBankService.ts": "e9128fae4af1f43120311b3b0d524555d5f9059d2094e60561bb65bb20eb07b6",
    "apps/api/src/services/turnBankService.test.ts": "85961d6382f9e785e8eda25458413dbe896bfb98df5ad5df8e8e9943f7d23d74",
    "apps/api/src/services/premiumEntitlement.ts": "cd81f340a2497cef025133f75c8e3e9e3ff0264d4b0ed17e2c5ca28a9cd14d79",
}
EXPECTED_SUITES = {
    "turnCalculator.test.ts": {"total": 28, "passed": 28, "failed": 0},
    "turnBankService.test.ts": {"total": 18, "passed": 18, "failed": 0},
}


def expect(actual, expected, label):
    # JSON distinguishes true, 1 and 1.0 even where Python equality does not.
    if json.dumps(actual, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValidationError(f"{label} mismatch")


def object_fields(record, label):
    if not isinstance(record, dict):
        raise ValidationError(f"{label} must be an object")
    return record.copy()


def validate_sources(sources, root, verify):
    if not isinstance(sources, dict) or sources.keys() != SOURCE_PATHS:
        raise ValidationError("Expected exactly the 42 recorded source paths")
    if verify:
        root = root.resolve()
    for name, digest in sources.items():
        timing._hex64(digest, name)
        if verify:
            path = root / name
            if path.resolve() != path or not path.is_file():
                raise ValidationError(f"Missing or redirected source: {name}")
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise ValidationError(f"Source SHA-256 mismatch for {name}")


def validate_build(data, root, verify):
    build = object_fields(data, "build")
    validate_sources(build.pop("source_sha256", None), root, verify)
    worker = timing._hex64(build.pop("worker_sha256", None), "worker_sha256")
    timing._hex64(build.pop("compiler_sha256", None), "compiler_sha256")
    for key, roster in (("faults", controls.FAULTS), ("without_witness", controls.MISSED_PROOF_ONLY)):
        names = build.pop(key, None)
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            raise ValidationError(f"Invalid {key}")
        expect(sorted(names), sorted(roster), key)

    # Historical attempts are summaries. The raw proof logs are not part of this check.
    attempts = build.pop("attempts", None)
    history = [
        ("initial library", "passed"),
        ("initial worker", "passed"),
        ("shared helpers and fixed buffer", "main index-requires"),
        ("explicit slice boundary", "passed"),
    ]
    if not isinstance(attempts, list) or len(attempts) != len(history):
        raise ValidationError("Expected four recorded build attempts")
    for i, row in enumerate(attempts):
        attempt = object_fields(row, "build attempt")
        expect((attempt.pop("stage", None), attempt.pop("result", None)), history[i], f"attempt {i}")
        keys = {"library_s", "tests_s"}
        if i == 0:
            for key in ("link_s", "link_peak_kib"):
                expect(attempt.pop(key, False), None, key)
        else:
            timing._exact_int(attempt.pop("link_peak_kib", None), "link_peak_kib", min_value=1)
            keys.add("link_s")
        if attempt.keys() != keys or any(type(v) not in (int, float) or not 0 < v < float("inf")
                                         for v in attempt.values()):
            raise ValidationError(f"Invalid build durations at attempt {i}")
    expect(build, {
        "frozen_commit": "86364d17fb62b16168312f34fe10f9e9d4461a21",
        "initial_kernel_commit": "f96d83f56171b2aa5ff369a9a447181cc261754e",
        "native_groups": 6, "protocol_cases": 124, "node_transport_tests": 22,
        "damaged_logs": 60, "inverted_witness_checks": len(controls.FAULTS),
        "cpu_affinity": [14, 15],
    }, "build metadata")
    return worker


def validate_comparison(data):
    comp = object_fields(data, "comparison")
    observed = object_fields(comp.pop("observed", None), "observed")
    encoded = json.dumps(observed, separators=(",", ":"), ensure_ascii=False).encode()
    expect(hashlib.sha256(encoded).hexdigest(), timing.EXPECTED_RECEIPT_SHA256, "service observations")
    # The pinned digest covers every nested row. Recount totals from those rows.
    rows = observed.values()
    writes = [write for row in rows for write in row["writes"]]
    counts = {
        "cases": len(rows), "responses": sum(len(row["responses"]) for row in rows),
        "attempts": len(writes), "accepted": sum(write["count"] for write in writes),
        "native_ops": comp.pop("serviceCalls", None),
    }
    timing._check_expected_counts(counts)
    expect(comp, {
        "methods": EXPECTED_METHODS, "transports": EXPECTED_TRANSPORTS,
        "bulk": {
            "count": 72000, "byMethod": [12000] * 6,
            "inputSha256": "d35fcbdfc87bb8cd76d1875ae490bbd31876a997da584a5b1a5d7d7c41dd90bf",
            "outputSha256": "207abf7ab2dd5404a8dcdb06a72da70cff312c425840215dd57afa81db7e6164",
        },
        "directCalls": 192, "scenarios": counts["cases"], "receipts": counts["responses"],
        "attemptedWrites": counts["attempts"], "acceptedWrites": counts["accepted"],
        "serviceSha256": timing.EXPECTED_RECEIPT_SHA256, "mismatches": 0,
    }, "comparison")


def validate_vitest(data):
    report = object_fields(data, "vitest")
    limits = report.pop("limitations", None)
    if not isinstance(limits, list) or len(limits) != 3 or not all(isinstance(s, str) and s for s in limits):
        raise ValidationError("Missing Vitest limitations")
    baseline = {"passed": True, "suites": EXPECTED_SUITES,
                "totalTests": 46, "passedTests": 46, "failedTests": 0}
    native = {
        **baseline, "executed": True, "originalCalculatorStaged": False,
        "nativeEvidence": {
            "turnCalculator.test.ts": [5, 3, 6, 5, 5, 6],
            "turnBankService.test.ts": [0, 16, 16, 11, 8, 0],
            "allSixOpsExercised": True, "serviceOpsExercised": True,
        },
    }
    expect(report, {
        "ok": True, "mode": "full", "revision": EXPECTED_REVISION,
        "vitestVersion": EXPECTED_VITEST_VERSION, "pinnedHashes": EXPECTED_PINNED_HASHES,
        "baseline": baseline, "replacement": native, "persistent": native,
    }, "Vitest suites and native calls")


def validate_outage(data):
    if not isinstance(data, list):
        raise ValidationError("Expected outage rows")
    remaining = data.copy()
    for mode in EXPECTED_TRANSPORTS:
        for kind, delta in (("spend", -3), ("refund", 3)):
            for after in (False, True):
                accepted = int(after)
                stored = 10 + accepted * delta
                expected = {
                    "mode": mode, "kind": kind, "afterWrite": after, "accepted": accepted,
                    "stored": stored, "afterRetry": stored + delta,
                    "counts": [0, accepted, accepted, 0, accepted if kind == "spend" else 0, 0],
                }
                if expected not in remaining:
                    raise ValidationError(f"Missing or incorrect outage case: {mode} {kind} afterWrite={after}")
                expect(remaining.pop(remaining.index(expected)), expected, "outage types")
    if remaining:
        raise ValidationError("Extra outage rows")


def check_results(results_dir=RESULTS_DIR, repo_root=REPO_ROOT, *, verify_sources=False):
    def load(name):
        return timing.loads_strict((results_dir / name).read_text(encoding="utf-8"))

    worker = validate_build(load("build.json"), repo_root, verify_sources)
    comparison = load("comparison.json")
    validate_comparison(comparison)
    validate_vitest(load("vitest.json"))
    validate_outage(load("outage.json"))
    summaries = {}
    for name in ("timing.json", "repeat.json"):
        summary = timing.validate_and_summarize(load(name))
        expect(summary["worker_sha256"], worker, f"{name} worker SHA-256")
        summaries[name] = summary
    return comparison, summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-sources", action="store_true",
                        help="Compare the 42 recorded input hashes with this checkout.")
    args = parser.parse_args()
    try:
        comp, summaries = check_results(verify_sources=args.verify_sources)
    except (OSError, ValueError, OverflowError, RuntimeError) as err:
        print(f"Invalid results: {err}", file=sys.stderr)
        return 1

    print(f"Saved checks passed for {comp['bulk']['count']} bulk cases, {comp['scenarios']} scenarios, "
          f"{comp['receipts']} receipts and {comp['acceptedWrites']}/{comp['attemptedWrites']} accepted writes.")
    if args.verify_sources:
        print(f"All {len(SOURCE_PATHS)} recorded input hashes match this checkout.")
    for name, summary in summaries.items():
        print(f"{name} medians in ms (fresh / warm)")
        for mode, stats in summary["modes"].items():
            print(f"  {mode:10} {stats['fresh_median_ms']:9.3f} / {stats['warm_median_ms']:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
