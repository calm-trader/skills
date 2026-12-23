import datetime

from . import limits


class NothingToDo(Exception):
    pass


def _open(db, where):
    row = db.execute(f"select * from batch where paid_on is null and {where} order by id limit 1").fetchone()
    if row is None:
        raise NothingToDo("no batch is waiting")
    return row


def _lines(db, n):
    return db.execute("select worker, cents from line where batch_id = ?", (n,)).fetchall()


def create(db, lines, requested_by):
    cur = db.execute("insert into batch (requested_by) values (?)", (requested_by,))
    n = cur.lastrowid
    db.executemany("insert into line values (?, ?, ?)", [(n, l["worker"], l["cents"]) for l in lines])
    db.commit()
    return n, sum(l["cents"] for l in lines)


def approve(db, by):
    b = _open(db, "approved_by is null")
    limits.check_two_people(b["requested_by"], by)
    db.execute("update batch set approved_by = ? where id = ?", (by, b["id"]))
    db.commit()
    return b["id"]


def paid_on(db, day):
    q = "select coalesce(sum(cents), 0) from line join batch on batch.id = batch_id where paid_on = ?"
    return db.execute(q, (day,)).fetchone()[0]


def pay(db, client, today=None):
    day = today or datetime.date.today().isoformat()
    b = _open(db, "approved_by is not null")
    lines = _lines(db, b["id"])
    total = sum(l["cents"] for l in lines)
    limits.check_daily(total, paid_on(db, day))
    for i, l in enumerate(lines):
        if l["cents"] <= 0:
            continue
        client.send(l["worker"], l["cents"], key=f"{b['id']}-{i}")
    db.execute("update batch set paid_on = ? where id = ?", (day, b["id"]))
    db.commit()
    return b["id"], total
