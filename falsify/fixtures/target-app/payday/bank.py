import json
import os
import urllib.error
import urllib.request

URL = os.environ.get("PAYDAY_BANK_URL", "https://bank.example.invalid/v2/payouts")


class BankClient:
    """The bank's payout API. The key makes a repeated send safe."""

    def __init__(self, url=URL, token=None):
        self.url = url
        self.token = token or os.environ.get("PAYDAY_BANK_TOKEN", "")

    def send(self, worker, cents, key):
        body = json.dumps({"to": worker, "amount_cents": cents, "currency": "USD"}).encode()
        req = urllib.request.Request(self.url, data=body, method="POST", headers={
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "Idempotency-Key": key,
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            return {"status": "refused", "code": e.code}
