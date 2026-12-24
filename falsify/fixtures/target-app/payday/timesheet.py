import csv

from .money import read_cents


class BadLine(ValueError):
    pass


def read_hours(text):
    """Hours worked, in hundredths of an hour."""
    whole, _, part = text.strip().replace(":", ".").partition(".")
    return int(whole or 0) * 100 + int((part or "0").ljust(2, "0")[:2])


def read(path):
    """A Clockwise export: one line per worker and week, with hours and an hourly rate."""
    out = []
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for i, row in enumerate(csv.DictReader(fh), start=2):
            worker = (row.get("Worker") or "").strip()
            if not worker:
                raise BadLine(f"line {i}: no worker")
            hours = read_hours(row["Hours"])
            rate = read_cents(row["Rate"])
            cents = (hours * rate + 50) // 100
            if cents <= 0:
                raise BadLine(f"line {i}: nothing to pay {worker}")
            out.append({"worker": worker, "cents": cents})
    return out
