"""Invariants of the cross-study comparison and plot."""
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree

sys.path.insert(0,str(Path(__file__).resolve().parent))
from chart import chart
from comparison import consistent,mid,native_pair,participants,summarize


def trial():
    # The full-scan inventory control is deliberately the slowest. Two groups
    # favor different workers, while one order is tied at the overall median.
    def order(rust):
        warm = [dict(early=10,node=20,rust=v,full=100) for v in rust]
        fresh = {k:[1,2,3,wall,peak] for k,wall,peak in (
            ("early",40,1000),("rust",30,2000),("full",60,1800),("node",90,3000))}
        return dict(warm_ns=warm,fresh=[fresh])
    return dict(rows=4,blocks=2,rounds=2,
                fresh_columns=["startup_ns","parse_ns","first_ns","wall_ns","peak_kib"],
                ordered=order([8,8,12,12]),shuffled=order([12,14,11,13]))


class SummaryTests(unittest.TestCase):
    def test_workers_and_order(self):
        self.assertEqual(participants("duel"),("rattle","numeric"))
        self.assertEqual(native_pair("inventory",trial()),[1.0,1.25])
        self.assertEqual(mid(trial(),"ordered","rust","wall_ns"),30)
        self.assertEqual(mid(trial(),"ordered","rust","peak_kib"),2000)
        self.assertTrue(consistent(trial(),"shuffled","early","rust"))
        self.assertFalse(consistent(trial(),"ordered","early","rust"))
        self.assertFalse(consistent(trial(),"ordered","rust","early"))

    def test_invalid_width_and_schema(self):
        data = trial()
        data["blocks"] += 1
        with self.assertRaises(ValueError):
            consistent(data,"ordered","rust","early")
        data["fresh_columns"].reverse()
        with self.assertRaises(ValueError):
            mid(data,"ordered","early","peak_kib")

    def test_tie_and_no_swaps(self):
        study = {"inventory":("A & B",{"timing":trial()},
                              dict(worker_wall_s=20,library_s=1,tests_s=2,link_s=3))}
        table = summarize(study)
        self.assertIn("Rattle was faster in 1** and **Rust in 0**",table)
        self.assertIn("different native leaders across input orders in 0 studies.",table)
        self.assertIn("lower total time than Rust in **0 of 2**",table)
        self.assertIn("lower median worker peak memory in **2 of 2**",table)
        self.assertEqual(list(ElementTree.fromstring(chart(study)).itertext()).count("A & B"),1)
