import re

_AMOUNT = re.compile(r"(\d[\d,]*)(?:\.(\d{1,2}))?")


def read_cents(text):
    """Read an amount a person typed or a file holds: "42", "42.50", "$1,250.00"."""
    m = _AMOUNT.search(text)
    if not m:
        raise ValueError(f"no amount in {text!r}")
    whole = int(m.group(1).replace(",", ""))
    part = (m.group(2) or "0").ljust(2, "0")
    return whole * 100 + int(part)


def show(cents):
    return f"${cents // 100:,}.{cents % 100:02d}"
