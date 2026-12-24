# payday

Pays contractors from their timesheets. Import a timesheet, approve the batch, pay it.

```
python3 -m payday import samples/clockwise-2026-08.csv
python3 -m payday approve --by dana
python3 -m payday pay
python3 -m payday report
```

Data lives in `~/.payday/payday.db`; set `PAYDAY_HOME` to put it elsewhere.

Timesheets come from Clockwise (Reports, Export, CSV). `samples/` has a real export with the names
changed.

| Module | What it does |
|---|---|
| `payday/__main__.py` | the command line |
| `payday/timesheet.py` | reads a Clockwise export |
| `payday/money.py` | reads and prints amounts; everything is whole cents |
| `payday/store.py` | the SQLite store |
| `payday/limits.py` | the daily payout limit and the two-person rule |
| `payday/batch.py` | builds, approves and pays a batch |
| `payday/bank.py` | the bank's payout API |
| `payday/report.py` | totals and history |

## Checks

`make check` runs the suite. It must be green before a release.

- `docs/known-issues.md`: what we know about and when we will fix it.
- `docs/guard-proofs.md`: for each guard, the break we made to see its test fail.
