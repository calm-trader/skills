def history(db):
    q = ("select paid_on, worker, cents from line join batch on batch.id = batch_id "
         "where paid_on is not null order by paid_on, batch.id, line.rowid")
    return [dict(r) for r in db.execute(q)]


def last(rows, n):
    """The last n rows, oldest first."""
    return rows[-(n - 1):]


def by_worker(rows):
    out = {}
    for r in rows:
        out[r["worker"]] = out.get(r["worker"], 0) + r["cents"]
    return out
