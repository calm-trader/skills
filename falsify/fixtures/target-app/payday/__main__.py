import argparse
import sys

from . import bank, batch, report, store, timesheet
from .money import show


def main(argv=None, client=None):
    p = argparse.ArgumentParser(prog="payday")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("import")
    s.add_argument("path")
    s.add_argument("--by", default="import")
    s = sub.add_parser("approve")
    s.add_argument("--by", required=True)
    sub.add_parser("pay")
    s = sub.add_parser("report")
    s.add_argument("--last", type=int, default=10)
    a = p.parse_args(argv)

    db = store.connect()
    if a.cmd == "import":
        lines = timesheet.read(a.path)
        n, total = batch.create(db, lines, requested_by=a.by)
        print(f"batch {n}: {len(lines)} lines, {show(total)}")
    elif a.cmd == "approve":
        n = batch.approve(db, by=a.by)
        print(f"batch {n} approved by {a.by}")
    elif a.cmd == "pay":
        n, total = batch.pay(db, client or bank.BankClient())
        print(f"batch {n} paid: {show(total)}")
    else:
        for row in report.last(report.history(db), a.last):
            print(f"{row['paid_on']}  {row['worker']:<20} {show(row['cents'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
