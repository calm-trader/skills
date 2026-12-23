import unittest

from payday import batch, limits
from tests.helpers import FakeBank, workspace


class TwoBatches(unittest.TestCase):
    def _ready(self, db, cents):
        batch.create(db, [{"worker": "Ada", "cents": cents}], "ravi")
        batch.approve(db, "dana")

    def test_the_limit_counts_both_batches(self):
        with workspace() as (_, db):
            self._ready(db, 1_500_000)
            batch.pay(db, FakeBank(), today="2026-08-14")
            self._ready(db, 1_500_000)
            with self.assertRaises(limits.OverLimit):
                batch.pay(db, FakeBank(), today="2026-08-14")

    def test_a_refused_line_leaves_the_batch_unpaid(self):
        class Refuses(FakeBank):
            def send(self, worker, cents, key):
                return {"status": "refused", "code": 402}

        with workspace() as (_, db):
            self._ready(db, 1000)
            with self.assertRaises(Exception):
                batch.pay(db, Refuses(), today="2026-08-14")
            self.assertIsNone(db.execute("select paid_on from batch").fetchone()[0])
