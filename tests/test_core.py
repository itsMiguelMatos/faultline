import unittest
from faultline import Span,inspect,covered,compare,demo,load
from tempfile import TemporaryDirectory
from pathlib import Path

class TestTrace(unittest.TestCase):
    def test_parallel_children(self):
        spans=[Span("t","r",None,"api",0,100),Span("t","a","r","db",10,70),Span("t","b","r","cache",40,90)]
        r=inspect(spans)
        self.assertEqual(r["spans"][0]["exclusive_ms"],20)
        self.assertEqual(covered([(1,5),(2,3),(5,9)]),8)
    def test_reject_incomplete(self):
        with self.assertRaises(ValueError):inspect([Span("t","r",None,"api",0,10),Span("t","x","missing","db",0,2)])
    def test_reject_cycle(self):
        with self.assertRaises(ValueError):inspect([Span("t","r",None,"api",0,10),Span("t","x","y","db",0,2),Span("t","y","x","db",0,2)])
    def test_demo_regression(self):
        with TemporaryDirectory() as d:
            demo(d)
            r=compare(load(Path(d)/"baseline.jsonl"),load(Path(d)/"incident.jsonl"))
            self.assertEqual(r["services"][0]["service"],"postgres")
            self.assertGreater(r["current_p95_ms"]-r["baseline_p95_ms"],100)
