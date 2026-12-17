#!/usr/bin/env python3
"""Keep a proof run's list closed.

    scope_check.py seal  SCOPE.md     # once, by whoever assigns the work
    scope_check.py check SCOPE.md     # before every run of the loop

Use one strict five-column table. Pin the seal output in SCOPE_SHA256 in
the trusted controller. Only status and evidence may change. This validates
references syntactically. A controller must validate the receipts themselves.

Statuses
  open                    not done yet
  proven                  symbolic proof passed, and a planted fault made it fail
  exhaustive              finite enumeration of the whole stated domain passed
  pending: <reason>       tried, not proven; says why. Reported as NOT proven
  out-of-reach: <instead> Kani cannot reach it; says what was done instead

check exits 0 when no row is open (stop the loop), 1 when rows are still open
(run again), 2 when the list is not closed or not readable (stop and tell a person).
Standard library only.
"""
import hashlib
import json
import os
import re
import sys

TERMINAL = ("proven", "exhaustive")
REASONED = ("pending", "out-of-reach")


HEADER = ["id", "harness", "invariant", "status", "evidence"]


def rows(path):
    with open(path, encoding="utf-8") as text:
        lines = [line.strip() for line in text if line.strip()]
    table = []
    for line in lines:
        if not line.startswith("|") or not line.endswith("|"):
            raise ValueError("expected just one pipe-delimited table")
        cells = [c.strip() for c in line[1:-1].split("|")]
        if len(cells) != len(HEADER):
            raise ValueError("expected five cells per line")
        table.append(cells)
    if (len(table) < 2 or table[0] != HEADER or
            not all(re.fullmatch(r":?-{3,}:?", c) for c in table[1])):
        raise ValueError("invalid scope header or separator")
    return [dict(zip(HEADER, cells)) for cells in table[2:]]


def seal(table):
    fixed = [[row[k] for k in HEADER[:3]] for row in table]
    digest = hashlib.sha256(json.dumps(fixed, separators=(",", ":")).encode()).hexdigest()
    return {"rows": len(table), "sha256": digest, "ids": sorted(r["id"] for r in table)}


def problems(table):
    found, seen = [], set()
    for row in table:
        name, status = row.get("id", ""), row.get("status", "")
        if not name:
            found.append("a row has no id")
        elif name in seen:
            found.append("id %s appears twice" % name)
        seen.add(name)
        if not row["invariant"] or not row["harness"] or any(c.isspace() for c in row["harness"]):
            found.append("%s: supply one harness name and an invariant" % name)
        if status in TERMINAL:
            if not row["evidence"]:
                found.append("%s: missing evidence" % name)
        elif status != "open":
            word, separator, reason = status.partition(":")
            if word not in REASONED or not separator or not reason.strip():
                found.append("%s: invalid status or missing reason" % name)
    return found


def main(argv):
    if len(argv) != 3 or argv[1] not in ("seal", "check"):
        print(__doc__, file=sys.stderr)
        return 2
    path, lock = argv[2], argv[2] + ".lock"
    try:
        table = rows(path)
    except (OSError, ValueError) as error:
        print("scope_check: %s: %s" % (path, error), file=sys.stderr)
        return 2
    ids = [r.get("id", "") for r in table]
    expected = seal(table)
    found = problems(table)
    if not table:
        found.append("the list is empty; an empty list is not a closed list")
    if argv[1] == "seal":
        if any(row["status"] != "open" for row in table):
            found.append("assign open rows only")
        if found:
            print("\n".join("scope_check: " + f for f in found), file=sys.stderr)
            return 2
        try:
            with open(lock, "x", encoding="utf-8") as out:
                json.dump(expected, out, indent=1)
                out.write("\n")
        except OSError as error:
            print("scope_check: %s" % error, file=sys.stderr)
            return 2
        print(expected["sha256"])
        return 0
    try:
        with open(lock, encoding="utf-8") as text:
            sealed = json.load(text)
    except (OSError, ValueError):
        print("scope_check: no readable %s; seal the list before the first run" % lock, file=sys.stderr)
        return 2
    if (not isinstance(sealed, dict) or not isinstance(sealed.get("ids"), list)
            or not all(isinstance(i, str) for i in sealed["ids"])):
        print("scope_check: invalid seal", file=sys.stderr)
        return 2
    if sealed != expected or os.environ.get("SCOPE_SHA256") != expected["sha256"]:
        found.append("scope differs from seal or trusted digest is missing")
    added = sorted(set(ids) - set(sealed["ids"]))
    gone = sorted(set(sealed["ids"]) - set(ids))
    if added:
        found.append("rows added after sealing: %s" % ", ".join(added))
    if gone:
        found.append("rows removed after sealing: %s" % ", ".join(gone))
    if found:
        print("\n".join("scope_check: " + f for f in found), file=sys.stderr)
        return 2
    count = {}
    for row in table:
        word = row["status"].partition(":")[0].strip().lower()
        count[word] = count.get(word, 0) + 1
    print("rows %d · " % len(ids) + " · ".join("%s %d" % (k, count[k]) for k in sorted(count)))
    return 1 if count.get("open") else 0


if __name__ == "__main__":
    try:
        result = main(sys.argv)
    except Exception as error:
        print("scope_check: %s" % error, file=sys.stderr)
        result = 2
    sys.exit(result)
