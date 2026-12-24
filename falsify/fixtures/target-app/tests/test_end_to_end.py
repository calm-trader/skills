import unittest

from payday import limits
from tests.helpers import FakeBank, cli, sheet, workspace


class EndToEnd(unittest.TestCase):
    """The four commands of the README, one after the other."""

    def test_import_approve_pay_report(self):
        bank = FakeBank()
        with workspace() as (d, _):
            path = sheet(d, ("Ada", "2026-08-03", "Site", "7.5", "40.00"), ("Ben", "2026-08-03", "Site", "10", "50.00"))
            self.assertEqual(cli("import", path), (0, "batch 1: 2 lines, $800.00\n"))
            cli("approve", "--by", "dana")
            self.assertEqual(cli("pay", client=bank), (0, "batch 1 paid: $800.00\n"))
            _, out = cli("report")
        self.assertEqual([s[:2] for s in bank.sent], [("Ada", 30000), ("Ben", 50000)])
        self.assertIn("Ada", out)
        self.assertIn("$500.00", out)

    def test_pay_refuses_a_batch_over_the_daily_limit(self):
        bank = FakeBank()
        with workspace() as (d, _):
            cli("import", sheet(d, ("Ada", "2026-08-03", "Site", "400", "50.01")))
            cli("approve", "--by", "dana")
            with self.assertRaises(limits.OverLimit):
                cli("pay", client=bank)
        self.assertEqual(bank.sent, [])
