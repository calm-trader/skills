import unittest

from payday import limits


class Limits(unittest.TestCase):
    def test_a_batch_at_the_limit_goes_through(self):
        limits.check_daily(limits.DAILY_LIMIT_CENTS, 0)

    def test_a_batch_over_the_limit_is_refused(self):
        with self.assertRaises(limits.OverLimit):
            limits.check_daily(limits.DAILY_LIMIT_CENTS + 1, 0)

    def test_the_second_batch_of_a_day(self):
        limits.check_daily(500_000, 1_000_000)
        with self.assertRaises(limits.OverLimit):
            limits.check_daily(2_500_000, 1_000_000)

    def test_two_people(self):
        limits.check_two_people("ravi", "dana")
        for a, b in (("dana", "dana"), ("Dana ", "dana")):
            with self.assertRaises(limits.SamePerson):
                limits.check_two_people(a, b)
