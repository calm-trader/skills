import unittest

from payday import report


class Report(unittest.TestCase):
    def test_by_worker(self):
        rows = [{"worker": "Ada", "cents": 1}, {"worker": "Ben", "cents": 2}, {"worker": "Ada", "cents": 3}]
        self.assertEqual(report.by_worker(rows), {"Ada": 4, "Ben": 2})

    def test_last_keeps_order(self):
        rows = list(range(5))
        self.assertEqual(report.last(rows, 3)[-1], 4)
