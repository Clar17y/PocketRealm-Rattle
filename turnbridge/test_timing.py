"""Focused unit tests for turnbridge/timing.py fail-closed validation."""

import contextlib
import copy
import io
import json
import os
import tempfile
import unittest

import timing


def make_valid_report():
    ref_receipt = timing.EXPECTED_RECEIPT_SHA256
    worker_sha = "b" * 64
    perms = [list(p) for p in timing.PERMUTATIONS]

    fresh_schedule = []
    fresh_runs = []
    for r in range(timing.FRESH_ROUNDS):
        order = perms[r % len(perms)]
        fresh_schedule.append({"round": r, "order": list(order)})
        for mode in order:
            fresh_runs.append({
                "round": r,
                "mode": mode,
                "duration_ns": 10_000_000 if mode == "original" else (50_000_000 if mode == "oneshot" else 15_000_000),
                "receipt_sha256": ref_receipt,
                "cases": 20,
                "responses": 26,
                "attempts": 21,
                "accepted": 11,
                "native_counts": None if mode == "original" else [0, 29, 29, 16, 17, 0],
                "node_vmhwm_kib": 40000,
            })

    warm_schedule = []
    warm_runs = []
    for b, order in enumerate(perms):
        warm_schedule.append({"block": b, "order": list(order)})
        for mode in order:
            warm_runs.append({
                "block": b,
                "mode": mode,
                "durations_ns": [1_000_000, 3_000_000] if mode == "original" else (
                    [20_000_000, 22_000_000] if mode == "oneshot" else [4_000_000, 6_000_000]
                ),
                "receipt_sha256": ref_receipt,
                "cases": 20,
                "responses": 26,
                "attempts": 21,
                "accepted": 11,
                "native_counts": None if mode == "original" else [0, 29, 29, 16, 17, 0],
                "node_vmhwm_kib": 42000,
            })

    return {
        "schema_version": 1,
        "smoke": False,
        "node": timing.EXPECTED_NODE,
        "worker_sha256": worker_sha,
        "receipt_sha256": ref_receipt,
        "expected_counts": copy.deepcopy(timing.EXPECTED_COUNTS),
        "modes": list(timing.MODES),
        "permutations": perms,
        "vmhwm_note": "Node process VmHWM (KiB) read before exit, excluding native child process",
        "fresh": {
            "warmups": 5,
            "samples_per_mode": 12,
            "schedule": fresh_schedule,
            "runs": fresh_runs,
        },
        "warm": {
            "warmups_per_child": 5,
            "samples_per_child": 2,
            "samples_per_mode": 12,
            "schedule": warm_schedule,
            "runs": warm_runs,
        },
    }


class TestTimingValidation(unittest.TestCase):
    def test_valid_summary_and_cli(self):
        data = make_valid_report()
        summary = timing.validate_and_summarize(data)
        self.assertEqual(summary["fresh_samples"], 12)
        self.assertEqual(summary["warm_samples"], 12)
        self.assertAlmostEqual(summary["modes"]["original"]["fresh_median_ms"], 10.0)
        self.assertAlmostEqual(summary["modes"]["oneshot"]["warm_median_ms"], 21.0)
        self.assertAlmostEqual(summary["modes"]["persistent"]["warm_median_ms"], 5.0)

        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
            json.dump(data, fh)
            path = fh.name
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                self.assertEqual(timing.main(["timing.py", path]), 0)
            self.assertIn("persistent", buf.getvalue())
        finally:
            os.unlink(path)

    def test_rejects_smoke_and_relabelled_smoke(self):
        data = make_valid_report()
        data["smoke"] = True
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data)

        # Relabelled smoke: 1 warmup, 6 fresh rounds, 1 warm sample/child, smoke=False
        smoke_like = make_valid_report()
        smoke_like["fresh"]["warmups"] = 1
        smoke_like["fresh"]["samples_per_mode"] = 6
        smoke_like["fresh"]["schedule"] = smoke_like["fresh"]["schedule"][:6]
        smoke_like["fresh"]["runs"] = smoke_like["fresh"]["runs"][:18]
        smoke_like["warm"]["warmups_per_child"] = 1
        smoke_like["warm"]["samples_per_child"] = 1
        smoke_like["warm"]["samples_per_mode"] = 6
        for run in smoke_like["warm"]["runs"]:
            run["durations_ns"] = run["durations_ns"][:1]
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(smoke_like)

    def test_rejects_booleans_and_wrong_versions(self):
        for mutator in (
            lambda d: d["fresh"]["runs"][0].__setitem__("duration_ns", True),
            lambda d: d["warm"]["runs"][0]["durations_ns"].__setitem__(1, False),
            lambda d: d["fresh"]["runs"][0].__setitem__("node_vmhwm_kib", True),
            lambda d: d["fresh"]["runs"][1]["native_counts"].__setitem__(0, False),
            lambda d: d["expected_counts"]["native_ops"].__setitem__(0, False),
            lambda d: d.__setitem__("schema_version", True),
            lambda d: d.__setitem__("schema_version", 2),
            lambda d: d.__setitem__("node", "v24.23.0"),
        ):
            data = make_valid_report()
            mutator(data)
            with self.assertRaises(timing.ValidationError):
                timing.validate_and_summarize(data)

    def test_rejects_altered_digests_including_uniform_swap(self):
        data = make_valid_report()
        data["fresh"]["runs"][2]["receipt_sha256"] = "c" * 64
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data)

        # Same digest altered throughout (top-level + every run)
        data_uniform = make_valid_report()
        alt = "c" * 64
        data_uniform["receipt_sha256"] = alt
        for run in data_uniform["fresh"]["runs"] + data_uniform["warm"]["runs"]:
            run["receipt_sha256"] = alt
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data_uniform)

        data2 = make_valid_report()
        data2["worker_sha256"] = "not-a-digest"
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data2)

    def test_rejects_wrong_counts_and_missing_native_counts(self):
        for mutator in (
            lambda d: d["fresh"]["runs"][0].__setitem__("cases", 19),
            lambda d: d["fresh"]["runs"][0].__setitem__("responses", 25),
            lambda d: d["warm"]["runs"][0].__setitem__("attempts", 20),
            lambda d: d["warm"]["runs"][0].__setitem__("accepted", 10),
            lambda d: d["fresh"]["runs"][1].__setitem__("native_counts", [0, 29, 29, 16, 16, 0]),
            lambda d: d["fresh"]["runs"][1].__setitem__("native_counts", [-1, 29, 29, 16, 17, 0]),
            lambda d: d["fresh"]["runs"][0].__setitem__("native_counts", [0, 29, 29, 16, 17, 0]),
            lambda d: d["fresh"]["runs"][0].pop("native_counts"),
        ):
            data = make_valid_report()
            mutator(data)
            with self.assertRaises(timing.ValidationError):
                timing.validate_and_summarize(data)

    def test_rejects_missing_modes_or_samples(self):
        data = make_valid_report()
        data["fresh"]["runs"].pop()
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data)

        data2 = make_valid_report()
        data2["warm"]["runs"][0]["durations_ns"].pop()
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data2)

    def test_rejects_biased_order_reordered_blocks_and_runs(self):
        # Biased schedule: duplicate permutation 0 into slot 1
        data = make_valid_report()
        dup_order = list(data["fresh"]["schedule"][0]["order"])
        data["fresh"]["schedule"][1]["order"] = dup_order
        for i, mode in enumerate(dup_order):
            data["fresh"]["runs"][3 + i]["mode"] = mode
            data["fresh"]["runs"][3 + i]["native_counts"] = None if mode == "original" else [0, 29, 29, 16, 17, 0]
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data)

        # Reordered blocks with matching runs
        data_reordered = make_valid_report()
        data_reordered["warm"]["schedule"][0], data_reordered["warm"]["schedule"][1] = (
            data_reordered["warm"]["schedule"][1],
            data_reordered["warm"]["schedule"][0],
        )
        data_reordered["warm"]["schedule"][0]["block"] = 0
        data_reordered["warm"]["schedule"][1]["block"] = 1
        b0 = data_reordered["warm"]["runs"][:3]
        b1 = data_reordered["warm"]["runs"][3:6]
        for r in b0:
            r["block"] = 1
        for r in b1:
            r["block"] = 0
        data_reordered["warm"]["runs"] = b1 + b0 + data_reordered["warm"]["runs"][6:]
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data_reordered)

        # Reordered runs not matching schedule
        data2 = make_valid_report()
        data2["warm"]["runs"][0], data2["warm"]["runs"][1] = data2["warm"]["runs"][1], data2["warm"]["runs"][0]
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data2)

        # Mismatched top-level permutations
        data3 = make_valid_report()
        data3["permutations"][0], data3["permutations"][1] = data3["permutations"][1], data3["permutations"][0]
        with self.assertRaises(timing.ValidationError):
            timing.validate_and_summarize(data3)

    def test_rejects_duplicate_json_keys(self):
        raw = '{"schema_version": 1, "schema_version": 1}'
        with self.assertRaises(timing.ValidationError):
            timing.loads_strict(raw)


if __name__ == "__main__":
    unittest.main()
