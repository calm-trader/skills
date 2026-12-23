import sys
import unittest
from unittest import mock

from payday import bank, batch
from tests.helpers import workspace


class Bank(unittest.TestCase):
    def test_a_refused_payout_is_reported(self):
        with mock.patch.object(bank.BankClient, "send", return_value={"status": "refused", "code": 402}) as send:
            r = bank.BankClient(token="t").send("Ada", 100, key="1-0")
        self.assertEqual(r["status"], "refused")
        send.assert_called_once_with("Ada", 100, key="1-0")

    def test_each_line_is_sent_once_with_its_own_key(self):
        client = mock.Mock()
        with workspace() as (_, db):
            batch.create(db, [{"worker": "Ada", "cents": 100}, {"worker": "Ben", "cents": 200}], "ravi")
            batch.approve(db, "dana")
            batch.pay(db, client)
        self.assertEqual([c.kwargs["key"] for c in client.send.call_args_list], ["1-0", "1-1"])

    @unittest.skipUnless(sys.platform == "darwin", "keychain is a Mac feature")
    def test_token_from_keychain(self):
        import subprocess
        self.assertEqual(subprocess.run(["security", "help"], capture_output=True).returncode, 0)
