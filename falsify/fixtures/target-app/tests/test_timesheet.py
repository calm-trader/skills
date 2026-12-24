import unittest

from payday import timesheet
from tests.helpers import sheet, workspace


class Timesheet(unittest.TestCase):
    def test_hours(self):
        self.assertEqual(timesheet.read_hours("7.5"), 750)
        self.assertEqual(timesheet.read_hours("40"), 4000)
        self.assertEqual(timesheet.read_hours("0.25"), 25)

    def test_pay_is_hours_times_rate(self):
        with workspace() as (d, _):
            rows = timesheet.read(sheet(d, ("Ada", "2026-08-03", "Site", "7.5", "$41.10")))
        self.assertEqual(rows, [{"worker": "Ada", "cents": 30825}])

    def test_refuses_a_line_with_no_worker_or_no_pay(self):
        with workspace() as (d, _):
            for row in (("", "w", "p", "1", "1.00"), ("Ada", "w", "p", "0", "40.00")):
                with self.assertRaises(timesheet.BadLine):
                    timesheet.read(sheet(d, row))
