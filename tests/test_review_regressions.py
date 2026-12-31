from faultline import Span, inspect, profile
import unittest

class ReviewRegression(unittest.TestCase):
    def test_mixed_traces(self):
        with self.assertRaises(ValueError):
            inspect([Span("a","root",None,"api",0,10), Span("b","child","root","db",1,2)])

    def test_tail_metric(self):
        traces = [inspect([Span(str(i),"root",None,"api",0,i)]) for i in range(1,21)]
        self.assertEqual(profile(traces)["api"]["p95_exclusive_ms"],19)
