import unittest

from payday.money import read_cents, show


class Money(unittest.TestCase):
    def test_read(self):
        for text, cents in (("42", 4200), ("42.5", 4250), ("$1,250.00", 125000), ("USD 18.05", 1805), ("0.65", 65)):
            self.assertEqual(read_cents(text), cents)

    def test_no_amount(self):
        with self.assertRaises(ValueError):
            read_cents("tbd")

    def test_show(self):
        self.assertEqual(show(125005), "$1,250.05")
